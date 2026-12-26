"""Read-only API for the dashboard. Every query is limited to the signed-in user's repositories."""
import shutil
from datetime import datetime, timedelta, timezone
from typing import Literal
from urllib.parse import quote, urlparse

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sentinel_ai.prompt import MAX_PROMPT_CHARS
from sqlalchemy import func, or_, select

from app.api.auth import CurrentUser, current_user
from app.api.errors import ApiError
from app.config import get_settings
from app.db.models import AnalysisRun, Finding, PullRequest, Repository, ScannerResult
from app.db.session import new_session
from app.diff.collect import MAX_FILE_BYTES, MAX_FILES, MAX_TOTAL_BYTES

router = APIRouter(prefix="/api/v1", tags=["dashboard"], dependencies=[Depends(current_user)])

FINISHED = ("completed", "partial")
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}
COUNTED = or_(Finding.in_diff.is_(None), Finding.in_diff.is_(True))  # same rule as the risk level
RunStatus = Literal["queued", "running", "completed", "partial", "failed"]


#  response shapes 

class SeverityCounts(BaseModel):
    high: int = 0
    medium: int = 0
    low: int = 0


class RunSummary(BaseModel):
    id: int
    status: str
    risk_level: str | None
    publish_status: str | None
    head_sha: str
    created_at: datetime
    finished_at: datetime | None
    findings: SeverityCounts


class RunListItem(RunSummary):
    repository: str
    pull_request_id: int
    pull_request_number: int
    pull_request_title: str


class RunPage(BaseModel):
    total: int
    items: list[RunListItem]


class PullRequestItem(BaseModel):
    id: int
    number: int
    title: str
    state: str
    repository_id: int
    repository: str
    url: str
    latest_run: RunSummary | None


class PullRequestPage(BaseModel):
    total: int
    items: list[PullRequestItem]


class RepositoryItem(BaseModel):
    id: int
    full_name: str
    private: bool
    url: str
    pull_request_count: int
    run_count: int
    last_analysis_at: datetime | None


class DayCount(BaseModel):
    date: str
    total: int
    failed: int


class FindingDay(BaseModel):
    date: str
    critical: int  # exposed secrets
    high: int      # high findings other than secrets
    medium: int
    low: int


class Overview(BaseModel):
    repositories: int
    pull_requests: int
    pull_requests_analyzed: int
    findings: SeverityCounts
    exposed_secrets: int  # secrets are included in findings.high; shown apart because they are critical
    findings_by_source: dict[str, int]
    pr_risk_levels: dict[str, int]
    run_statuses: dict[str, int]
    runs_per_day: list[DayCount]
    findings_per_day: list[FindingDay]  # counted findings in each PR's last finished analysis of that day
    recent_runs: list[RunListItem]


class FindingOut(BaseModel):
    id: int
    source: str  # semgrep | gitleaks | ai
    rule_id: str
    severity: str
    file_path: str
    line: int
    end_line: int
    message: str
    counted: bool  # on a line this PR wrote (or unknown), so it counts toward the risk level
    confidence: str | None
    evidence: str | None
    impact: str | None
    suggestion: str | None
    github_url: str


class ScannerOut(BaseModel):
    scanner: str
    status: str
    finding_count: int
    error: str | None


class SkippedFile(BaseModel):
    path: str
    reason: str


class RunDetail(RunSummary):
    base_sha: str
    analysis_version: str
    started_at: datetime | None
    error: str | None
    publish_error: str | None
    repository_id: int
    repository: str
    private: bool
    pull_request_id: int
    pull_request_number: int
    pull_request_title: str
    pull_request_state: str
    pull_request_url: str
    scanners: list[ScannerOut]
    ai: dict
    files_scanned: int
    skipped_files: list[SkippedFile]
    changed_symbols: dict[str, list[str]]
    all_findings: list[FindingOut]


class SettingsOut(BaseModel):
    github_app_configured: bool
    login_configured: bool
    public_url: str
    accessible_repositories: int
    ai_enabled: bool
    ai_model: str | None
    ai_provider_host: str | None
    scanners: dict[str, bool]
    analysis_version: str
    session_hours: int
    limits: dict[str, int]


# helpers 

def _repo_url(full_name: str) -> str:
    return f"https://github.com/{full_name}"


def _file_url(full_name: str, sha: str, path: str, line: int) -> str:
    return f"{_repo_url(full_name)}/blob/{sha}/{quote(path, safe='/')}#L{line}"


def _counts(db, run_ids: list[int]) -> dict[int, SeverityCounts]:
    result = {i: SeverityCounts() for i in run_ids}
    if run_ids:
        rows = db.execute(select(Finding.run_id, Finding.severity, func.count()).where(
            Finding.run_id.in_(run_ids), COUNTED).group_by(Finding.run_id, Finding.severity))
        for run_id, severity, n in rows:
            if severity in ("high", "medium", "low"):
                setattr(result[run_id], severity, n)
    return result


def _summary(run: AnalysisRun, counts: SeverityCounts) -> dict:
    return dict(id=run.id, status=run.status, risk_level=run.risk_level,
                publish_status=run.publish_status, head_sha=run.head_sha,
                created_at=run.created_at, finished_at=run.finished_at, findings=counts)


def _run_items(db, rows) -> list[RunListItem]:
    counts = _counts(db, [run.id for run, _, _ in rows])
    return [RunListItem(**_summary(run, counts[run.id]), repository=repo.full_name,
                        pull_request_id=pr.id, pull_request_number=pr.number,
                        pull_request_title=pr.title) for run, pr, repo in rows]


def _scoped_runs(user: CurrentUser):
    return (select(AnalysisRun, PullRequest, Repository)
            .join(PullRequest, PullRequest.id == AnalysisRun.pull_request_id)
            .join(Repository, Repository.id == PullRequest.repository_id)
            .where(Repository.id.in_(user.repository_ids)))


def _latest_finished_run_ids(user: CurrentUser):
    return (select(func.max(AnalysisRun.id))
            .join(PullRequest, PullRequest.id == AnalysisRun.pull_request_id)
            .where(AnalysisRun.status.in_(FINISHED), PullRequest.repository_id.in_(user.repository_ids))
            .group_by(AnalysisRun.pull_request_id))


# endpoints 

@router.get("/overview", response_model=Overview, summary="Totals for the dashboard")
def overview(user: CurrentUser = Depends(current_user)):
    ids = user.repository_ids
    with new_session() as db:
        latest = _latest_finished_run_ids(user)
        severities = SeverityCounts()
        by_source: dict[str, int] = {}
        secrets_found = 0
        for severity, source, n in db.execute(
                select(Finding.severity, Finding.source, func.count())
                .where(Finding.run_id.in_(latest), COUNTED).group_by(Finding.severity, Finding.source)):
            if severity in ("high", "medium", "low"):
                setattr(severities, severity, getattr(severities, severity) + n)
            by_source[source] = by_source.get(source, 0) + n
            secrets_found += n if source == "gitleaks" else 0

        since = (datetime.now(timezone.utc) - timedelta(days=29)).date()
        day = func.date(func.timezone("UTC", AnalysisRun.created_at))
        per_day = {str(d): (t, f) for d, t, f in db.execute(
            select(day, func.count(), func.count().filter(AnalysisRun.status == "failed"))
            .join(PullRequest, PullRequest.id == AnalysisRun.pull_request_id)
            .where(PullRequest.repository_id.in_(ids), day >= since).group_by(day))}
        days = [DayCount(date=str(since + timedelta(days=i)),
                         total=per_day.get(str(since + timedelta(days=i)), (0, 0))[0],
                         failed=per_day.get(str(since + timedelta(days=i)), (0, 0))[1])
                for i in range(30)]

        # Findings trend: for every pull request, take its last finished analysis of each day, then count its findings.
        last_of_day = (select(func.max(AnalysisRun.id))
                       .join(PullRequest, PullRequest.id == AnalysisRun.pull_request_id)
                       .where(AnalysisRun.status.in_(FINISHED), PullRequest.repository_id.in_(ids), day >= since)
                       .group_by(AnalysisRun.pull_request_id, day))
        found: dict[str, dict[str, int]] = {}
        for d, severity, source, n in db.execute(
                select(day, Finding.severity, Finding.source, func.count())
                .join(AnalysisRun, AnalysisRun.id == Finding.run_id)
                .where(Finding.run_id.in_(last_of_day), COUNTED).group_by(day, Finding.severity, Finding.source)):
            bucket = "critical" if source == "gitleaks" else severity
            if bucket in ("critical", "high", "medium", "low"):
                found.setdefault(str(d), {}).setdefault(bucket, 0)
                found[str(d)][bucket] += n
        finding_days = [FindingDay(date=str(since + timedelta(days=i)),
                                   **{k: found.get(str(since + timedelta(days=i)), {}).get(k, 0)
                                      for k in ("critical", "high", "medium", "low")})
                        for i in range(30)]

        recent = db.execute(_scoped_runs(user).order_by(AnalysisRun.id.desc()).limit(8)).all()
        return Overview(
            repositories=db.scalar(select(func.count()).select_from(Repository)
                                   .where(Repository.id.in_(ids))) or 0,
            pull_requests=db.scalar(select(func.count()).select_from(PullRequest)
                                    .where(PullRequest.repository_id.in_(ids))) or 0,
            pull_requests_analyzed=db.scalar(select(func.count()).select_from(latest.subquery())) or 0,
            findings=severities, exposed_secrets=secrets_found, findings_by_source=by_source,
            pr_risk_levels=dict(db.execute(
                select(func.coalesce(AnalysisRun.risk_level, "unknown"), func.count())
                .where(AnalysisRun.id.in_(latest)).group_by(AnalysisRun.risk_level)).all()),
            run_statuses=dict(db.execute(
                select(AnalysisRun.status, func.count())
                .join(PullRequest, PullRequest.id == AnalysisRun.pull_request_id)
                .where(PullRequest.repository_id.in_(ids)).group_by(AnalysisRun.status)).all()),
            runs_per_day=days, findings_per_day=finding_days, recent_runs=_run_items(db, recent))


@router.get("/repositories", response_model=list[RepositoryItem], summary="Repositories you can access")
def repositories(user: CurrentUser = Depends(current_user)):
    with new_session() as db:
        rows = db.execute(
            select(Repository, func.count(func.distinct(PullRequest.id)), func.count(AnalysisRun.id),
                   func.max(AnalysisRun.created_at))
            .outerjoin(PullRequest, PullRequest.repository_id == Repository.id)
            .outerjoin(AnalysisRun, AnalysisRun.pull_request_id == PullRequest.id)
            .where(Repository.id.in_(user.repository_ids))
            .group_by(Repository.id).order_by(Repository.full_name)).all()
        return [RepositoryItem(id=r.id, full_name=r.full_name, private=r.private,
                               url=_repo_url(r.full_name), pull_request_count=prs, run_count=runs,
                               last_analysis_at=last) for r, prs, runs, last in rows]


@router.get("/pull-requests", response_model=PullRequestPage, summary="Pull requests, newest activity first")
def pull_requests(repository_id: int | None = None, limit: int = Query(25, ge=1, le=100),
                  offset: int = Query(0, ge=0), user: CurrentUser = Depends(current_user)):
    with new_session() as db:
        base = (select(PullRequest, Repository)
                .join(Repository, Repository.id == PullRequest.repository_id)
                .where(Repository.id.in_(user.repository_ids)))
        if repository_id is not None:
            base = base.where(Repository.id == repository_id)
        total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
        last_run = (select(func.max(AnalysisRun.id)).where(AnalysisRun.pull_request_id == PullRequest.id)
                    .correlate(PullRequest).scalar_subquery())
        page = db.execute(base.order_by(last_run.desc().nulls_last(), PullRequest.id.desc())
                          .limit(limit).offset(offset)).all()
        pr_ids = [pr.id for pr, _ in page]
        latest = {}
        if pr_ids:
            runs = db.scalars(select(AnalysisRun).where(AnalysisRun.id.in_(
                select(func.max(AnalysisRun.id)).where(AnalysisRun.pull_request_id.in_(pr_ids))
                .group_by(AnalysisRun.pull_request_id)))).all()
            counts = _counts(db, [r.id for r in runs])
            latest = {r.pull_request_id: RunSummary(**_summary(r, counts[r.id])) for r in runs}
        return PullRequestPage(total=total, items=[
            PullRequestItem(id=pr.id, number=pr.number, title=pr.title, state=pr.state,
                            repository_id=repo.id, repository=repo.full_name,
                            url=f"{_repo_url(repo.full_name)}/pull/{pr.number}",
                            latest_run=latest.get(pr.id)) for pr, repo in page])


@router.get("/runs", response_model=RunPage, summary="Analysis runs, newest first")
def runs(pull_request_id: int | None = None, repository_id: int | None = None,
         status: RunStatus | None = None, limit: int = Query(25, ge=1, le=100),
         offset: int = Query(0, ge=0), user: CurrentUser = Depends(current_user)):
    with new_session() as db:
        query = _scoped_runs(user)
        if pull_request_id is not None:
            query = query.where(PullRequest.id == pull_request_id)
        if repository_id is not None:
            query = query.where(Repository.id == repository_id)
        if status:
            query = query.where(AnalysisRun.status == status)
        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = db.execute(query.order_by(AnalysisRun.id.desc()).limit(limit).offset(offset)).all()
        return RunPage(total=total, items=_run_items(db, rows))


@router.get("/runs/{run_id}", response_model=RunDetail, summary="One run with all findings")
def run_detail(run_id: int, user: CurrentUser = Depends(current_user)):
    with new_session() as db:
        row = db.execute(_scoped_runs(user).where(AnalysisRun.id == run_id)).first()
        if not row:  # 404 also when the run belongs to a repository you cannot see
            raise ApiError(404, "not_found", "Run not found")
        run, pr, repo = row
        findings = sorted(db.scalars(select(Finding).where(Finding.run_id == run_id)).all(),
                          key=lambda f: (SEVERITY_ORDER.get(f.severity, 3), f.file_path, f.line))
        scanners = db.scalars(select(ScannerResult).where(ScannerResult.run_id == run_id)
                              .order_by(ScannerResult.scanner)).all()
        summary = run.summary or {}
        return RunDetail(
            **_summary(run, _counts(db, [run.id])[run.id]),
            base_sha=run.base_sha, analysis_version=run.analysis_version, started_at=run.started_at,
            error=run.error, publish_error=run.publish_error,
            repository_id=repo.id, repository=repo.full_name, private=repo.private,
            pull_request_id=pr.id, pull_request_number=pr.number, pull_request_title=pr.title,
            pull_request_state=pr.state, pull_request_url=f"{_repo_url(repo.full_name)}/pull/{pr.number}",
            scanners=[ScannerOut(scanner=s.scanner, status=s.status, finding_count=s.finding_count,
                                 error=s.error) for s in scanners],
            ai=summary.get("ai") or {"status": "disabled"},
            files_scanned=len(summary.get("files_scanned", [])),
            skipped_files=[SkippedFile(**s) for s in summary.get("skipped", [])],
            changed_symbols=summary.get("changed_symbols", {}),
            all_findings=[FindingOut(
                id=f.id, source=f.source, rule_id=f.rule_id, severity=f.severity, file_path=f.file_path,
                line=f.line, end_line=f.end_line, message=f.message, counted=f.in_diff is not False,
                confidence=f.confidence, evidence=f.evidence, impact=f.impact, suggestion=f.suggestion,
                github_url=_file_url(repo.full_name, run.head_sha, f.file_path, f.line))
                for f in findings])


@router.get("/settings", response_model=SettingsOut, summary="Configuration, never secrets")
def app_settings(user: CurrentUser = Depends(current_user)):
    s = get_settings()
    host = urlparse(s.llm_base_url).hostname if s.llm_base_url else None
    return SettingsOut(
        github_app_configured=bool(s.github_app_id),
        login_configured=bool(s.github_client_id and s.github_client_secret),
        public_url=s.public_url, accessible_repositories=len(user.repository_ids),
        ai_enabled=bool(s.llm_base_url and s.llm_model), ai_model=s.llm_model, ai_provider_host=host,
        scanners={name: shutil.which(name) is not None for name in ("semgrep", "gitleaks")},
        analysis_version=s.analysis_version, session_hours=s.session_hours,
        limits={"max_files": MAX_FILES, "max_file_bytes": MAX_FILE_BYTES,
                "max_total_bytes": MAX_TOTAL_BYTES, "max_ai_prompt_chars": MAX_PROMPT_CHARS})
