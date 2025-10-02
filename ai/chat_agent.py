# ai/chat_agent.py
class ChatAgent:
    def __init__(self, status_cb=lambda s: None):
        self.status = status_cb
    def ask(self, q: str) -> str:
        return f"[AI offline] No local model configured. Your question was: {q}"
