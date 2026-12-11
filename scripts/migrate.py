"""Minimal forward-only migration runner.

Applies SQL files in order:
  1. infra/db/init/*.sql
  2. infra/db/migrations/*.sql

Each file runs once and is recorded in app.schema_migrations.
Usage:
  uv run python ../../scripts/migrate.py            # uses DATABASE_URL env
  uv run python ../../scripts/migrate.py <db_url>
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]
INIT_DIR = ROOT / "infra" / "db" / "init"
MIGRATIONS_DIR = ROOT / "infra" / "db" / "migrations"


def _files() -> list[Path]:
    files = sorted(INIT_DIR.glob("*.sql")) + sorted(MIGRATIONS_DIR.glob("*.sql"))
    return files


def apply(database_url: str) -> list[str]:
    applied: list[str] = []
    with psycopg.connect(database_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS app")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS app.schema_migrations (
                  filename TEXT PRIMARY KEY,
                  applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )
            cur.execute("SELECT filename FROM app.schema_migrations")
            done = {row[0] for row in cur.fetchall()}

        for path in _files():
            name = path.name
            if name in done:
                continue
            sql = path.read_text()
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute(sql)
                    cur.execute("INSERT INTO app.schema_migrations (filename) VALUES (%s)", (name,))
            applied.append(name)

    return applied


def main() -> None:
    url = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("DATABASE_URL", "")
    if not url:
        raise SystemExit("DATABASE_URL not set and no URL argument provided")
    applied = apply(url)
    if applied:
        print("applied:", ", ".join(applied))
    else:
        print("no pending migrations")


if __name__ == "__main__":
    main()
