"""Worker heartbeat and lease recovery."""
import asyncio
from datetime import datetime, timedelta
from app.core import get_db_session, get_logger, get_settings
from app.models.orm import WorkerLeaseModel, JobModel, JobStatus

logger = get_logger(__name__)
settings = get_settings()


class LeaseManager:
    """Manages worker leases for job recovery."""

    def __init__(self):
        self.heartbeat_interval = settings.heartbeat_interval_seconds

    async def start_heartbeat(self, job_id: str, worker_id: str):
        """Start sending heartbeats for a job lease."""
        while True:
            try:
                await self.send_heartbeat(job_id, worker_id)
                await asyncio.sleep(self.heartbeat_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("heartbeat_failed", job_id=job_id, error=str(e))

    async def send_heartbeat(self, job_id: str, worker_id: str):
        """Send a heartbeat to renew the lease."""
        with get_db_session() as db:
            lease = db.query(WorkerLeaseModel).filter(
                WorkerLeaseModel.job_id == job_id,
                WorkerLeaseModel.worker_id == worker_id,
            ).first()

            if lease:
                lease.heartbeat_at = datetime.utcnow()
                lease.expires_at = datetime.utcnow() + timedelta(seconds=settings.job_lease_ttl_seconds)
                db.commit()
                logger.debug("heartbeat_sent", job_id=str(job_id))

    async def recover_abandoned_jobs(self):
        """Find and reassign jobs with expired leases."""
        with get_db_session() as db:
            expired_leases = db.query(WorkerLeaseModel).filter(
                WorkerLeaseModel.expires_at < datetime.utcnow()
            ).all()

            for lease in expired_leases:
                logger.info("recovering_abandoned_job", job_id=str(lease.job_id))

                # Update job status
                job = db.query(JobModel).filter(JobModel.job_id == lease.job_id).first()
                if job and job.status == JobStatus.RUNNING:
                    job.status = JobStatus.QUEUED
                    job.current_step = None
                    job.updated_at = datetime.utcnow()

                # Remove expired lease
                db.delete(lease)

            db.commit()

        return len(expired_leases)


class HeartbeatMonitor:
    """Background task to monitor worker health."""

    def __init__(self):
        self.lease_manager = LeaseManager()
        self._running = False

    async def start(self):
        """Start the heartbeat monitor."""
        self._running = True
        logger.info("heartbeat_monitor_started")

        while self._running:
            try:
                recovered = await self.lease_manager.recover_abandoned_jobs()
                if recovered > 0:
                    logger.info("recovered_jobs", count=recovered)
            except Exception as e:
                logger.error("heartbeat_monitor_error", error=str(e))

            await asyncio.sleep(settings.heartbeat_interval_seconds * 2)

    def stop(self):
        """Stop the heartbeat monitor."""
        self._running = False
        logger.info("heartbeat_monitor_stopped")