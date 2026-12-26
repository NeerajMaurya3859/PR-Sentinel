"""Turn a verified pull_request event into exactly one analysis run."""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import (AnalysisRun, AuditEvent, Installation, PullRequest,
                           Repository, WebhookDelivery)
from app.github.events import PullRequestEvent
from app.worker.tasks import enqueue_analysis


def _get_or_create(session: Session, model, lookup: dict, defaults: dict):
    """Safe when two requests race: the database constraint decides the winner."""
    query = select(model).filter_by(**lookup)
    row = session.scalar(query)
    if row:
        return row, False
    try:
        with session.begin_nested():  # savepoint, so a conflict keeps the transaction usable
            row = model(**lookup, **defaults)
            session.add(row)
        return row, True
    except IntegrityError:
        return session.scalars(query).one(), False


def ingest(session: Session, delivery_id: str, event: PullRequestEvent, version: str) -> tuple[str, int]:
    pr_data, repo_data = event.pull_request, event.repository

    _, is_new_delivery = _get_or_create(
        session, WebhookDelivery, {"delivery_id": delivery_id}, {"event": "pull_request"})
    _get_or_create(session, Installation, {"id": event.installation.id}, {})
    repo, _ = _get_or_create(session, Repository, {"id": repo_data.id}, {
        "installation_id": event.installation.id,
        "full_name": repo_data.full_name,
        "private": repo_data.private,
    })
    repo.installation_id = event.installation.id  # changes if the app is reinstalled
    repo.full_name, repo.private = repo_data.full_name, repo_data.private

    pr, _ = _get_or_create(
        session, PullRequest, {"repository_id": repo.id, "number": pr_data.number},
        {"title": pr_data.title[:500], "state": pr_data.state})
    if is_new_delivery:
        pr.title, pr.state = pr_data.title[:500], pr_data.state

    run, created = _get_or_create(
        session, AnalysisRun,
        {"pull_request_id": pr.id, "head_sha": pr_data.head.sha, "analysis_version": version},
        {"base_sha": pr_data.base.sha})

    if is_new_delivery and run.status == "failed":
        run.status, run.enqueued_at = "queued", None
    if created:
        session.add(AuditEvent(event_type="analysis.requested",
                               details={"run_id": run.id, "delivery_id": delivery_id}))
    session.commit()

    # Publish only after commit, so the worker can always find the row.
    # The row lock makes concurrent requests take turns, so only one of them publishes.
    run = session.scalars(
        select(AnalysisRun).where(AnalysisRun.id == run.id)
        .with_for_update().execution_options(populate_existing=True)).one()
    if run.status == "queued" and run.enqueued_at is None:
        enqueue_analysis(run.id)  # raises if Redis is down; enqueued_at stays NULL
        run.enqueued_at = datetime.now(timezone.utc)
        session.commit()
        return "queued", run.id
    session.commit()  # release the lock
    return "duplicate", run.id
