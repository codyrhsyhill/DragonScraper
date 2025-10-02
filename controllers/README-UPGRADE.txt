Lead Scraper V2 — Drop-in Fix Pack
==================================

This pack fixes:
- Missing `charset_normalizer` import for the `requests` library
- Broken imports to non-existent modules (`utils.*`, `ai.*`) by providing `utils/` and offline-friendly `ai/` stubs
- OSM caching hooks using `utils/cache.py`
- A few truncated code fragments in `scrapers/osm_scraper.py`

How to apply (Windows PowerShell):
----------------------------------
1) Stop all Python processes:
   Get-Process python, pythonw -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue

2) Back up your current folder (optional but recommended).

3) Copy these files into your project, preserving folders:
   - utils\config.py
   - utils\dedupe.py
   - utils\cache.py
   - ai\ai_engine.py
   - ai\chat_agent.py
   - ai\training_store.py
   - ai\profile_engine.py
   - main.py
   - controllers\scraper_main.py
   - controllers\results_main.py
   - controllers\train_ai_main.py
   - controllers\__init__.py
   - scrapers\google_scraper.py
   - scrapers\osm_scraper.py
   - scrapers\__init__.py
   - scrapers\website_scanner.py
   - ui\main_window.py
   - ui\results_tab.py
   - ui\scraper_tab.py
   - ui\chat_tab.py
   - ui\train_ai_tab.py
   - ui\map.html
   - requirements.txt
   - config.template.json

4) Reset and reinstall deps in a fresh venv:
   cd "D:\Final Lead Scraper V2"
   py -3.12 -m venv .venv2
   .\.venv2\Scripts\Activate.ps1
   python -m ensurepip --upgrade
   python -m pip install --upgrade pip setuptools wheel
   pip install --no-cache-dir -r requirements.txt

5) Create or edit `config.json` (do NOT commit it). Minimal free-first:
   {
     "google_api_key": "",
     "provider": "ollama",
     "lmstudio_base_url": "http://localhost:1234/v1",
     "lmstudio_model": "qwen2.5:7b-instruct",
     "ollama_base_url": "http://localhost:11434",
     "ollama_model": "qwen2.5:7b-instruct",
     "prefs": { "remember_last": true, "dark_mode": true },
     "default_radius_miles": 5,
     "max_results": 50
   }

6) Run the app:
   python .\main.py

Notes:
- AI features will gracefully fall back to offline stubs if LM Studio/Ollama/OpenAI are not configured. Scraping is unaffected.
- OSM results are cached under `data/cache/osm` with 24h TTL and simple LRU pruning.
- If you have your own exporters for CSV/XLSX, they will be used; otherwise the UI hides those actions gracefully.
