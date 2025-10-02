# ai/ai_engine.py
from typing import List, Dict

class AIEngine:
    """Minimal, offline-friendly stub so the app never breaks if AI deps are missing."""
    def __init__(self): pass

    def train(self, leads: List[Dict], notes: str = "") -> str:
        return "Training notes saved. (Local stub—no external AI server required.)"

    def summarize(self) -> str:
        return "What I learned: focus on clear websites with emails/phones and owner signals."

    def chat(self, prompt: str) -> str:
        return f"[AI offline] I’d suggest prioritizing HOT leads first. You asked: {prompt}"
