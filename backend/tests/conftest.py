import hashlib
import hmac
import json
import os

import pytest

SECRET = "test-secret-not-used-anywhere-else"
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://sentinel:sentinel@localhost:5432/sentinel_test")
os.environ["REDIS_URL"] = "redis://localhost:6379/15"
os.environ["GITHUB_WEBHOOK_SECRET"] = SECRET

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db.models import Base  # noqa: E402
from app.db.session import new_session  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def schema():
    # Tests use the real migration, so a broken migration fails the suite.
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def clean_tables():
    with new_session() as session:
        names = ", ".join(Base.metadata.tables)
        session.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
        session.commit()


@pytest.fixture
def queued(monkeypatch):
    """Capture enqueued run ids instead of talking to Redis."""
    ids: list[int] = []
    monkeypatch.setattr("app.github.ingest.enqueue_analysis", ids.append)
    return ids


@pytest.fixture(autouse=True)
def publish_queue(monkeypatch):
    ids: list[int] = []
    monkeypatch.setattr("app.worker.tasks.enqueue_publish", ids.append)
    return ids


@pytest.fixture(autouse=True)
def no_real_model(monkeypatch):
    """Whatever .env says, tests never call a real LLM. AI tests install their own fake."""
    monkeypatch.setattr("app.worker.tasks.llm_client", lambda: None)


@pytest.fixture
def client():
    return TestClient(app)


def payload(action="opened", head="b" * 40, title="Add login"):
    return {"action": action,
            "pull_request": {"number": 7, "title": title, "state": "open",
                             "base": {"sha": "a" * 40}, "head": {"sha": head}},
            "repository": {"id": 99, "full_name": "me/demo", "private": True},
            "installation": {"id": 5}}


@pytest.fixture
def send(client):
    def _send(body=None, delivery="d-1", event="pull_request", signature=None, raw=None):
        raw = raw if raw is not None else json.dumps(body or payload()).encode()
        signature = signature or "sha256=" + hmac.new(SECRET.encode(), raw, hashlib.sha256).hexdigest()
        return client.post("/webhooks/github", content=raw, headers={
            "X-GitHub-Event": event, "X-GitHub-Delivery": delivery,
            "X-Hub-Signature-256": signature})
    return _send
