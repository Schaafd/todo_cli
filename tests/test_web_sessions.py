"""Lifecycle tests for the optional web services, all using disposable account data."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from todo_cli.webapp.database import DatabaseManager
from todo_cli.webapp.session_settings import account_database, signing_key
from todo_cli.webapp.server import auth, database
from todo_cli.webapp.server.app import app


def test_unconfigured_keys_are_ephemeral_and_explicit_keys_are_validated(monkeypatch):
    name = "ZEN_TEST_SIGNING_KEY"
    monkeypatch.delenv(name, raising=False)
    first = signing_key(name, "HS256")
    assert len(first) >= 64
    assert first != signing_key(name, "HS256")
    monkeypatch.setenv(name, first)
    assert signing_key(name, "HS512") == first
    with pytest.raises(ValueError, match="algorithm"):
        signing_key(name, "unknown")
    for short in ["", " " * 64, "temporary"]:
        monkeypatch.setenv(name, short)
        with pytest.raises(ValueError, match="32 random bytes"):
            signing_key(name, "HS256")


@pytest.mark.parametrize("legacy_api", [True, False])
def test_default_stores_do_not_overwrite_another_services_users(tmp_path: Path, legacy_api):
    legacy = tmp_path / "webapp.db"
    if legacy_api:
        database.UserDatabase(legacy).create_user("ember", "ember@example.com", "unused")
    else:
        DatabaseManager(legacy).create_user("ember", "ember@example.com", "sample-pass")
    before = legacy.read_bytes()
    assert account_database(tmp_path, api=legacy_api) == legacy
    other = account_database(tmp_path, api=not legacy_api)
    assert other != legacy
    (DatabaseManager if legacy_api else database.UserDatabase)(other)
    assert legacy.read_bytes() == before
    assert account_database(tmp_path, api=legacy_api) == legacy
    assert account_database(tmp_path, api=not legacy_api) == other


@pytest.fixture()
def service(tmp_path, monkeypatch):
    db = database.UserDatabase(tmp_path / "test-web-sessions.db")
    instance = auth.AuthService(db)
    monkeypatch.setattr(database, "_db_instance", db)
    monkeypatch.setattr(auth, "_auth_service", instance)
    return instance


def test_api_refresh_consumes_the_old_pair_and_logout_closes_only_one_device(service):
    user = service.db.create_user("ember", "ember@example.com", "unused")
    first = service.create_tokens(user)
    second = service.create_tokens(user)
    assert len(service.db.get_user_sessions(user.id)) == 4
    updated = service.refresh_tokens(first.refresh_token)
    assert updated and service.get_current_user(updated.access_token) == user
    assert service.get_current_user(first.access_token) is None
    assert service.refresh_tokens(first.refresh_token) is None
    assert service.revoke_token(updated.access_token)
    assert service.get_current_user(updated.access_token) is None
    assert service.refresh_tokens(updated.refresh_token) is None
    assert service.get_current_user(second.access_token) == user
    assert service.revoke_all_user_tokens(user.id) == 2
    assert service.get_current_user(second.access_token) is None
    assert service.refresh_tokens(second.refresh_token) is None


def test_parallel_refreshes_do_not_leave_two_sessions(service):
    user = service.db.create_user("ember", "ember@example.com", "unused")
    first = service.create_tokens(user)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(service.refresh_tokens, [first.refresh_token] * 2))
    assert sum(pair is not None for pair in results) == 1
    assert len(service.db.get_user_sessions(user.id)) == 2


def test_disabled_account_loses_access_and_refresh(service):
    user = service.db.create_user("ember", "ember@example.com", "unused")
    pair = service.create_tokens(user)
    user.is_active = False
    assert service.db.update_user(user)
    assert service.get_current_user(pair.access_token) is None
    assert service.refresh_tokens(pair.refresh_token) is None


def test_web_api_logout_by_cookie_closes_the_pair(service):
    with TestClient(app, base_url="https://testserver") as client:
        response = client.post("/api/auth/register", json={
            "username": "ember", "email": "ember@example.com", "password": "sample-pass",
        })
        assert response.status_code in (200, 201)
        assert response.headers["cache-control"] == "no-store"
        assert "HttpOnly" in response.headers["set-cookie"]
        assert "Secure" in response.headers["set-cookie"]
        assert client.post("/api/auth/refresh").status_code == 200
        assert client.post("/api/auth/logout").status_code == 200
        assert "refresh_token" not in client.cookies
        assert not service.db.get_user_sessions(1)
        assert client.post("/api/auth/refresh").status_code == 401
