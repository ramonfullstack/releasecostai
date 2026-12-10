from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass
class EventEnvelope:
    event_id: str
    tenant_id: str
    event_type: str
    payload: dict[str, Any]


class InMemoryEventBus:
    """At-least-once delivery simulation for local/dev tests.

    Not Kafka/SQS. Real adapters are wired in worker tier (see ADR-0003).
    """

    def __init__(self) -> None:
        self.published: list[EventEnvelope] = []
        self.dead_letter: list[EventEnvelope] = []
        self._handlers: dict[str, list[Callable[[EventEnvelope], None]]] = {}
        self._inbox: set[tuple[str, str]] = set()  # (consumer, event_id)

    def subscribe(self, event_type: str, handler: Callable[[EventEnvelope], None]) -> None:
        self._handlers.setdefault(event_type, []).append(handler)

    def publish(self, event: EventEnvelope) -> None:
        self.published.append(event)
        for h in self._handlers.get(event.event_type, []):
            h(event)

    def consume_idempotent(self, *, consumer: str, event: EventEnvelope, handler: Callable[[EventEnvelope], None]) -> bool:
        key = (consumer, event.event_id)
        if key in self._inbox:
            return False
        try:
            handler(event)
            self._inbox.add(key)
            return True
        except Exception:
            self.dead_letter.append(event)
            raise
