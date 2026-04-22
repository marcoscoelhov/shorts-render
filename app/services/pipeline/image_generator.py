"""Image Generator - creates AI images per scene using OpenAI Image API."""
from openai import OpenAI
from app.core.config import get_settings
from app.core.storage import get_storage
from app.core.logging import get_logger
from app.contracts.models import Scene
import httpx
import uuid

logger = get_logger(__name__)
settings = get_settings()
client = OpenAI(api_key=settings.openai_api_key)
storage = get_storage()


class ImageGenerator:
    def __init__(self):
        self.timeout = 45
        self.max_retries = 1

    async def generate(self, scene: dict, job_id: str) -> list[dict]:
        """Generate 1-3 image candidates for a scene."""
        candidates = []

        image_prompt = scene.get("image_prompt", "")
        style_additions = "portrait orientation, vertical 9:16, no text, no watermark, no collage, high quality, detailed"

        for attempt in range(self.max_retries + 1):
            try:
                response = client.images.generate(
                    model="gpt-image-1",
                    input=f"{image_prompt}, {style_additions}",
                    size="1024x1536",
                    quality="medium",
                    n=2,
                )

                for img in response.data:
                    # Download and save image
                    image_data = await self._download_image(img.url)

                    # Save to storage
                    asset_id = str(uuid.uuid4())
                    filename = f"{asset_id}.png"
                    uri = storage.write(job_id, "assets", filename, image_data)

                    candidates.append({
                        "asset_id": asset_id,
                        "provider": "ai",
                        "uri": uri,
                        "width": 1024,
                        "height": 1536,
                        "prompt_snapshot": image_prompt,
                        "scores": {},
                    })

                return candidates

            except Exception as e:
                logger.warning("image_generation_failed", job_id=job_id, scene_id=scene.get("scene_id"),
                              attempt=attempt+1, error=str(e))

        return candidates

    async def _download_image(self, url: str) -> bytes:
        """Download image from URL."""
        async with httpx.AsyncClient() as client:
            response = await client.get(url, timeout=self.timeout)
            response.raise_for_status()
            return response.content