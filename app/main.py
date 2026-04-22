"""Main FastAPI application entry point."""
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.core import configure_logging, get_logger, get_settings
from app.api.routes import router as api_router
from app.api.health import router as health_router

configure_logging()
logger = get_logger(__name__)
settings = get_settings()

app = FastAPI(
    title="Shorts Generator API",
    description="AI-powered YouTube Shorts generation system",
    version="0.1.0",
)

# Mount static files
artifacts_path = Path(settings.artifacts_dir)
artifacts_path.mkdir(parents=True, exist_ok=True)
app.mount("/artifacts", StaticFiles(directory=str(artifacts_path)), name="artifacts")

# Include API routes
app.include_router(api_router, prefix="/api")
app.include_router(health_router)


@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": "0.1.0"}


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the review hub frontend."""
    from app.api.hub import render_hub_template
    return render_hub_template()