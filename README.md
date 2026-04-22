# YouTube Shorts Generator - MVP

AI-powered system for generating YouTube Shorts from niche + theme input.

## Architecture

- **API/Hub**: FastAPI serving Jinja2 + HTMX UI
- **Worker**: Dedicated pipeline executor
- **Database**: PostgreSQL 16 + pgvector
- **Storage**: Local filesystem (versioned)
- **Access**: Tailscale host-level (private only)

## Quick Start

```bash
# Copy and configure environment
cp .env.example .env
# Edit .env with your API keys

# Start services
docker-compose up -d

# Create initial database
docker-compose exec api python -m app.core.init_db
```

## Project Structure

```
app/
├── api/          # FastAPI routes
├── contracts/    # Pydantic models (data contracts)
├── core/         # Database, storage, config
├── models/       # SQLAlchemy ORM models
├── services/     # Business logic modules
└── worker/       # Pipeline executor
```

## Development

```bash
# Run tests
pytest

# Run with hot reload
uvicorn app.main:app --reload
```

## Configuration

See `.env.example` for all environment variables.