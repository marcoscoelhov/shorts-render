"""Data contracts following section 5 of the spec."""
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field
from app.contracts.enums import (
    JobStatus,
    VisualIntent,
    AssetProvider,
    AssetKind,
    ReviewAction,
    SubtitleFormat,
    ErrorSeverity,
)


def _utcnow():
    return datetime.now(timezone.utc)


# Base contract with common fields
class ArtifactBase(BaseModel):
    schema_version: str = "1.0.0"
    job_id: Optional[str] = None


# 5.1 Job
class Job(BaseModel):
    job_id: str = Field(default_factory=lambda: str(uuid4()))
    status: JobStatus = JobStatus.QUEUED
    current_step: Optional[str] = None
    niche_id: str = "curiosidades"
    language: str = "pt-BR"
    target_duration_sec: int = 35
    topic_request_id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)
    retry_of_job_id: Optional[str] = None
    review_state: Optional[str] = None
    failure_reason: Optional[str] = None
    quality_summary: Optional[dict] = None
    artifact_index: Optional[dict] = None


# 5.2 TopicRequest
class TopicRequest(BaseModel):
    topic_request_id: str = Field(default_factory=lambda: str(uuid4()))
    job_id: Optional[str] = None
    niche_id: str = "curiosidades"
    seed_theme: str
    language: str = "pt-BR"
    target_duration_sec: int = 35
    tone: Optional[str] = None
    cta_style: Optional[str] = None
    notes: Optional[str] = None
    requested_angle: Optional[str] = None


# 5.3 Script
class Script(BaseModel):
    script_id: str = Field(default_factory=lambda: str(uuid4()))
    job_id: Optional[str] = None
    title: str
    hook: str
    body_beats: list[str]
    ending: str
    full_narration: str
    estimated_duration_sec: float
    token_count: int
    language: str = "pt-BR"
    cta: Optional[str] = None
    key_facts: list[str] = []
    qa_metrics: Optional[dict] = None
    prompt_version: Optional[str] = None


# Scene in scene plan
class Scene(BaseModel):
    scene_id: str = Field(default_factory=lambda: str(uuid4()))
    order: int
    narration_text: str
    token_start: int
    token_end: int
    estimated_duration_sec: float
    visual_intent: VisualIntent
    primary_subject: str
    image_prompt: str
    fallback_queries: list[str]
    actual_start_ms: Optional[int] = None
    actual_end_ms: Optional[int] = None


# 5.4 ScenePlan
class ScenePlan(BaseModel):
    scene_plan_id: str = Field(default_factory=lambda: str(uuid4()))
    scene_count: int
    scenes: list[Scene]


# 5.5 SceneAsset
class SceneAsset(BaseModel):
    asset_id: str = Field(default_factory=lambda: str(uuid4()))
    scene_id: str
    provider: AssetProvider
    kind: AssetKind = AssetKind.IMAGE
    uri: str
    width: int
    height: int
    selected: bool = False
    scores: dict
    created_at: datetime = Field(default_factory=_utcnow)
    source_url: Optional[str] = None
    attribution: Optional[str] = None
    license_note: Optional[str] = None
    prompt_snapshot: Optional[str] = None
    rejection_reason: Optional[str] = None


# 5.6 NarrationAsset
class NarrationAsset(BaseModel):
    narration_id: str = Field(default_factory=lambda: str(uuid4()))
    provider: str = "edge_tts"
    voice: str = "pt-BR-FranciscaNeural"
    audio_uri: str
    duration_ms: int
    sample_rate_hz: int = 24000
    channels: int = 1
    normalized_audio_uri: Optional[str] = None
    raw_subtitles_uri: Optional[str] = None
    loudness_lufs: Optional[float] = None
    provider_metadata: Optional[dict] = None


# Subtitle item
class SubtitleItem(BaseModel):
    idx: int
    start_ms: int
    end_ms: int
    text: str
    token_start: int
    token_end: int


# 5.7 SubtitleTrack
class SubtitleTrack(BaseModel):
    subtitle_id: str = Field(default_factory=lambda: str(uuid4()))
    format: SubtitleFormat = SubtitleFormat.INTERNAL
    items: list[SubtitleItem]
    coverage_ratio: float
    p95_drift_ms: int
    max_drift_ms: int


# 5.8 RenderOutput
class RenderOutput(BaseModel):
    render_id: str = Field(default_factory=lambda: str(uuid4()))
    video_uri: str
    duration_ms: int
    resolution: str = "1080x1920"
    video_codec: str = "h264"
    audio_codec: str = "aac"
    filesize_bytes: int
    ffmpeg_log_uri: str
    poster_uri: Optional[str] = None
    waveform_uri: Optional[str] = None


# 5.9 ReviewRecord
class ReviewRecord(BaseModel):
    review_id: str = Field(default_factory=lambda: str(uuid4()))
    reviewer_identity: str
    action: ReviewAction
    reason_codes: list[str]
    notes: Optional[str] = None
    retry_step: Optional[str] = None


# 5.10 FallbackEvent
class FallbackEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    step: str
    reason_code: str
    attempt: int
    scene_id: Optional[str] = None
    from_provider: Optional[str] = None
    to_provider: Optional[str] = None
    reason_detail: Optional[str] = None


# 5.11 ErrorLog
class ErrorLog(BaseModel):
    error_id: str = Field(default_factory=lambda: str(uuid4()))
    step: str
    severity: ErrorSeverity
    error_code: str
    message: str
    recoverable: bool
    scene_id: Optional[str] = None
    attempt: Optional[int] = None
    stacktrace_uri: Optional[str] = None
    payload_snapshot_uri: Optional[str] = None


# Topic plan output from Topic Planner
class TopicPlan(BaseModel):
    topic_id: str = Field(default_factory=lambda: str(uuid4()))
    canonical_topic: str
    angle: str
    title_candidates: list[str] = Field(min_length=3, max_length=5)
    hook_promise: str
    entities: list[str] = []
    search_terms: list[str] = []


# Step execution record for job orchestration
class StepExecution(BaseModel):
    step_name: str
    attempt: int = 1
    status: str = "running"
    input_hash: str
    output_refs: list[str] = []
    started_at: datetime = Field(default_factory=_utcnow)
    finished_at: Optional[datetime] = None


# Prompt profiles
class PromptProfile(BaseModel):
    niche_id: str = "curiosidades"
    tone: str = "intrigante_direto"
    target_duration_sec: int = 35
    language: str = "pt-BR"
    narrative_pattern: str = "auto"
    surprise_level: float = 0.85
    curiosity_density: float = 0.85
    hook_intensity: float = 0.90
    cta_style: str = "none"
    max_sentence_words: int = 14
    scene_target_count: int = 6
    history_window_days: int = 90
    max_topic_similarity: float = 0.82
    max_hook_similarity: float = 0.88


class NichePack(BaseModel):
    niche_id: str
    description: str
    allowed_narrative_patterns: list[str] = []
    forbidden_patterns: list[str] = []
    default_visual_style: str = "clean"
    allowed_cta_styles: list[str] = ["none", "soft"]
    lexicon_preference: list[str] = []
    reading_level: str = "accessible"
    safety_notes: list[str] = []