"""API routes for job management."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime, timedelta

from app.core import get_db
from app.core.database import get_db_session
from app.contracts import Job, TopicRequest, JobStatus
from app.contracts.models import PromptProfile
from app.models.orm import JobModel, TopicRequestModel
from app.services.job_service import JobService

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("", response_model=dict)
async def create_job(
    topic_request: TopicRequest,
    db: Session = Depends(get_db),
):
    """Create a new job from topic request."""
    job_service = JobService(db)
    job = job_service.create_job(topic_request)
    return {"job_id": str(job.job_id), "status": job.status.value}


@router.get("")
async def list_jobs(
    status: Optional[JobStatus] = None,
    niche_id: Optional[str] = None,
    has_fallback: Optional[bool] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    search: Optional[str] = None,
    limit: int = Query(default=50, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    """List jobs with optional filters."""
    job_service = JobService(db)
    jobs = job_service.list_jobs(
        status=status,
        niche_id=niche_id,
        has_fallback=has_fallback,
        date_from=date_from,
        date_to=date_to,
        search=search,
        limit=limit,
        offset=offset,
    )
    return {"jobs": [job.dict() for job in jobs], "total": len(jobs)}


@router.get("/{job_id}")
async def get_job(
    job_id: str,
    db: Session = Depends(get_db),
):
    """Get job details."""
    job_service = JobService(db)
    job = job_service.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/{job_id}/approve")
async def approve_job(
    job_id: str,
    reviewer_identity: str = "operator",
    notes: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Approve a job for publication."""
    job_service = JobService(db)
    result = job_service.approve_job(job_id, reviewer_identity, notes)
    if not result:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"status": "approved"}


@router.post("/{job_id}/reject")
async def reject_job(
    job_id: str,
    reviewer_identity: str = "operator",
    reason_codes: list[str] = [],
    notes: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Reject a job."""
    job_service = JobService(db)
    result = job_service.reject_job(job_id, reviewer_identity, reason_codes, notes)
    if not result:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"status": "rejected"}


@router.post("/{job_id}/retry")
async def retry_job(
    job_id: str,
    step: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Retry a job from a specific step."""
    job_service = JobService(db)
    result = job_service.retry_job(job_id, step)
    if not result:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"job_id": str(result.job_id), "status": result.status.value}


@router.get("/{job_id}/artifacts")
async def get_job_artifacts(
    job_id: str,
    db: Session = Depends(get_db),
):
    """Get all artifacts for a job."""
    job_service = JobService(db)
    artifacts = job_service.get_job_artifacts(job_id)
    if artifacts is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return artifacts