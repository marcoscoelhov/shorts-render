---
name: project_overview
description: AI-powered YouTube Shorts generation system for curiosity niche
type: project
---

## Product Intent

App de geração de YouTube Shorts por IA (MVP) que converte niche + theme em video curto final com roteiro, cenas, imagens, narração, legendas e renderização. Operador único ou pequeno time editorial.

## Architecture

Single-host modular monolith with dedicated worker:
- API/Hub: receives jobs, serves UI and artifacts
- Worker: executes pipeline
- PostgreSQL + pgvector: metadata, job state, events, history, vectors
- Local filesystem: images, audio, videos, raw logs
- Tailscale host-level: exposes hub privately via tailnet

## Tech Stack

- Python 3.12 + FastAPI + Pydantic 2 + SQLAlchemy 2
- Frontend: Jinja2 + HTMX + CSS (no SPA)
- Orchestration: dedicated worker + state machine in Postgres (not Celery/Redis)
- Database: PostgreSQL 16 + pgvector
- Storage: local filesystem (bind-mounted)
- Rendering: FFmpeg CLI
- AI: OpenAI Responses API + Image API + text-embedding-3-small
- TTS: Edge TTS (pt-BR-FranciscaNeural)
- Stock fallback: Pexels API
- Deploy: Ubuntu LTS single host + Docker Compose
- Remote access: Tailscale host-level + Serve

## Phases

1. Foundation: domain, schemas, storage, job state
2. Basic Pipeline: topic → script → scene_plan
3. Asset Validation: image generation, stock fallback, asset selection
4. Rendering: TTS, subtitles, video composition
5. Review Hub: human validation UI
6. Tailscale Access: private remote access
7. Hardening: metrics, recovery, backup, quotas

## Quality Gates

- >= 80% jobs reach waiting_review without intervention
- >= 70% jobs approved on first review
- >= 90% videos 25-45s
- 100% videos 1080x1920
- >= 90% scenes with asset_semantic_score >= 0.80