"""Only the webhook fields we use. Everything else in the payload is ignored."""
from pydantic import BaseModel, Field, field_validator

SHA = Field(pattern=r"^[0-9a-f]{40}$")
HANDLED_ACTIONS = {"opened", "synchronize", "reopened"}


class Ref(BaseModel):
    sha: str = SHA


class PullRequestData(BaseModel):
    number: int = Field(gt=0)
    title: str
    state: str = Field(max_length=20)
    base: Ref
    head: Ref


class RepositoryData(BaseModel):
    id: int
    # Used in API paths, so only GitHub's own characters are allowed.
    full_name: str = Field(max_length=255, pattern=r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")

    @field_validator("full_name")
    @classmethod
    def no_dot_segments(cls, value: str) -> str:
        if value.split("/")[1] in (".", ".."):
            raise ValueError("invalid repository name")
        return value

    private: bool


class InstallationData(BaseModel):
    id: int


class PullRequestEvent(BaseModel):
    action: str
    pull_request: PullRequestData
    repository: RepositoryData
    installation: InstallationData
