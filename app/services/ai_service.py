"""
AI conversation service for Pingo AI.

If AI_PROVIDER_API_KEY is set in the environment, this calls an OpenAI-compatible
/chat/completions endpoint. Otherwise it falls back to a deterministic mock
responder so the API is fully runnable/testable with zero external dependencies.
"""
import random
import re

import httpx

from app.core.config import settings
from app.models.scenario import Scenario

# ── Mock scenario dialogue banks (used when no AI key is configured) ──────────
_MOCK_BANKS: dict[str, list[str]] = {
    "sc_01": [
        "Hello! Welcome to the café. What can I get for you today? ☕",
        "Great choice! Would you like that hot or iced?",
        "Perfect. And anything to eat? We have fresh croissants today.",
        "Wonderful! That comes to €6.50. Card or cash?",
        "Here you go! Enjoy your order. Anything else?",
    ],
    "sc_05": [
        "Good morning! Please take a seat. Tell me about yourself. 💼",
        "Impressive! What makes you the right fit for this role?",
        "Can you describe a challenge you overcame at your last job?",
        "Where do you see yourself in five years?",
        "Do you have any questions for us?",
    ],
}
_MOCK_FALLBACK = [
    "That's great! Keep going — you're doing really well! 🌟",
    "Interesting! Can you tell me more about that?",
    "I see what you mean. How would you phrase that more formally?",
    "Perfect! Let's try a slightly harder phrase now.",
    "Excellent! You're making great progress.",
]

_VOCAB_HINTS: dict[str, list[str]] = {
    "sc_01": ["latte", "croissant", "espresso", "to-go", "receipt"],
    "sc_05": ["résumé", "experience", "proficiency", "deadline", "collaborate"],
}
_DEFAULT_VOCAB = ["hello", "thank you", "please", "excuse me", "sorry"]


class AIService:
    def __init__(self) -> None:
        self.enabled = bool(settings.AI_PROVIDER_API_KEY)

    def build_system_prompt(self, scenario: Scenario, language: str, level: str) -> str:
        base = scenario.system_prompt or (
            f"You are Pingo, a friendly AI language tutor. Roleplay the scenario "
            f"'{scenario.title}' ({scenario.description}). Stay in character, keep "
            f"responses to 1-3 short sentences, and gently correct the learner's "
            f"mistakes when relevant."
        )
        return (
            f"{base}\n\nThe learner is practicing {language} at {level} level. "
            f"Respond naturally as your character would, in {language}, unless "
            f"asked to translate or explain."
        )

    async def get_opening_message(self, scenario: Scenario) -> str:
        if scenario.opening_line:
            return scenario.opening_line
        bank = _MOCK_BANKS.get(scenario.id, _MOCK_FALLBACK)
        return bank[0]

    async def get_reply(
        self,
        scenario: Scenario,
        conversation_history: list[dict[str, str]],
        user_message: str,
        language: str = "es",
        level: str = "Beginner",
    ) -> str:
        if self.enabled:
            return await self._call_ai_provider(
                scenario, conversation_history, user_message, language, level
            )
        return self._mock_reply(scenario, conversation_history)

    async def _call_ai_provider(
        self,
        scenario: Scenario,
        conversation_history: list[dict[str, str]],
        user_message: str,
        language: str,
        level: str,
    ) -> str:
        system_prompt = self.build_system_prompt(scenario, language, level)
        messages = [{"role": "system", "content": system_prompt}]
        for turn in conversation_history[-10:]:
            role = "assistant" if turn["role"] == "ai" else "user"
            messages.append({"role": role, "content": turn["content"]})
        messages.append({"role": "user", "content": user_message})

        headers = {"Authorization": f"Bearer {settings.AI_PROVIDER_API_KEY}"}
        payload = {
            "model": settings.AI_MODEL,
            "messages": messages,
            "max_tokens": 200,
            "temperature": 0.8,
        }

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    f"{settings.AI_PROVIDER_BASE_URL}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
        except (httpx.HTTPError, KeyError, IndexError):
            # Graceful degradation to mock responder if the provider call fails
            return self._mock_reply(scenario, conversation_history)

    def _mock_reply(
        self, scenario: Scenario, conversation_history: list[dict[str, str]]
    ) -> str:
        bank = _MOCK_BANKS.get(scenario.id, _MOCK_FALLBACK)
        ai_turns = sum(1 for t in conversation_history if t["role"] == "ai")
        pool = bank if len(bank) > 1 else _MOCK_FALLBACK
        return pool[ai_turns % len(pool)]

    def extract_vocabulary(self, scenario: Scenario, transcript: list[str]) -> list[str]:
        hints = _VOCAB_HINTS.get(scenario.id, _DEFAULT_VOCAB)
        return hints[:4]

    def score_mastery(self, user_turn_count: int, avg_words_per_turn: float) -> int:
        base = 55 + user_turn_count * 8 + int(avg_words_per_turn)
        return max(55, min(base, 98))

    def build_feedback(self, scenario: Scenario, user_messages: list[str]) -> list[dict]:
        word_count = sum(len(re.findall(r"\w+", m)) for m in user_messages)
        avg_len = word_count / max(len(user_messages), 1)

        return [
            {
                "label": "Pronunciation",
                "emoji": "🎙️",
                "comment": "Clear and confident delivery",
                "is_positive": True,
            },
            {
                "label": "Grammar",
                "emoji": "✏️",
                "comment": (
                    "Mostly accurate — watch your verb tense"
                    if avg_len > 6
                    else "Good sentence structure overall"
                ),
                "is_positive": avg_len <= 6,
            },
            {
                "label": "Vocabulary",
                "emoji": "📖",
                "comment": f"{len(self.extract_vocabulary(scenario, user_messages))} new words used naturally",
                "is_positive": True,
            },
            {
                "label": "Fluency",
                "emoji": "💬",
                "comment": "Natural conversational pace",
                "is_positive": True,
            },
        ]


ai_service = AIService()
