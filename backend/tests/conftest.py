"""Shared fixtures. Tests run fully offline: no model downloads, no API keys.

Environment variables are set before the app is imported so settings pick them up.
Heavy/external components are replaced with local fakes via FastAPI dependency overrides.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="emotitrack-tests-"))
os.environ.update({
    "DEMO_MODE": "true",
    "DATABASE_URL": f"sqlite:///{(_TMP / 'test.db').as_posix()}",
    "JWT_SECRET_KEY": "test-secret-key-that-is-long-enough-for-hs256-0123456789",
    "MODEL_NAME": "",
    "SENTENCE_MODEL_NAME": "",
    "OPENAI_API_KEY": "",
    "OPENAI_MODEL": "",
    "PINECONE_API_KEY": "",
    "VECTOR_STORE": "memory",
    "RAG_EMBEDDING_PROVIDER": "tfidf",
    "LOG_LEVEL": "WARNING",
})

import pytest  # noqa: E402

from tests.fake_llm import FakeLLM  # noqa: E402
from tests.fakes import build_test_ai  # noqa: E402


@pytest.fixture
def ai_services():
    return build_test_ai()


@pytest.fixture
def client(ai_services):
    from fastapi.testclient import TestClient

    import app.models as _models  # noqa: F401 - register tables
    from app.database.base import Base
    from app.database.session import get_engine, reset_engine
    from app.main import app as fastapi_app
    from app.services.ai_container import get_ai_services

    reset_engine()
    Base.metadata.drop_all(bind=get_engine())
    Base.metadata.create_all(bind=get_engine())
    fastapi_app.dependency_overrides[get_ai_services] = lambda: ai_services
    with TestClient(fastapi_app) as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()


def _register_and_login(client, username: str, role: str = "user", password: str = "Password123") -> dict:
    response = client.post("/auth/register", json={
        "username": username, "email": f"{username}@example.com", "password": password, "role": role})
    assert response.status_code == 201, response.text
    token = client.post("/auth/login", json={"username": username, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers(client):
    return _register_and_login(client, "alice")


@pytest.fixture
def other_headers(client):
    return _register_and_login(client, "bob")


@pytest.fixture
def therapist_headers(client):
    return _register_and_login(client, "dr_tan", role="therapist")


@pytest.fixture
def other_therapist_headers(client):
    return _register_and_login(client, "dr_lee", role="therapist")


@pytest.fixture
def fake_llm():
    return FakeLLM()
