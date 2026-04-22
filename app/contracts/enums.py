"""Job status enum."""
from enum import Enum


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    WAITING_REVIEW = "waiting_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepName(str, Enum):
    TOPIC_PLAN = "topic_plan"
    SCRIPT = "script"
    SCENE_PLAN = "scene_plan"
    ASSET_GENERATION = "asset_generation"
    TTS = "tts"
    SUBTITLE_ALIGNMENT = "subtitle_alignment"
    RENDER = "render"
    PUBLISH_TO_REVIEW_HUB = "publish_to_review_hub"


class VisualIntent(str, Enum):
    SUBJECT_CLOSEUP = "subject_closeup"
    SUBJECT_IN_CONTEXT = "subject_in_context"
    PROCESS_OR_MECHANISM = "process_or_mechanism"
    COMPARISON = "comparison"
    SCALE_REFERENCE = "scale_reference"
    HISTORICAL_EVOCATION = "historical_evocation"
    SYMBOLIC_FALLBACK = "symbolic_fallback"


class AssetProvider(str, Enum):
    AI = "ai"
    PEXELS = "pexels"


class AssetKind(str, Enum):
    IMAGE = "image"


class ReviewAction(str, Enum):
    APPROVE = "approve"
    REJECT = "reject"
    RETRY_FROM_STEP = "retry_from_step"


class SubtitleFormat(str, Enum):
    INTERNAL = "internal"
    SRT = "srt"
    ASS = "ass"


class ErrorSeverity(str, Enum):
    WARN = "warn"
    ERROR = "error"
    FATAL = "fatal"