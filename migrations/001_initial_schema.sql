-- Migration: Initial schema
-- Version: 1.0.0

-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Jobs table
CREATE TABLE jobs (
    schema_version VARCHAR(10) DEFAULT '1.0.0',
    job_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    status VARCHAR(20) DEFAULT 'queued',
    current_step VARCHAR(50),
    niche_id VARCHAR(50) DEFAULT 'curiosidades',
    language VARCHAR(10) DEFAULT 'pt-BR',
    target_duration_sec INTEGER DEFAULT 35,
    topic_request_id UUID DEFAULT gen_random_uuid(),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    retry_of_job_id UUID,
    review_state VARCHAR(20),
    failure_reason TEXT,
    quality_summary JSONB,
    artifact_index JSONB
);

-- Topic requests
CREATE TABLE topic_requests (
    schema_version VARCHAR(10) DEFAULT '1.0.0',
    topic_request_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES jobs(job_id),
    niche_id VARCHAR(50) DEFAULT 'curiosidades',
    seed_theme TEXT NOT NULL,
    language VARCHAR(10) DEFAULT 'pt-BR',
    target_duration_sec INTEGER DEFAULT 35,
    tone VARCHAR(50),
    cta_style VARCHAR(20),
    notes TEXT,
    requested_angle TEXT
);

-- Scripts
CREATE TABLE scripts (
    schema_version VARCHAR(10) DEFAULT '1.0.0',
    script_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES jobs(job_id),
    title TEXT NOT NULL,
    hook TEXT NOT NULL,
    body_beats TEXT[] DEFAULT '{}',
    ending TEXT NOT NULL,
    full_narration TEXT NOT NULL,
    estimated_duration_sec FLOAT NOT NULL,
    token_count INTEGER NOT NULL,
    language VARCHAR(10) DEFAULT 'pt-BR',
    cta TEXT,
    key_facts TEXT[] DEFAULT '{}',
    qa_metrics JSONB,
    prompt_version VARCHAR(20)
);

-- Scene plans
CREATE TABLE scene_plans (
    schema_version VARCHAR(10) DEFAULT '1.0.0',
    scene_plan_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES jobs(job_id),
    scene_count INTEGER NOT NULL,
    scenes JSONB NOT NULL
);

-- Scene assets
CREATE TABLE scene_assets (
    schema_version VARCHAR(10) DEFAULT '1.0.0',
    asset_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES jobs(job_id),
    scene_id UUID NOT NULL,
    provider VARCHAR(20) NOT NULL,
    kind VARCHAR(20) DEFAULT 'image',
    uri TEXT NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    selected BOOLEAN DEFAULT FALSE,
    scores JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    source_url TEXT,
    attribution TEXT,
    license_note TEXT,
    prompt_snapshot TEXT,
    rejection_reason TEXT
);

-- Narration assets
CREATE TABLE narration_assets (
    schema_version VARCHAR(10) DEFAULT '1.0.0',
    narration_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES jobs(job_id),
    provider VARCHAR(20) DEFAULT 'edge_tts',
    voice VARCHAR(50) DEFAULT 'pt-BR-FranciscaNeural',
    audio_uri TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    sample_rate_hz INTEGER DEFAULT 24000,
    channels INTEGER DEFAULT 1,
    normalized_audio_uri TEXT,
    raw_subtitles_uri TEXT,
    loudness_lufs FLOAT,
    provider_metadata JSONB
);

-- Subtitle tracks
CREATE TABLE subtitle_tracks (
    schema_version VARCHAR(10) DEFAULT '1.0.0',
    subtitle_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES jobs(job_id),
    format VARCHAR(20) DEFAULT 'internal',
    items JSONB NOT NULL,
    coverage_ratio FLOAT NOT NULL,
    p95_drift_ms INTEGER NOT NULL,
    max_drift_ms INTEGER NOT NULL
);

-- Render outputs
CREATE TABLE render_outputs (
    schema_version VARCHAR(10) DEFAULT '1.0.0',
    render_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES jobs(job_id),
    video_uri TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    resolution VARCHAR(20) DEFAULT '1080x1920',
    video_codec VARCHAR(20) DEFAULT 'h264',
    audio_codec VARCHAR(20) DEFAULT 'aac',
    filesize_bytes INTEGER NOT NULL,
    ffmpeg_log_uri TEXT NOT NULL,
    poster_uri TEXT,
    waveform_uri TEXT
);

-- Review records
CREATE TABLE review_records (
    schema_version VARCHAR(10) DEFAULT '1.0.0',
    review_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES jobs(job_id),
    reviewer_identity VARCHAR(100) NOT NULL,
    action VARCHAR(20) NOT NULL,
    reason_codes TEXT[] DEFAULT '{}',
    notes TEXT,
    retry_step VARCHAR(50)
);

-- Fallback events
CREATE TABLE fallback_events (
    schema_version VARCHAR(10) DEFAULT '1.0.0',
    event_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES jobs(job_id),
    step VARCHAR(50) NOT NULL,
    reason_code VARCHAR(50) NOT NULL,
    attempt INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    scene_id UUID,
    from_provider VARCHAR(50),
    to_provider VARCHAR(50),
    reason_detail TEXT
);

-- Error logs
CREATE TABLE error_logs (
    schema_version VARCHAR(10) DEFAULT '1.0.0',
    error_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES jobs(job_id),
    step VARCHAR(50) NOT NULL,
    severity VARCHAR(10) NOT NULL,
    error_code VARCHAR(50) NOT NULL,
    message TEXT NOT NULL,
    recoverable BOOLEAN NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    scene_id UUID,
    attempt INTEGER,
    stacktrace_uri TEXT,
    payload_snapshot_uri TEXT
);

-- Topic registry for repetition guard
CREATE TABLE topic_registry (
    topic_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES jobs(job_id),
    canonical_topic TEXT NOT NULL,
    title TEXT NOT NULL,
    hook TEXT NOT NULL,
    entities TEXT[] DEFAULT '{}',
    embedding VECTOR(1536),
    hook_embedding VECTOR(1536),
    approved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Step executions
CREATE TABLE step_executions (
    execution_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES jobs(job_id),
    step_name VARCHAR(50) NOT NULL,
    attempt INTEGER DEFAULT 1,
    status VARCHAR(20) DEFAULT 'running',
    input_hash VARCHAR(50) NOT NULL,
    output_refs TEXT[] DEFAULT '{}',
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMP
);

-- Worker leases
CREATE TABLE worker_leases (
    lease_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID UNIQUE REFERENCES jobs(job_id),
    worker_id VARCHAR(100) NOT NULL,
    acquired_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    heartbeat_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP NOT NULL
);

-- Indexes
CREATE INDEX idx_jobs_status ON jobs(status);
CREATE INDEX idx_jobs_created_at ON jobs(created_at);
CREATE INDEX idx_jobs_niche_id ON jobs(niche_id);
CREATE INDEX idx_topic_registry_approved ON topic_registry(approved);
CREATE INDEX idx_topic_registry_created_at ON topic_registry(created_at);
CREATE INDEX idx_step_executions_job_id ON step_executions(job_id);
CREATE INDEX idx_scene_assets_job_id ON scene_assets(job_id);
CREATE INDEX idx_error_logs_job_id ON error_logs(job_id);