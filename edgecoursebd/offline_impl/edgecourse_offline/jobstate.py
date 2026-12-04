"""Serializable job state with secret-safe fields."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from .security import redact_text


@dataclass
class JobState:
    job_id: str
    public_course_id: int
    tutorial_id: int
    status: str
    error: str | None = None

    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "public_course_id": self.public_course_id,
            "tutorial_id": self.tutorial_id,
            "status": self.status,
            "error": redact_text(self.error) if self.error else None,
            "temp_name": safe_temp_name(self.job_id, self.tutorial_id),
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True)


def safe_temp_name(job_id: str, tutorial_id: int) -> str:
    digest = hashlib.sha256(f"{job_id}:{tutorial_id}".encode("utf-8")).hexdigest()[:16]
    return f"edgecourse-{digest}.part"


class JobCancelled(RuntimeError):
    pass


class RetryableJobError(RuntimeError):
    pass


def cancellation_error() -> JobCancelled:
    return JobCancelled("job cancelled")


def retry_error(detail: str) -> RetryableJobError:
    return RetryableJobError(redact_text(detail))
