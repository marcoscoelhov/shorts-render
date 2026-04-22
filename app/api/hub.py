"""Review Hub frontend rendering."""
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape
from app.core.config import get_settings

settings = get_settings()

templates_dir = Path(__file__).parent.parent / "templates"
templates_dir.mkdir(exist_ok=True)

env = Environment(
    loader=FileSystemLoader(str(templates_dir)),
    autoescape=select_autoescape(["html", "xml"]),
)


def render_hub_template():
    """Render the main hub HTML."""
    template = env.get_template("hub.html")
    return template.render()


def render_job_detail_page(job_id: str, artifacts: dict) -> str:
    """Render a detailed page for a single job."""
    template = env.get_template("job_detail.html")
    return template.render(job_id=job_id, artifacts=artifacts)