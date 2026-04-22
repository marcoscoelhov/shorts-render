"""Health check endpoints."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime, timedelta

from app.core import get_db
from app.models.orm import JobModel, JobStatus
from app.services.metrics import get_metrics_collector

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def health_check():
    """Basic health check."""
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}


@router.get("/ready")
async def readiness_check(db: Session = Depends(get_db)):
    """Readiness check including database."""
    try:
        # Check database connectivity
        db.execute("SELECT 1")
        return {"status": "ready", "database": "connected"}
    except Exception as e:
        return {"status": "not_ready", "database": "disconnected", "error": str(e)}


@router.get("/metrics")
async def get_metrics():
    """Get system metrics."""
    collector = get_metrics_collector()
    return collector.get_metrics()


@router.get("/stats")
async def get_stats(db: Session = Depends(get_db)):
    """Get job statistics."""
    now = datetime.utcnow()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)

    total_jobs = db.query(JobModel).count()
    queued = db.query(JobModel).filter(JobModel.status == JobStatus.QUEUED).count()
    running = db.query(JobModel).filter(JobModel.status == JobStatus.RUNNING).count()
    waiting_review = db.query(JobModel).filter(JobModel.status == JobStatus.WAITING_REVIEW).count()
    approved = db.query(JobModel).filter(JobModel.status == JobStatus.APPROVED).count()
    rejected = db.query(JobModel).filter(JobModel.status == JobStatus.REJECTED).count()
    failed = db.query(JobModel).filter(JobModel.status == JobStatus.FAILED).count()

    jobs_today = db.query(JobModel).filter(JobModel.created_at >= today).count()
    approved_today = db.query(JobModel).filter(
        JobModel.status == JobStatus.APPROVED,
        JobModel.updated_at >= today,
    ).count()

    return {
        "total_jobs": total_jobs,
        "by_status": {
            "queued": queued,
            "running": running,
            "waiting_review": waiting_review,
            "approved": approved,
            "rejected": rejected,
            "failed": failed,
        },
        "today": {
            "created": jobs_today,
            "approved": approved_today,
        },
        "approval_rate_today": approved_today / jobs_today if jobs_today > 0 else 0,
    }