import secrets
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import config
from app.main import app

HEADERS = {"X-Requested-With": "randevu"}
NOW = datetime(2026, 12, 14, 8, 0)   # Pazartesi sabahı; testler saate bağlı kalmasın


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("SETUP_CODE", "test-" + secrets.token_hex(8))
    monkeypatch.delenv("TRUST_PROXY", raising=False)
    monkeypatch.delenv("DEMO", raising=False)
    monkeypatch.delenv("COOKIE_SECURE", raising=False)
    monkeypatch.setattr(config, "now", lambda: NOW)


@pytest.fixture
def client(env):
    with TestClient(app, base_url="https://testserver", headers=HEADERS) as c:
        yield c


@pytest.fixture
def creds():
    # Her testte rastgele üretilir; kodda sabit parola yoktur.
    return {"username": "usta", "password": secrets.token_urlsafe(16)}


def setup_body(creds):
    import os
    return {"code": os.environ["SETUP_CODE"], "shop_name": "Deneme Berber", "barber_name": "Ali", **creds}


@pytest.fixture
def admin(client, creds):
    assert client.post("/api/panel/setup", json=setup_body(creds)).status_code == 201
    return client
