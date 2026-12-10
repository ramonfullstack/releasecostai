from __future__ import annotations

import uuid
from contextvars import ContextVar

correlation_id_var: ContextVar[str] = ContextVar("correlation_id", default="-")


def get_correlation_id() -> str:
    return correlation_id_var.get()


def set_correlation_id(value: str | None) -> str:
    cid = value or str(uuid.uuid4())
    correlation_id_var.set(cid)
    return cid
