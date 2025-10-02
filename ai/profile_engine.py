# ai/profile_engine.py
def build_profile(notes: str) -> dict:
    notes = notes or ""
    toks = [t for t in notes.lower().split() if t]
    return {"keywords": list(dict.fromkeys(toks))[:20]}
