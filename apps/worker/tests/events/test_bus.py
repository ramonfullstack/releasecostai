import pytest

from worker.events.bus import EventEnvelope, InMemoryEventBus


def test_idempotent_consumer_processes_once() -> None:
    bus = InMemoryEventBus()
    seen: list[str] = []

    def handler(evt: EventEnvelope) -> None:
        seen.append(evt.event_id)

    event = EventEnvelope(event_id="e1", tenant_id="t1", event_type="InvestigationRequested", payload={})
    assert bus.consume_idempotent(consumer="projector", event=event, handler=handler) is True
    assert bus.consume_idempotent(consumer="projector", event=event, handler=handler) is False
    assert seen == ["e1"]


def test_failed_handler_goes_to_dead_letter() -> None:
    bus = InMemoryEventBus()
    event = EventEnvelope(event_id="e2", tenant_id="t1", event_type="X", payload={})

    def boom(_: EventEnvelope) -> None:
        raise RuntimeError("fail")

    with pytest.raises(RuntimeError):
        bus.consume_idempotent(consumer="c1", event=event, handler=boom)
    assert bus.dead_letter[0].event_id == "e2"
