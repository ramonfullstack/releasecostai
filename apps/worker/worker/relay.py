"""Durable outbox relay (worker tier).

Reads unpublished rows from `app.outbox_events`, dispatches them to in-process
handlers, records idempotency in `app.inbox_events`, and marks events published.
Runs as the non-superuser application role, so Postgres RLS still scopes every
tenant. Tenants are enumerated from `app.organizations` (no RLS there) and each
tenant batch runs in its own transaction with `app.tenant_id` set.

Usage:
    python -m worker.relay --once
    python -m worker.relay --loop --interval 2
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

import psycopg
from psycopg.rows import dict_row

Handler = Callable[[dict[str, Any]], None]


@dataclass
class RelayStats:
    tenants: int = 0
    claimed: int = 0
    published: int = 0
    duplicates: int = 0
    failed: int = 0
    dead_lettered: int = 0
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "tenants": self.tenants,
            "claimed": self.claimed,
            "published": self.published,
            "duplicates": self.duplicates,
            "failed": self.failed,
            "dead_lettered": self.dead_lettered,
            "errors": self.errors,
        }


def default_handlers() -> dict[str, Handler]:
    """Structured-log handlers.

    Replace with real projections/consumers as the worker grows. Handlers must
    be idempotent: the relay records delivery in the inbox, but at-least-once
    retries can still occur after a crash between handler side effects and commit.
    """

    def log(event: dict[str, Any]) -> None:
        print(
            json.dumps(
                {
                    "event": "outbox.dispatch",
                    "event_type": event["event_type"],
                    "event_id": event["id"],
                    "tenant_id": event["tenant_id"],
                    "payload": event["payload"],
                }
            ),
            flush=True,
        )

    return {
        "CloudCostIngested": log,
        "CostAnomalyDetected": log,
        "InvestigationRequested": log,
        "InvestigationCompleted": log,
        "ApprovalRequested": log,
        "ApprovalDecided": log,
    }


def _log(message: str) -> None:
    print(json.dumps({"event": "outbox.relay", "message": message}), file=sys.stderr, flush=True)


def relay_once(
    *,
    database_url: str,
    handlers: Mapping[str, Handler] | None = None,
    consumer: str = "worker-default",
    batch_size: int = 50,
    max_attempts: int = 5,
) -> RelayStats:
    handlers = handlers if handlers is not None else default_handlers()
    stats = RelayStats()

    with psycopg.connect(database_url, row_factory=dict_row, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id::text AS id FROM app.organizations WHERE status = 'active'")
            tenant_ids = [r["id"] for r in cur.fetchall()]

        for tenant_id in tenant_ids:
            stats.tenants += 1
            with conn.transaction(), conn.cursor() as cur:
                cur.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))
                cur.execute(
                    """
                    SELECT id::text AS id, tenant_id::text AS tenant_id, event_type,
                           event_version, payload, occurred_at
                    FROM app.outbox_events
                    WHERE published_at IS NULL
                      AND dead_lettered_at IS NULL
                      AND attempts < %s
                    ORDER BY occurred_at
                    LIMIT %s
                    FOR UPDATE SKIP LOCKED
                    """,
                    (max_attempts, batch_size),
                )
                events = cur.fetchall()
                stats.claimed += len(events)

                for event in events:
                    # Inbox gate: one delivery per (consumer, event_id).
                    cur.execute(
                        """
                        INSERT INTO app.inbox_events (consumer_name, event_id)
                        VALUES (%s, %s)
                        ON CONFLICT (consumer_name, event_id) DO NOTHING
                        RETURNING event_id
                        """,
                        (consumer, event["id"]),
                    )
                    if cur.fetchone() is None:
                        cur.execute(
                            "UPDATE app.outbox_events SET published_at = now() WHERE id = %s",
                            (event["id"],),
                        )
                        stats.duplicates += 1
                        continue

                    handler = handlers.get(event["event_type"])
                    try:
                        if handler is None:
                            raise LookupError(f"no handler for {event['event_type']}")
                        handler(event)
                    except Exception as exc:  # noqa: BLE001 - poison messages must not kill the relay
                        stats.failed += 1
                        stats.errors.append(f"{event['event_type']}:{event['id']}:{type(exc).__name__}")
                        attempts = 1
                        cur.execute(
                            """
                            UPDATE app.outbox_events
                            SET attempts = attempts + %s,
                                last_error = %s,
                                dead_lettered_at = CASE
                                  WHEN attempts + %s >= %s THEN now() ELSE NULL END
                            WHERE id = %s
                            RETURNING attempts, dead_lettered_at
                            """,
                            (attempts, str(exc)[:500], attempts, max_attempts, event["id"]),
                        )
                        row = cur.fetchone()
                        if row and row["dead_lettered_at"] is not None:
                            stats.dead_lettered += 1
                        # Failed deliveries must be retryable, so drop the inbox
                        # marker; attempts/dead-lettering live on the outbox row.
                        cur.execute(
                            "DELETE FROM app.inbox_events WHERE consumer_name = %s AND event_id = %s",
                            (consumer, event["id"]),
                        )
                        continue

                    cur.execute(
                        "UPDATE app.outbox_events SET published_at = now(), last_error = NULL WHERE id = %s",
                        (event["id"],),
                    )
                    stats.published += 1

    return stats


def run_loop(*, database_url: str, interval: float) -> None:
    while True:
        stats = relay_once(database_url=database_url)
        _log(json.dumps(stats.as_dict()))
        time.sleep(interval)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ReleaseCost AI durable outbox relay")
    parser.add_argument("--once", action="store_true", help="run a single pass and exit")
    parser.add_argument("--loop", action="store_true", help="run forever")
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument(
        "--database-url",
        default=os.environ.get("APP_DATABASE_URL") or os.environ.get("DATABASE_URL", ""),
    )
    args = parser.parse_args(argv)

    if not args.database_url:
        parser.error("APP_DATABASE_URL or DATABASE_URL is required")
    if not (args.once or args.loop):
        args.once = True

    if args.loop:
        run_loop(database_url=args.database_url, interval=args.interval)
        return 0

    print(json.dumps(relay_once(database_url=args.database_url).as_dict()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
