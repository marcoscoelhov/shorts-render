"""Versioned artifact storage layer."""
import hashlib
import json
from pathlib import Path
from typing import Any
from datetime import datetime

from app.core.config import get_settings


class Storage:
    def __init__(self, base_dir: str | None = None):
        settings = get_settings()
        self.base_dir = Path(base_dir or settings.artifacts_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _job_dir(self, job_id: str) -> Path:
        return self.base_dir / job_id[:2] / job_id

    def _step_dir(self, job_id: str, step: str) -> Path:
        return self._job_dir(job_id) / step

    def write(self, job_id: str, step: str, filename: str, data: bytes | str) -> str:
        step_dir = self._step_dir(job_id, step)
        step_dir.mkdir(parents=True, exist_ok=True)
        path = step_dir / filename

        if isinstance(data, str):
            data = data.encode("utf-8")
        path.write_bytes(data)

        return f"file://{path}"

    def write_json(self, job_id: str, step: str, filename: str, data: dict) -> str:
        content = json.dumps(data, ensure_ascii=False, indent=2)
        return self.write(job_id, step, filename, content)

    def read(self, job_id: str, step: str, filename: str) -> bytes:
        path = self._step_dir(job_id, step) / filename
        return path.read_bytes()

    def read_json(self, job_id: str, step: str, filename: str) -> dict:
        content = self.read(job_id, step, filename)
        return json.loads(content.decode("utf-8"))

    def exists(self, job_id: str, step: str, filename: str) -> bool:
        path = self._step_dir(job_id, step) / filename
        return path.exists()

    def compute_hash(self, data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()[:16]

    def artifact_path(self, job_id: str, step: str, filename: str) -> str:
        return f"{job_id[:2]}/{job_id}/{step}/{filename}"


def get_storage() -> Storage:
    return Storage()