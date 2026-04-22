"""Job service for business logic."""
from typing import Optional
from datetime import datetime

from sqlalchemy.orm import Session
from app.contracts import Job, TopicRequest, JobStatus, ReviewAction
from app.contracts.models import PromptProfile
from app.models.orm import (
    JobModel,
    TopicRequestModel,
    ScriptModel,
    ScenePlanModel,
    SceneAssetModel,
    NarrationAssetModel,
    SubtitleTrackModel,
    RenderOutputModel,
    ReviewRecordModel,
    FallbackEventModel,
)
from app.core.logging import get_logger

logger = get_logger(__name__)


class JobService:
    def __init__(self, db: Session):
        self.db = db

    def create_job(self, topic_request: TopicRequest) -> Job:
        """Create a new job from topic request."""
        job_id_val = str(topic_request.job_id) if topic_request.job_id else None

        job_model = JobModel(
            niche_id=topic_request.niche_id,
            language=topic_request.language,
            target_duration_sec=topic_request.target_duration_sec,
            status=JobStatus.QUEUED.value,
        )
        self.db.add(job_model)
        self.db.flush()

        topic_req_model = TopicRequestModel(
            job_id=job_model.job_id,
            niche_id=topic_request.niche_id,
            seed_theme=topic_request.seed_theme,
            language=topic_request.language,
            target_duration_sec=topic_request.target_duration_sec,
            tone=topic_request.tone,
            cta_style=topic_request.cta_style,
            notes=topic_request.notes,
            requested_angle=topic_request.requested_angle,
        )
        self.db.add(topic_req_model)
        self.db.commit()

        logger.info(
            "job.created",
            job_id=str(job_model.job_id),
            niche=topic_request.niche_id,
            theme=topic_request.seed_theme,
        )

        return Job(
            job_id=str(job_model.job_id),
            status=JobStatus(job_model.status),
            niche_id=job_model.niche_id,
            language=job_model.language,
            target_duration_sec=job_model.target_duration_sec,
            topic_request_id=str(job_model.topic_request_id),
            created_at=job_model.created_at,
            updated_at=job_model.updated_at,
        )

    def list_jobs(
        self,
        status: Optional[JobStatus] = None,
        niche_id: Optional[str] = None,
        has_fallback: Optional[bool] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Job]:
        """List jobs with filters."""
        query = self.db.query(JobModel)

        if status:
            query = query.filter(JobModel.status == status.value)
        if niche_id:
            query = query.filter(JobModel.niche_id == niche_id)
        if date_from:
            query = query.filter(JobModel.created_at >= date_from)
        if date_to:
            query = query.filter(JobModel.created_at <= date_to)

        query = query.order_by(JobModel.created_at.desc())
        query = query.offset(offset).limit(limit)

        jobs = query.all()
        return [self._model_to_job(j) for j in jobs]

    def get_job(self, job_id: str) -> Optional[Job]:
        """Get a job by ID."""
        job = self.db.query(JobModel).filter(JobModel.job_id == job_id).first()
        if not job:
            return None
        return self._model_to_job(job)

    def _model_to_job(self, model: JobModel) -> Job:
        """Convert ORM model to contract."""
        return Job(
            job_id=str(model.job_id),
            status=JobStatus(model.status),
            current_step=model.current_step,
            niche_id=model.niche_id,
            language=model.language,
            target_duration_sec=model.target_duration_sec,
            topic_request_id=str(model.topic_request_id),
            created_at=model.created_at,
            updated_at=model.updated_at,
            retry_of_job_id=str(model.retry_of_job_id) if model.retry_of_job_id else None,
            review_state=model.review_state,
            failure_reason=model.failure_reason,
            quality_summary=model.quality_summary,
            artifact_index=model.artifact_index,
        )

    def approve_job(self, job_id: str, reviewer_identity: str, notes: Optional[str] = None) -> bool:
        """Approve a job."""
        job = self.db.query(JobModel).filter(JobModel.job_id == job_id).first()
        if not job:
            return False

        job.status = JobStatus.APPROVED.value
        job.review_state = "approved"
        job.updated_at = datetime.utcnow()

        review = ReviewRecordModel(
            job_id=job.job_id,
            reviewer_identity=reviewer_identity,
            action=ReviewAction.APPROVE.value,
            reason_codes=[],
            notes=notes,
        )
        self.db.add(review)
        self.db.commit()

        logger.info("review.approved", job_id=str(job_id), reviewer=reviewer_identity)
        return True

    def reject_job(
        self,
        job_id: str,
        reviewer_identity: str,
        reason_codes: list[str],
        notes: Optional[str] = None,
    ) -> bool:
        """Reject a job."""
        job = self.db.query(JobModel).filter(JobModel.job_id == job_id).first()
        if not job:
            return False

        job.status = JobStatus.REJECTED.value
        job.review_state = "rejected"
        job.updated_at = datetime.utcnow()

        review = ReviewRecordModel(
            job_id=job.job_id,
            reviewer_identity=reviewer_identity,
            action=ReviewAction.REJECT.value,
            reason_codes=reason_codes,
            notes=notes,
        )
        self.db.add(review)
        self.db.commit()

        logger.info("review.rejected", job_id=str(job_id), reviewer=reviewer_identity, reasons=reason_codes)
        return True

    def retry_job(self, job_id: str, step: Optional[str] = None) -> Optional[JobModel]:
        """Retry a job from a specific step."""
        original_job = self.db.query(JobModel).filter(JobModel.job_id == job_id).first()
        if not original_job:
            return None

        new_job = JobModel(
            niche_id=original_job.niche_id,
            language=original_job.language,
            target_duration_sec=original_job.target_duration_sec,
            status=JobStatus.QUEUED.value,
            retry_of_job_id=original_job.job_id,
            current_step=step,
        )
        self.db.add(new_job)
        self.db.commit()

        logger.info("job.retry_created", original_job_id=str(job_id), new_job_id=str(new_job.job_id), from_step=step)
        return new_job

    def get_job_artifacts(self, job_id: str) -> Optional[dict]:
        """Get all artifacts for a job."""
        job = self.db.query(JobModel).filter(JobModel.job_id == job_id).first()
        if not job:
            return None

        artifacts = {"job_id": str(job_id), "status": job.status}

        # Topic request
        topic_req = self.db.query(TopicRequestModel).filter(TopicRequestModel.job_id == job_id).first()
        if topic_req:
            artifacts["topic_request"] = {
                "seed_theme": topic_req.seed_theme,
                "niche_id": topic_req.niche_id,
                "language": topic_req.language,
            }

        # Script
        script = self.db.query(ScriptModel).filter(ScriptModel.job_id == job_id).first()
        if script:
            artifacts["script"] = {
                "title": script.title,
                "hook": script.hook,
                "body_beats": script.body_beats or [],
                "ending": script.ending,
                "full_narration": script.full_narration,
                "estimated_duration_sec": script.estimated_duration_sec,
            }

        # Scene plan
        scene_plan = self.db.query(ScenePlanModel).filter(ScenePlanModel.job_id == job_id).first()
        if scene_plan:
            artifacts["scene_plan"] = scene_plan.scenes or []

        # Assets
        assets = self.db.query(SceneAssetModel).filter(SceneAssetModel.job_id == job_id).all()
        if assets:
            artifacts["assets"] = [
                {
                    "scene_id": str(a.scene_id),
                    "provider": a.provider,
                    "uri": a.uri,
                    "selected": a.selected,
                    "scores": a.scores or {},
                }
                for a in assets
            ]

        # Narration
        narration = self.db.query(NarrationAssetModel).filter(NarrationAssetModel.job_id == job_id).first()
        if narration:
            artifacts["narration"] = {
                "audio_uri": narration.audio_uri,
                "duration_ms": narration.duration_ms,
            }

        # Subtitles
        subtitles = self.db.query(SubtitleTrackModel).filter(SubtitleTrackModel.job_id == job_id).first()
        if subtitles:
            artifacts["subtitles"] = {
                "items": subtitles.items or [],
                "coverage_ratio": subtitles.coverage_ratio,
            }

        # Render
        render = self.db.query(RenderOutputModel).filter(RenderOutputModel.job_id == job_id).first()
        if render:
            artifacts["render"] = {
                "video_uri": render.video_uri,
                "duration_ms": render.duration_ms,
                "resolution": render.resolution,
            }

        # Fallbacks
        fallbacks = self.db.query(FallbackEventModel).filter(FallbackEventModel.job_id == job_id).all()
        if fallbacks:
            artifacts["fallback_count"] = len(fallbacks)

        return artifacts