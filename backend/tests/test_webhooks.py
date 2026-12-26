import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.db.models import AnalysisRun, WebhookDelivery
from app.db.session import new_session
from tests.conftest import payload


def count(model):
    with new_session() as session:
        return session.scalar(select(func.count()).select_from(model))


def test_opened_event_queues_one_run(send, queued):
    response = send()
    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    assert len(queued) == 1 and count(AnalysisRun) == 1


def test_same_delivery_twice_queues_once(send, queued):
    send()
    assert send().json()["status"] == "duplicate"
    assert len(queued) == 1 and count(WebhookDelivery) == 1


def test_new_delivery_for_same_commit_queues_once(send, queued):
    send(delivery="d-1")
    send(payload("reopened"), delivery="d-2")
    assert len(queued) == 1 and count(AnalysisRun) == 1


def test_new_commit_creates_new_run(send, queued):
    send(delivery="d-1")
    send(payload("synchronize", head="c" * 40), delivery="d-2")
    assert len(queued) == 2 and count(AnalysisRun) == 2


def test_bad_signature_stores_nothing(send, queued):
    response = send(signature="sha256=" + "0" * 64)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_signature"
    assert not queued and count(WebhookDelivery) == 0


@pytest.mark.parametrize("kwargs", [{"event": "issues"}, {"body": payload("closed")}])
def test_unhandled_events_are_ignored(send, queued, kwargs):
    assert send(**kwargs).json() == {"status": "ignored"}
    assert not queued


def test_ping(send):
    assert send(event="ping").json() == {"status": "pong"}


@pytest.mark.parametrize("raw", [b"not json", b"[]", b'{"action": "opened"}'])
def test_invalid_payload(send, queued, raw):
    assert send(raw=raw).status_code == 400
    assert not queued


def test_invalid_commit_sha_is_rejected(send, queued):
    assert send(payload(head="--upload-pack=x")).status_code == 400


def test_oversized_body(send, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_webhook_bytes", 10)
    assert send().status_code == 413


def test_queue_outage_is_recovered_by_redelivery(send, monkeypatch):
    def down(_):
        raise ConnectionError("redis down")

    monkeypatch.setattr("app.github.ingest.enqueue_analysis", down)
    assert send().status_code == 503
    sent: list[int] = []
    monkeypatch.setattr("app.github.ingest.enqueue_analysis", sent.append)
    assert send().json()["status"] == "queued"
    assert len(sent) == 1 and count(AnalysisRun) == 1


def test_concurrent_events_publish_one_job(send, monkeypatch):
    sent: list[int] = []

    def slow_publish(run_id):
        time.sleep(0.05)  # widen the race window
        sent.append(run_id)

    monkeypatch.setattr("app.github.ingest.enqueue_analysis", slow_publish)
    with ThreadPoolExecutor(8) as pool:
        responses = list(pool.map(lambda i: send(delivery=f"d-{i}"), range(8)))
    assert {r.status_code for r in responses} == {202}
    assert len(sent) == 1 and count(AnalysisRun) == 1
