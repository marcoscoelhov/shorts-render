"""Backup and retention management."""
import shutil
import json
from pathlib import Path
from datetime import datetime, timedelta
from app.core.config import get_settings
from app.core.database import engine
from app.core.logging import get_logger
from app.models.orm import JobModel, TopicRegistryModel
from sqlalchemy import select

logger = get_logger(__name__)
settings = get_settings()


class BackupManager:
    """Handles database and artifact backups."""

    def __init__(self):
        self.backup_dir = Path(settings.artifacts_dir).parent / "backups"
        self.backup_dir.mkdir(exist_ok=True)

    async def create_backup(self):
        """Create a backup of the database and artifacts."""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        backup_path = self.backup_dir / f"backup_{timestamp}"
        backup_path.mkdir(exist_ok=True)

        try:
            # Backup database using pg_dump
            import subprocess
            db_url = settings.database_url
            db_name = db_url.split("/")[-1]

            dump_path = backup_path / "database.sql"
            with open(dump_path, "w") as f:
                subprocess.run(
                    ["pg_dump", "-h", "localhost", "-U", "shorts", "-d", db_name, "-f", str(dump_path)],
                    capture_output=True,
                    env={**__import__("os").environ, "PGPASSWORD": "shorts"},
                )

            logger.info("backup_created", path=str(backup_path))
            return str(backup_path)

        except Exception as e:
            logger.error("backup_failed", error=str(e))
            return None

    async def cleanup_old_backups(self, retention_days: int = 7):
        """Remove backups older than retention_days."""
        cutoff = datetime.utcnow() - timedelta(days=retention_days)

        for backup in self.backup_dir.glob("backup_*"):
            if backup.stat().st_mtime < cutoff.timestamp():
                shutil.rmtree(backup)
                logger.info("backup_removed", path=str(backup))


class RetentionManager:
    """Manages artifact and data retention policies."""

    def __init__(self):
        self.artifacts_dir = Path(settings.artifacts_dir)
        self.logs_dir = Path(settings.log_dir)

    async def enforce_retention(self, job_retention_days: int = 30):
        """Enforce retention policies on jobs and artifacts."""
        with get_db_session() as db:
            # Find old completed jobs
            cutoff = datetime.utcnow() - timedelta(days=job_retention_days)

            old_jobs = db.query(JobModel).filter(
                JobModel.created_at < cutoff,
                JobModel.status.in_(["approved", "rejected", "failed"]),
            ).all()

            cleaned_count = 0
            for job in old_jobs:
                # Clean up artifacts directory
                job_artifacts = self.artifacts_dir / job.job_id[:2] / str(job.job_id)
                if job_artifacts.exists():
                    shutil.rmtree(job_artifacts)

                db.delete(job)
                cleaned_count += 1

            db.commit()

            logger.info("retention_enforced", jobs_cleaned=cleaned_count)
            return cleaned_count

    def get_disk_usage(self) -> dict:
        """Calculate disk usage for artifacts and logs."""
        def get_dir_size(path: Path) -> int:
            if not path.exists():
                return 0
            return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())

        return {
            "artifacts_bytes": get_dir_size(self.artifacts_dir),
            "logs_bytes": get_dir_size(self.logs_dir),
            "artifacts_path": str(self.artifacts_dir),
            "logs_path": str(self.logs_dir),
        }


def get_backup_manager() -> BackupManager:
    return BackupManager()


def get_retention_manager() -> RetentionManager:
    return RetentionManager()