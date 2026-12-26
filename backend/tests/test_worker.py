from datetime import datetime, timedelta, timezone

import pytest
from celery.exceptions import Retry
from sqlalchemy.exc import OperationalError

from app.db.models import AnalysisRun
from app.db.session import new_session
from app.github.client import GitHubUnavailable
from app.worker import requeue as requeue_module
from app.worker.tasks import claim_run, process_analysis


def only_run(**changes):
    with new_session() as session:
        run = session.query(AnalysisRun).one()
        for key, value in changes.items():
            setattr(run, key, value)
        session.commit()
        return run


def test_worker_processes_a_run_once(send, queued, monkeypatch):
    def fake_analyze(session, run_id, *_):
        session.get(AnalysisRun, run_id).status = "completed"

    monkeypatch.setattr("app.worker.tasks.analyze", fake_analyze)
    send()
    process_analysis(queued[0])
    first_finish = only_run().finished_at
    process_analysis(queued[0])  # redelivered message
    run = only_run()
    assert run.status == "completed" and run.finished_at == first_finish


def test_only_stale_running_runs_can_be_reclaimed(send, queued):
    send()
    now = datetime.now(timezone.utc)
    only_run(status="running", started_at=now)
    with new_session() as session:
        assert not claim_run(session, queued[0])
    only_run(started_at=now - timedelta(hours=1))
    with new_session() as session:
        assert claim_run(session, queued[0])


def test_requeue_picks_up_unsent_runs(send, queued, monkeypatch):
    send()
    only_run(enqueued_at=None)
    sent: list[int] = []
    monkeypatch.setattr(requeue_module, "enqueue_analysis", sent.append)
    assert requeue_module.requeue() == 1 and sent == queued


@pytest.mark.parametrize("error", [OperationalError("x", {}, Exception()),
                                   GitHubUnavailable("rate limited", 30)])
def test_retryable_error_releases_the_run(send, queued, monkeypatch, error):
    def broken(*_):
        raise error

    def fake_retry(**kwargs):
        raise Retry()

    monkeypatch.setattr("app.worker.tasks.analyze", broken)
    monkeypatch.setattr(process_analysis, "retry", fake_retry)
    send()
    with pytest.raises(Retry):
        process_analysis(queued[0])
    assert only_run().status == "queued"  # so the retry can claim it again


def test_unexpected_error_marks_run_failed(send, queued, monkeypatch):
    def broken(*_):
        raise ValueError("boom")

    monkeypatch.setattr("app.worker.tasks.analyze", broken)
    send()
    with pytest.raises(ValueError):
        process_analysis(queued[0])
    assert only_run().status == "failed"
