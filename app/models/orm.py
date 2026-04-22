"""SQLAlchemy ORM models for database tables - SQLite compatible."""
from datetime import datetime
from typing import Optional
import uuid

from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    DateTime,
    Text,
    ForeignKey,
    JSON,
)
from sqlalchemy.orm import declarative_base, relationship

from app.contracts.enums import (
    JobStatus,
    VisualIntent,
    AssetProvider,
    AssetKind,
    ReviewAction,
    SubtitleFormat,
    ErrorSeverity,
)

Base = declarative_base()


def generate_uuid():
    return str(uuid.uuid4())


class JobModel(Base):
    __tablename__ = "jobs"

    schema_version = Column(String, default="1.0.0")
    job_id = Column(String, primary_key=True, default=generate_uuid)
    status = Column(String, default=JobStatus.QUEUED.value)
    current_step = Column(String, nullable=True)
    niche_id = Column(String, default="curiosidades")
    language = Column(String, default="pt-BR")
    target_duration_sec = Column(Integer, default=35)
    topic_request_id = Column(String, default=generate_uuid)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)
    retry_of_job_id = Column(String, nullable=True)
    review_state = Column(String, nullable=True)
    failure_reason = Column(Text, nullable=True)
    quality_summary = Column(JSON, nullable=True)
    artifact_index = Column(JSON, nullable=True)

    topic_request = relationship("TopicRequestModel", back_populates="job", uselist=False)
    script = relationship("ScriptModel", back_populates="job", uselist=False)
    scene_plan = relationship("ScenePlanModel", back_populates="job", uselist=False)
    narration = relationship("NarrationAssetModel", back_populates="job", uselist=False)
    subtitles = relationship("SubtitleTrackModel", back_populates="job", uselist=False)
    render = relationship("RenderOutputModel", back_populates="job", uselist=False)
    reviews = relationship("ReviewRecordModel", back_populates="job")
    fallbacks = relationship("FallbackEventModel", back_populates="job")
    errors = relationship("ErrorLogModel", back_populates="job")


class TopicRequestModel(Base):
    __tablename__ = "topic_requests"

    schema_version = Column(String, default="1.0.0")
    topic_request_id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, ForeignKey("jobs.job_id"))
    niche_id = Column(String, default="curiosidades")
    seed_theme = Column(Text)
    language = Column(String, default="pt-BR")
    target_duration_sec = Column(Integer, default=35)
    tone = Column(String, nullable=True)
    cta_style = Column(String, nullable=True)
    notes = Column(Text, nullable=True)
    requested_angle = Column(Text, nullable=True)

    job = relationship("JobModel", back_populates="topic_request")


class ScriptModel(Base):
    __tablename__ = "scripts"

    schema_version = Column(String, default="1.0.0")
    script_id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, ForeignKey("jobs.job_id"))
    title = Column(Text)
    hook = Column(Text)
    body_beats = Column(JSON, default=list)
    ending = Column(Text)
    full_narration = Column(Text)
    estimated_duration_sec = Column(Float)
    token_count = Column(Integer)
    language = Column(String, default="pt-BR")
    cta = Column(Text, nullable=True)
    key_facts = Column(JSON, default=list)
    qa_metrics = Column(JSON, nullable=True)
    prompt_version = Column(String, nullable=True)

    job = relationship("JobModel", back_populates="script")


class ScenePlanModel(Base):
    __tablename__ = "scene_plans"

    schema_version = Column(String, default="1.0.0")
    scene_plan_id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, ForeignKey("jobs.job_id"))
    scene_count = Column(Integer)
    scenes = Column(JSON)

    job = relationship("JobModel", back_populates="scene_plan")


class SceneAssetModel(Base):
    __tablename__ = "scene_assets"

    schema_version = Column(String, default="1.0.0")
    asset_id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, ForeignKey("jobs.job_id"))
    scene_id = Column(String)
    provider = Column(String)
    kind = Column(String, default=AssetKind.IMAGE.value)
    uri = Column(String)
    width = Column(Integer)
    height = Column(Integer)
    selected = Column(Boolean, default=False)
    scores = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    source_url = Column(String, nullable=True)
    attribution = Column(String, nullable=True)
    license_note = Column(String, nullable=True)
    prompt_snapshot = Column(Text, nullable=True)
    rejection_reason = Column(Text, nullable=True)


class NarrationAssetModel(Base):
    __tablename__ = "narration_assets"

    schema_version = Column(String, default="1.0.0")
    narration_id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, ForeignKey("jobs.job_id"))
    provider = Column(String, default="edge_tts")
    voice = Column(String, default="pt-BR-FranciscaNeural")
    audio_uri = Column(String)
    duration_ms = Column(Integer)
    sample_rate_hz = Column(Integer, default=24000)
    channels = Column(Integer, default=1)
    normalized_audio_uri = Column(String, nullable=True)
    raw_subtitles_uri = Column(String, nullable=True)
    loudness_lufs = Column(Float, nullable=True)
    provider_metadata = Column(JSON, nullable=True)

    job = relationship("JobModel", back_populates="narration")


class SubtitleTrackModel(Base):
    __tablename__ = "subtitle_tracks"

    schema_version = Column(String, default="1.0.0")
    subtitle_id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, ForeignKey("jobs.job_id"))
    format = Column(String, default=SubtitleFormat.INTERNAL.value)
    items = Column(JSON)
    coverage_ratio = Column(Float)
    p95_drift_ms = Column(Integer)
    max_drift_ms = Column(Integer)

    job = relationship("JobModel", back_populates="subtitles")


class RenderOutputModel(Base):
    __tablename__ = "render_outputs"

    schema_version = Column(String, default="1.0.0")
    render_id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, ForeignKey("jobs.job_id"))
    video_uri = Column(String)
    duration_ms = Column(Integer)
    resolution = Column(String, default="1080x1920")
    video_codec = Column(String, default="h264")
    audio_codec = Column(String, default="aac")
    filesize_bytes = Column(Integer)
    ffmpeg_log_uri = Column(String)
    poster_uri = Column(String, nullable=True)
    waveform_uri = Column(String, nullable=True)

    job = relationship("JobModel", back_populates="render")


class ReviewRecordModel(Base):
    __tablename__ = "review_records"

    schema_version = Column(String, default="1.0.0")
    review_id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, ForeignKey("jobs.job_id"))
    reviewer_identity = Column(String)
    action = Column(String)
    reason_codes = Column(JSON, default=list)
    notes = Column(Text, nullable=True)
    retry_step = Column(String, nullable=True)

    job = relationship("JobModel", back_populates="reviews")


class FallbackEventModel(Base):
    __tablename__ = "fallback_events"

    schema_version = Column(String, default="1.0.0")
    event_id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, ForeignKey("jobs.job_id"))
    step = Column(String)
    reason_code = Column(String)
    attempt = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)
    scene_id = Column(String, nullable=True)
    from_provider = Column(String, nullable=True)
    to_provider = Column(String, nullable=True)
    reason_detail = Column(Text, nullable=True)

    job = relationship("JobModel", back_populates="fallbacks")


class ErrorLogModel(Base):
    __tablename__ = "error_logs"

    schema_version = Column(String, default="1.0.0")
    error_id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, ForeignKey("jobs.job_id"))
    step = Column(String)
    severity = Column(String)
    error_code = Column(String)
    message = Column(Text)
    recoverable = Column(Boolean)
    created_at = Column(DateTime, default=datetime.utcnow)
    scene_id = Column(String, nullable=True)
    attempt = Column(Integer, nullable=True)
    stacktrace_uri = Column(String, nullable=True)
    payload_snapshot_uri = Column(String, nullable=True)

    job = relationship("JobModel", back_populates="errors")


class TopicRegistryModel(Base):
    """Stores topic history for repetition guard."""
    __tablename__ = "topic_registry"

    topic_id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, ForeignKey("jobs.job_id"))
    canonical_topic = Column(Text)
    title = Column(Text)
    hook = Column(Text)
    entities = Column(JSON, default=list)
    embedding = Column(JSON, nullable=True)
    hook_embedding = Column(JSON, nullable=True)
    approved = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class StepExecutionModel(Base):
    """Tracks step execution for job orchestration."""
    __tablename__ = "step_executions"

    execution_id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, ForeignKey("jobs.job_id"))
    step_name = Column(String)
    attempt = Column(Integer, default=1)
    status = Column(String, default="running")
    input_hash = Column(String)
    output_refs = Column(JSON, default=list)
    started_at = Column(DateTime, default=datetime.utcnow)
    finished_at = Column(DateTime, nullable=True)


class WorkerLeaseModel(Base):
    """Worker lease for job recovery."""
    __tablename__ = "worker_leases"

    lease_id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, ForeignKey("jobs.job_id"), unique=True)
    worker_id = Column(String)
    acquired_at = Column(DateTime, default=datetime.utcnow)
    heartbeat_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime)