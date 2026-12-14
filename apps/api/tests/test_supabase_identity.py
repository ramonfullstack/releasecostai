from __future__ import annotations

from types import SimpleNamespace
from uuid import UUID

from app.modules.identity import supabase_membership


class FakeCursor:
    def __init__(self, membership=None):
        self.membership = membership
        self.statements: list[tuple[str, tuple]] = []

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def execute(self, query, params=()):
        self.statements.append((query, params))

    def fetchone(self):
        return self.membership


class FakeConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def cursor(self):
        return self.fake_cursor


def test_first_supabase_login_creates_owner_workspace(monkeypatch):
    cursor = FakeCursor()
    monkeypatch.setattr(
        supabase_membership.psycopg,
        "connect",
        lambda *_args, **_kwargs: FakeConnection(cursor),
    )

    actor = supabase_membership.resolve_supabase_actor(
        {
            "sub": "1b80fce2-f418-45bd-9e0d-53b53e74c20d",
            "email": "ramon@example.com",
            "name": "Ramon Santos",
            "user_metadata": {"tenant_id": "attacker-controlled"},
        }
    )

    assert actor.actor_id == "1b80fce2-f418-45bd-9e0d-53b53e74c20d"
    assert UUID(actor.tenant_id)
    assert actor.role == "OWNER"
    assert actor.email == "ramon@example.com"
    assert any("INSERT INTO app.organizations" in query for query, _ in cursor.statements)
    assert any("INSERT INTO app.memberships" in query for query, _ in cursor.statements)
    assert all("attacker-controlled" not in str(params) for _, params in cursor.statements)


def test_existing_membership_supplies_server_controlled_role(monkeypatch):
    cursor = FakeCursor(("11111111-1111-1111-1111-111111111111", "VIEWER"))
    monkeypatch.setattr(
        supabase_membership.psycopg,
        "connect",
        lambda *_args, **_kwargs: FakeConnection(cursor),
    )

    actor = supabase_membership.resolve_supabase_actor(
        {"sub": "1b80fce2-f418-45bd-9e0d-53b53e74c20d", "email": "ramon@example.com"}
    )

    assert actor.tenant_id == "11111111-1111-1111-1111-111111111111"
    assert actor.role == "VIEWER"
    assert not any("INSERT INTO app.memberships" in query for query, _ in cursor.statements)


def test_supabase_identity_requires_a_valid_uuid_and_email():
    from fastapi import HTTPException
    import pytest

    with pytest.raises(HTTPException) as missing_id:
        supabase_membership.resolve_supabase_actor({"sub": "not-a-uuid", "email": "a@b.test"})
    assert missing_id.value.status_code == 401

    with pytest.raises(HTTPException) as missing_email:
        supabase_membership.resolve_supabase_actor({"sub": "1b80fce2-f418-45bd-9e0d-53b53e74c20d"})
    assert missing_email.value.status_code == 401
