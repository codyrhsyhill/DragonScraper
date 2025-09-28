import os
from ai.ai_engine import AIEngine

class TrainAIController:
    def __init__(self, status_callback):
        self.status_callback = status_callback
        self.ai = AIEngine()
        self.instructions_path = "ai_instructions.txt"

    def train_ai(self, leads, instructions_text=None):
        # Save optional guidance so your model evolution is reproducible
        if instructions_text:
            try:
                with open(self.instructions_path, "w", encoding="utf-8") as f:
                    f.write(instructions_text.strip())
            except Exception as e:
                self.status_callback(f"Could not save instructions: {e}")

        # Retrain from stored feedback (AIEngine manages its own dataset)
        self.ai.train_model()
        self.status_callback("AI retraining triggered.")

    def reset_ai(self):
        # Wipe local memory to start fresh
        for path in (self.ai.feedback_file, self.ai.model_file):
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
            except Exception as e:
                self.status_callback(f"Reset note: {e}")
        self.ai.features, self.ai.labels, self.ai.model = [], [], None
        self.status_callback("AI memory reset.")
