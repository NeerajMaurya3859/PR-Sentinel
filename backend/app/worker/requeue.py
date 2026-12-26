"""Recover runs that never reached Redis or lost their worker.

Usage: python -m app.worker.requeue
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select

from app.config import get_settings
from app.db.models import AnalysisRun
from app.db.session import new_session
from app.worker.tasks import enqueue_analysis, enqueue_publish

def requeue() -> int:
    stale_before = datetime.now(timezone.utc) - timedelta(seconds=get_settings().stale_run_seconds)
    with new_session() as session:
        runs = session.scalars(select(AnalysisRun).where(or_(
            and_(AnalysisRun.status == "queued",
                 or_(AnalysisRun.enqueued_at.is_(None), AnalysisRun.enqueued_at < stale_before)),
            and_(AnalysisRun.status == "running", AnalysisRun.started_at < stale_before)))).all()
        for run in runs:
            enqueue_analysis(run.id)
            run.enqueued_at = datetime.now(timezone.utc)
            session.commit()
        # Analysed but never posted, including ones that gave up.
        unposted = session.scalars(select(AnalysisRun.id).where(
            AnalysisRun.publish_status.in_(("pending", "failed")))).all()
        for run_id in unposted:
            session.get(AnalysisRun, run_id).publish_status = "pending"
            session.commit()
            enqueue_publish(run_id)
    return len(runs) + len(unposted)


if __name__ == "__main__":
    print(f"requeued {requeue()} run(s)")
