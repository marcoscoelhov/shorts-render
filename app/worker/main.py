"""Worker entry point - executes pipeline stages."""
import asyncio
import signal
import sys
from datetime import datetime, timedelta
from app.core import configure_logging, get_logger, get_settings, get_db_session
from app.models.orm import JobModel, WorkerLeaseModel, StepExecutionModel, JobStatus

configure_logging()
logger = get_logger(__name__)
settings = get_settings()


class Worker:
    def __init__(self):
        self.running = True
        self.worker_id = f"worker-{datetime.utcnow().timestamp()}"

    async def start(self):
        logger.info("worker_started", worker_id=self.worker_id)
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

        while self.running:
            try:
                await self.process_next_job()
            except Exception as e:
                logger.error("worker_error", error=str(e))
            await asyncio.sleep(5)

    def _signal_handler(self, signum, frame):
        logger.info("worker_shutdown_requested", worker_id=self.worker_id)
        self.running = False

    async def process_next_job(self):
        with get_db_session() as db:
            # Find an available job (queued or with expired lease)
            job = (
                db.query(JobModel)
                .filter(JobModel.status.in_([JobStatus.QUEUED]))
                .order_by(JobModel.created_at)
                .first()
            )

            if not job:
                return

            # Try to acquire lease
            existing_lease = (
                db.query(WorkerLeaseModel)
                .filter(WorkerLeaseModel.job_id == job.job_id)
                .first()
            )

            if existing_lease and existing_lease.expires_at > datetime.utcnow():
                logger.info("job_already_leased", job_id=str(job.job_id))
                return

            # Acquire new lease
            lease = WorkerLeaseModel(
                job_id=job.job_id,
                worker_id=self.worker_id,
                expires_at=datetime.utcnow() + timedelta(seconds=settings.job_lease_ttl_seconds),
            )
            db.add(lease)

            job.status = JobStatus.RUNNING
            job.current_step = "topic_plan"
            job.updated_at = datetime.utcnow()
            db.commit()

            logger.info("job_started", job_id=str(job.job_id), worker_id=self.worker_id)

        # Execute pipeline (outside transaction)
        try:
            await self.execute_job(str(job.job_id))
        except Exception as e:
            logger.error("job_execution_failed", job_id=str(job.job_id), error=str(e))
            with get_db_session() as db:
                job = db.query(JobModel).filter(JobModel.job_id == job.job_id).first()
                if job:
                    job.status = JobStatus.FAILED
                    job.failure_reason = str(e)
                    job.updated_at = datetime.utcnow()
                    db.commit()

    async def execute_job(self, job_id: str):
        """Execute the full pipeline for a job."""
        from app.services.pipeline.coordinator import PipelineCoordinator

        coordinator = PipelineCoordinator(job_id)
        await coordinator.run()


async def main():
    worker = Worker()
    await worker.start()


if __name__ == "__main__":
    asyncio.run(main())