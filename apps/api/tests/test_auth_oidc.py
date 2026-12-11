"""OIDC/JWT verification tests.

No network: a local RSA keypair signs tokens and the JWKS client is replaced by
an in-process stub. This exercises the exact code path used in production
(auth_mode=oidc) without depending on an external identity provider.
"""

from __future__ import annotations

import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.core import security
from app.core.config import settings
from app.main import app

ISSUER = "https://issuer.test"
AUDIENCE = "releasecostai-api"
KID = "test-key"
TENANT = "11111111-1111-1111-1111-111111111111"

_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_PUBLIC_KEY = _PRIVATE_KEY.public_key()


@pytest.fixture()
def oidc_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    class StubJwks:
        def get_signing_key_from_jwt(self, token: str) -> SimpleNamespace:
            return SimpleNamespace(key=_PUBLIC_KEY)

    monkeypatch.setattr(settings, "auth_mode", "oidc")
    monkeypatch.setattr(settings, "oidc_issuer", ISSUER)
    monkeypatch.setattr(settings, "oidc_audience", AUDIENCE)
    monkeypatch.setattr(security, "_build_jwks_client", lambda: StubJwks())


def _token(**overrides: object) -> str:
    now = int(time.time())
    claims: dict[str, object] = {
        "sub": "user-1",
        "tenant_id": TENANT,
        "roles": ["ADMIN"],
        "aud": AUDIENCE,
        "iss": ISSUER,
        "iat": now,
        "exp": now + 300,
    }
    claims.update(overrides)
    return jwt.encode(claims, _PRIVATE_KEY, algorithm="RS256", headers={"kid": KID})


def _client() -> TestClient:
    return TestClient(app)


def test_valid_token_is_accepted(oidc_mode: None) -> None:
    resp = _client().get("/v1/integrations", headers={"Authorization": f"Bearer {_token()}"})
    assert resp.status_code == 200


def test_missing_bearer_is_rejected(oidc_mode: None) -> None:
    assert _client().get("/v1/integrations").status_code == 401


def test_expired_token_is_rejected(oidc_mode: None) -> None:
    expired = _token(exp=int(time.time()) - 10)
    resp = _client().get("/v1/integrations", headers={"Authorization": f"Bearer {expired}"})
    assert resp.status_code == 401


def test_wrong_audience_is_rejected(oidc_mode: None) -> None:
    resp = _client().get(
        "/v1/integrations", headers={"Authorization": f"Bearer {_token(aud='other-api')}"}
    )
    assert resp.status_code == 401


def test_token_missing_tenant_claim_is_rejected(oidc_mode: None) -> None:
    token = jwt.encode(
        {
            "sub": "user-1",
            "roles": ["ADMIN"],
            "aud": AUDIENCE,
            "iss": ISSUER,
            "exp": int(time.time()) + 300,
        },
        _PRIVATE_KEY,
        algorithm="RS256",
        headers={"kid": KID},
    )
    resp = _client().get("/v1/integrations", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


def test_viewer_role_cannot_create_integration(oidc_mode: None) -> None:
    resp = _client().post(
        "/v1/integrations",
        json={"type": "aws", "name": "x"},
        headers={"Authorization": f"Bearer {_token(roles=['VIEWER'])}"},
    )
    assert resp.status_code == 403


def test_unauthenticated_request_in_header_mode_still_requires_tenant() -> None:
    # Regression guard: the dev dependency must not silently accept anonymous calls.
    assert _client().get("/v1/integrations").status_code == 400
