from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ModelResponse:
    provider: str
    model: str
    content: str
    tokens_in: int = 0
    tokens_out: int = 0


class LLMProvider(Protocol):
    name: str

    def generate(self, prompt: str, *, model: str | None = None) -> ModelResponse: ...


class MockProvider:
    """Deterministic provider for tests/dev. No external calls."""

    name = "mock"

    def generate(self, prompt: str, *, model: str | None = None) -> ModelResponse:
        content = f"MOCK_SUMMARY:{prompt[:120]}"
        return ModelResponse(provider=self.name, model=model or "mock-1", content=content)


@dataclass
class ModelRouter:
    primary: LLMProvider
    fallback: LLMProvider | None = None

    def generate(self, prompt: str, *, model: str | None = None) -> ModelResponse:
        try:
            return self.primary.generate(prompt, model=model)
        except Exception:
            if not self.fallback:
                raise
            return self.fallback.generate(prompt, model=model)
