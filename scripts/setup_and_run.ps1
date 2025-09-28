param(
  [string]$ProjectDir = "D:\Final Lead Scraper V2"
)

$ErrorActionPreference = "Stop"

Write-Host "Using project at: $ProjectDir"

# 0) CD + enable script execution in this session
Set-Location $ProjectDir
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force

# 1) Create venv if missing and activate
if (!(Test-Path .\.venv)) {
  Write-Host "Creating virtual environment..."
  py -3.12 -m venv .venv 2>$null
  if (!(Test-Path .\.venv)) { py -3.11 -m venv .venv }
}
& .\.venv\Scripts\Activate.ps1

# 2) Ensure requirements include OpenAI SDK (append if missing)
if (-not (Test-Path .\requirements.txt)) { New-Item -ItemType File -Force .\requirements.txt | Out-Null }
if (-not (Select-String -Path .\requirements.txt -Pattern "openai" -SimpleMatch -Quiet)) {
  Add-Content -Encoding UTF8 .\requirements.txt "`r`nopenai==1.40.0"
}

# 3) Install deps
Write-Host "Installing dependencies..."
python -m pip install --upgrade pip setuptools wheel
pip install -r requirements.txt

# 4) Load or create config.json
$configPath = Join-Path $ProjectDir "config.json"
if (Test-Path $configPath) {
  $cfg = Get-Content $configPath -Raw | ConvertFrom-Json
} else {
  $cfg = [pscustomobject]@{
    google_api_key = ""
    openai_api_key = ""
    crawler = @{
      enabled = $true; headless = $true; max_hops = 2;
      allowed_paths = @("/about","/team","/contact","/our-story","/meet-the-team","/reviews","/testimonials");
      per_site_delay_ms = 1200; user_agent = "LeadProspector/1.0"
    }
    network = @{ max_retries = 5; base_backoff_ms = 300; max_backoff_ms = 6000; jitter_ms = 250 }
    prefs   = @{ remember_last = $true }
  }
}

# 5) Prompt for keys if empty and also export env vars for this session
if (-not $cfg.google_api_key) { $cfg.google_api_key = Read-Host "Paste your GOOGLE API KEY (Places + Geocoding enabled)" }
if (-not $cfg.openai_api_key) { $cfg.openai_api_key = Read-Host "Paste your OPENAI API KEY (starts with 'sk-')" }
$env:GOOGLE_API_KEY = $cfg.google_api_key
$env:OPENAI_API_KEY = $cfg.openai_api_key

# 6) Save config.json (merged)
($cfg | ConvertTo-Json -Depth 6) | Set-Content -Encoding UTF8 $configPath
Write-Host "Saved keys to $configPath"

# 7) Verify Google key
Write-Host "Verifying Google Places key..."
try {
  $q = [uri]::EscapeDataString("restaurant in Manchester")
  $url = "https://maps.googleapis.com/maps/api/place/textsearch/json?query=$q&key=$($cfg.google_api_key)"
  $resp = Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 20
  $json = $resp.Content | ConvertFrom-Json
  if ($json.status -eq "REQUEST_DENIED" -or $json.status -eq "INVALID_REQUEST") {
    Write-Warning "Google API says: $($json.status). Enable Places + Geocoding and ensure billing is active."
  } elseif ($json.status -eq "OK" -or $json.results.Count -gt 0) {
    Write-Host "Google key looks good."
  } else {
    Write-Warning "Google response: $($json.status)"
  }
} catch {
  Write-Warning "Could not verify Google key online: $($_.Exception.Message)"
}

# 8) Verify OpenAI key
Write-Host "Verifying OpenAI key..."
try {
  $headers = @{ "Authorization" = "Bearer $($cfg.openai_api_key)" }
  $resp2 = Invoke-WebRequest -UseBasicParsing -Method GET -Uri "https://api.openai.com/v1/models" -Headers $headers -TimeoutSec 20
  if ($resp2.StatusCode -eq 200) {
    Write-Host "OpenAI key looks good."
  } else {
    Write-Warning "OpenAI API status: $($resp2.StatusCode)"
  }
} catch {
  Write-Warning "OpenAI check failed: $($_.Exception.Message)"
}

# 9) Launch app
Write-Host "Starting app..."
python .\main.py
