from datetime import datetime

from sqlalchemy import JSON, BigInteger, ForeignKey, String, UniqueConstraint, func
from sqlalchemy import DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True)}


class Installation(Base):
    __tablename__ = "installations"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)  # GitHub id
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Repository(Base):
    __tablename__ = "repositories"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)  # GitHub id
    installation_id: Mapped[int] = mapped_column(ForeignKey("installations.id"), index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    private: Mapped[bool]


class PullRequest(Base):
    __tablename__ = "pull_requests"
    __table_args__ = (UniqueConstraint("repository_id", "number"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("repositories.id"))
    number: Mapped[int]
    title: Mapped[str] = mapped_column(String(500))  # untrusted text
    state: Mapped[str] = mapped_column(String(20))


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"
    # One run per commit per analysis version: this is what makes jobs idempotent.
    __table_args__ = (UniqueConstraint("pull_request_id", "head_sha", "analysis_version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    pull_request_id: Mapped[int] = mapped_column(ForeignKey("pull_requests.id"))
    base_sha: Mapped[str] = mapped_column(String(40))
    head_sha: Mapped[str] = mapped_column(String(40))
    analysis_version: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    enqueued_at: Mapped[datetime | None]
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
    summary: Mapped[dict | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(String(300))
    risk_level: Mapped[str | None] = mapped_column(String(10))
    publish_status: Mapped[str | None] = mapped_column(String(12))  # pending | published | failed
    publish_error: Mapped[str | None] = mapped_column(String(300))
    check_run_id: Mapped[int | None] = mapped_column(BigInteger)
    review_id: Mapped[int | None] = mapped_column(BigInteger)


class ScannerResult(Base):
    __tablename__ = "scanner_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)
    scanner: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20))
    finding_count: Mapped[int]
    error: Mapped[str | None] = mapped_column(String(300))


class Finding(Base):
    __tablename__ = "findings"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(String(20))  # which tool reported it
    rule_id: Mapped[str] = mapped_column(String(120))
    severity: Mapped[str] = mapped_column(String(10))
    file_path: Mapped[str] = mapped_column(String(300))  # untrusted text
    line: Mapped[int]
    end_line: Mapped[int]
    message: Mapped[str] = mapped_column(String(500))
    in_diff: Mapped[bool | None]  # True: on a line this PR wrote. None: unknown
    comment_line: Mapped[int | None]  # first written line, where an inline comment can go
    # Filled for AI findings only.
    confidence: Mapped[str | None] = mapped_column(String(10))
    evidence: Mapped[str | None] = mapped_column(String(300))
    impact: Mapped[str | None] = mapped_column(String(500))
    suggestion: Mapped[str | None] = mapped_column(String(500))



class AppUser(Base):
    """Persistent registry of GitHub users who have signed in."""
    __tablename__ = "app_users"
    github_user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    login: Mapped[str] = mapped_column(String(100))
    avatar_url: Mapped[str | None] = mapped_column(String(300))
    repository_ids: Mapped[list] = mapped_column(JSON)
    first_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)



class DashboardSession(Base):
    """A signed-in dashboard user. Only a hash of the cookie value is stored, and no GitHub token."""
    __tablename__ = "dashboard_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    github_user_id: Mapped[int] = mapped_column(BigInteger)
    login: Mapped[str] = mapped_column(String(100))
    avatar_url: Mapped[str | None] = mapped_column(String(300))
    repository_ids: Mapped[list] = mapped_column(JSON)  # repositories this user could see at login
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"
    delivery_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event: Mapped[str] = mapped_column(String(40))
    received_at: Mapped[datetime] = mapped_column(server_default=func.now())


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(60))
    details: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
