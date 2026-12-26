import logging
from datetime import datetime, timedelta, timezone

from celery.exceptions import SoftTimeLimitExceeded
from sentinel_ai import LLMClient
from sqlalchemy import and_, or_, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.analysis.pipeline import analyze
from app.config import get_settings
from app.db.models import AnalysisRun
from app.db.session import new_session
from app.github.client import (ANALYSIS_PERMISSIONS, PUBLISH_PERMISSIONS, GitHubClient,
                               GitHubUnavailable)
from app.publish.publisher import publish
from app.worker.celery_app import celery

log = logging.getLogger(__name__)


def claim_run(session: Session, run_id: int) -> bool:
    """Atomically take a run. Returns False if someone else has it or it is done."""
    now = datetime.now(timezone.utc)
    stale_before = now - timedelta(seconds=get_settings().stale_run_seconds)
    result = session.execute(
        update(AnalysisRun)
        .where(AnalysisRun.id == run_id,
               or_(AnalysisRun.status == "queued",
                   and_(AnalysisRun.status == "running", AnalysisRun.started_at < stale_before)))
        .values(status="running", started_at=now))
    session.commit()
    return result.rowcount == 1


def github_client(installation_id: int, repository_id: int,
                  permissions: dict = ANALYSIS_PERMISSIONS) -> GitHubClient:
    settings = get_settings()
    if not settings.github_app_id or not settings.github_private_key_b64:
        raise RuntimeError("GITHUB_APP_ID and GITHUB_PRIVATE_KEY_B64 are not set")
    return GitHubClient.for_installation(
        settings.github_app_id, settings.github_private_key_b64.get_secret_value(),
        installation_id, repository_id, permissions)


def llm_client() -> LLMClient | None:
    settings = get_settings()
    if not settings.llm_model or not settings.llm_base_url:
        return None
    key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else None
    return LLMClient(settings.llm_base_url, settings.llm_model, key, timeout=45, attempts=2)


def _set_status(run_id: int, status: str, error: str | None = None) -> None:
    finished = None if status == "queued" else datetime.now(timezone.utc)
    with new_session() as session:
        session.execute(update(AnalysisRun).where(AnalysisRun.id == run_id).values(
            status=status, error=error, finished_at=finished))
        session.commit()


@celery.task(name="analysis.process", bind=True, max_retries=5,
             soft_time_limit=480, time_limit=510)
def process_analysis(self, run_id: int) -> None:
    try:
        with new_session() as session:
            if not claim_run(session, run_id):
                log.info("run %s skipped: already taken or finished", run_id)
                return
            analyze(session, run_id, github_client, llm_client())
            run = session.get(AnalysisRun, run_id)
            run.finished_at, run.error = datetime.now(timezone.utc), None
            session.commit()
            log.info("run %s %s", run_id, run.status)
        try:
            enqueue_publish(run_id)
        except Exception:  # the analysis is saved; requeue will publish it later
            log.exception("run %s: could not queue publishing", run_id)
    except (OperationalError, GitHubUnavailable) as exc:
        if self.request.retries >= self.max_retries:
            _set_status(run_id, "failed", "gave up after retries")
            raise
        delay = getattr(exc, "retry_after", 0) or min(2 ** self.request.retries * 5, 300)
        _set_status(run_id, "queued", "waiting to retry")  # release, or the retry cannot claim it
        raise self.retry(exc=exc, countdown=delay)
    except SoftTimeLimitExceeded:
        _set_status(run_id, "failed", "analysis timed out")
    except Exception as exc:
        _set_status(run_id, "failed", f"{type(exc).__name__}: {exc}"[:300])
        raise


def _publish_failed(run_id: int, error: str) -> None:
    with new_session() as session:
        session.execute(update(AnalysisRun).where(AnalysisRun.id == run_id).values(
            publish_status="failed", publish_error=error[:300]))
        session.commit()


# A separate task, so a GitHub failure while posting never repeats the scan.
@celery.task(name="analysis.publish", bind=True, max_retries=5, soft_time_limit=90, time_limit=120)
def publish_results(self, run_id: int) -> None:
    def client(installation_id: int, repository_id: int):
        return github_client(installation_id, repository_id, PUBLISH_PERMISSIONS)

    try:
        with new_session() as session:
            publish(session, run_id, client)
    except (OperationalError, GitHubUnavailable) as exc:
        if self.request.retries >= self.max_retries:
            _publish_failed(run_id, "gave up after retries")
            raise
        delay = getattr(exc, "retry_after", 0) or min(2 ** self.request.retries * 5, 300)
        raise self.retry(exc=exc, countdown=delay)
    except Exception as exc:
        _publish_failed(run_id, f"{type(exc).__name__}: {exc}")
        raise


def enqueue_publish(run_id: int) -> None:
    publish_results.delay(run_id)


def enqueue_analysis(run_id: int) -> None:
    process_analysis.delay(run_id)
