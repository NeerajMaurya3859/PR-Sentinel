from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Category = Literal["logic", "security", "input-validation", "auth", "error-handling",
                   "breaking-change", "side-effect"]
Level = Literal["low", "medium", "high"]


class AIFinding(BaseModel):
    """One suspicion. There is no "critical": a model alone cannot claim that."""
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=120)
    category: Category
    severity: Level
    confidence: Level
    file_path: str = Field(max_length=300)
    line: int = Field(gt=0)
    evidence: str = Field(min_length=1, max_length=300)  # code copied from that line
    impact: str = Field(min_length=1, max_length=500)
    suggestion: str = Field(min_length=1, max_length=500)


class ReviewOutput(BaseModel):
    findings: list[AIFinding]


@dataclass(frozen=True)
class ReviewFile:
    path: str
    content: str
    changed_lines: frozenset[int]
    redacted_lines: frozenset[int] = frozenset()


@dataclass(frozen=True)
class ScannerNote:
    file_path: str
    line: int
    rule_id: str


@dataclass(frozen=True)
class ReviewRequest:
    title: str
    files: list[ReviewFile]
    scanner_notes: list[ScannerNote] = field(default_factory=list)


@dataclass
class ReviewResult:
    findings: list[AIFinding]
    tokens_in: int
    tokens_out: int
    latency_ms: int
    rejected: int  # suggestions that failed the evidence checks
    omitted_files: list[str]
