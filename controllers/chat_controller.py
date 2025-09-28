# controllers/chat_controller.py
from typing import Callable
from ai.chat_agent import ChatAgent
from ai.training_store import TrainingStore
from ai.profile_engine import build_profile
import hashlib

class ChatController:
    def __init__(self, status_cb: Callable[[str], None] = lambda s: None):
        self.status = status_cb
        self.agent = ChatAgent(status_cb=self.status)
        self.store = TrainingStore()

    def train(self, notes: str) -> str:
        """Persist notes, build a structured profile, and summarize."""
        self.store.set_notes(notes or "")
        profile = build_profile(notes or "")
        self.store.set_profile(profile)
        try:
            summary = self.agent.summarize_notes(notes or "")
            if not summary.strip():
                summary = self._local_summary(profile)
        except Exception as e:
            self.status(f"[CHAT] summarize failed: {e}")
            summary = self._local_summary(profile)
        self.store.set_summary(summary)
        return "Training saved. Profile learned and summarized."

    def summary(self) -> str:
        s = self.store.get_summary()
        if s: return s
        profile = self.store.get_profile() or build_profile(self.store.get_notes() or "")
        s = self._local_summary(profile)
        self.store.set_summary(s)
        return s

    def ask(self, prompt: str) -> str:
        """Use provider if available; otherwise profile-aware offline plan/snippets."""
        profile = self.store.get_profile() or build_profile(self.store.get_notes() or "")
        enriched_prompt = self._inject_profile(prompt, profile, self.store.get_interactions(n=5))
        try:
            reply = self.agent.ask(enriched_prompt)
            if reply and reply.strip():
                self.store.log_interaction(prompt, reply)
                return reply
        except Exception as e:
            self.status(f"[CHAT ERROR] {e}")
        # Offline: varied by prompt hash + profile
        reply = self._offline_answer(prompt, profile, self.store.get_summary() or "")
        self.store.log_interaction(prompt, reply)
        return reply

    # ---------- Local logic ----------
    def _inject_profile(self, prompt: str, profile: dict, history):
        blocks = []
        blocks.append("You are a growth-minded SDR/ads coach. Be concise, actionable.")
        if profile:
            blocks.append("Brand Profile:\n" + "\n".join([
                f"- Brand: {profile.get('brand','') or 'N/A'}",
                f"- Services: {profile.get('services','')}",
                f"- ICP: {profile.get('icp','')}",
                f"- Geo: {profile.get('geo','')}",
                f"- Tone: {profile.get('tone','')}",
                f"- CTA: {profile.get('cta','')}",
            ]))
        if history:
            blocks.append("Recent Q/A:\n" + "\n".join([f"- Q: {h['prompt']} | A: {h['reply'][:120]}..." for h in history]))
        blocks.append("User Task:\n" + prompt)
        return "\n\n".join([b for b in blocks if b.strip()])

    def _local_summary(self, profile: dict) -> str:
        return (
            "What I learned (profile):\n"
            f"- Brand: {profile.get('brand','') or 'N/A'}\n"
            f"- Services: {profile.get('services','')}\n"
            f"- ICP: {profile.get('icp','')}\n"
            f"- Geo: {profile.get('geo','')}\n"
            f"- Tone: {profile.get('tone','')}\n"
            f"- CTA: {profile.get('cta','')}\n"
            f"- Proof: {profile.get('proof','')}\n"
            f"- Common objections: {profile.get('objections','') or 'N/A'}"
        )

    def _offline_answer(self, prompt: str, profile: dict, summary: str) -> str:
        seed = int(hashlib.md5(prompt.encode("utf-8")).hexdigest(), 16) % 3
        brand = profile.get("brand") or "your agency"
        tone = profile.get("tone") or "direct, ROI-driven"
        icp = profile.get("icp") or "roofers and local trades"
        geo = profile.get("geo") or "your service area"
        cta = profile.get("cta") or "Book a 10-minute audit"
        services = profile.get("services") or "Meta Ads lead gen"

        plans = [
            [
                f"Positioning — {brand}: {services} for {icp} in {geo}. Keep tone {tone}.",
                "Offer — Free 48-hour audit with 3 concrete fixes (CPL, targeting, funnel).",
                "Prospecting — Pull 30/day via OSM+GMaps; filter: weak site, <50 reviews, no recent posts.",
                "Outreach — 3-touch sequence (Day0/2/5), short opener + single CTA.",
                f"CTA — {cta}.",
            ],
            [
                "List build — export 50 targets; enrich domain, owner, phone.",
                "Creative — 1 case study, 1 testimonial, 1 Loom demo (30–45s).",
                "Openers — reference 1 quick win (“cut CPL ~30%”), ask for 2-min call.",
                "Follow-ups — alternate email/call/DM; stop after 5 touches if no signal.",
                f"Close — calendar link + {cta.lower()}.",
            ],
            [
                "Ads fast start — 1 campaign, 2 ad sets (geo + intent), 3 creatives.",
                "Landing — no nav, headline with number, calendar above the fold.",
                "Measurement — track calls/forms, weekly CPL target, pause losers fast.",
                "Retention — monthly review with 3 highlights + next test.",
            ],
        ]
        blocks = [f"Custom plan for {brand} ({tone}) — based on your training profile.\n"]
        blocks += [("\n".join([f"- {p}" for p in plan])) for plan in plans[seed:seed+2]]
        blocks.append("\nReply with 'write opener for roofer in LE65' or 'give cold call steps' to go deeper.")
        return "\n\n".join(blocks)
