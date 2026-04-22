"""Stock Image Resolver - fallback to Pexels when AI fails."""
import httpx
import uuid
from app.core.config import get_settings
from app.core.storage import get_storage
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()
storage = get_storage()


class StockImageResolver:
    def __init__(self):
        self.api_key = settings.pexels_api_key
        self.base_url = "https://api.pexels.com/v1"
        self.timeout = 15
        self.max_retries = 2

    async def resolve(self, scene: dict, job_id: str) -> list[dict]:
        """Search Pexels for fallback images."""
        candidates = []
        queries = scene.get("fallback_queries", [])

        if not queries:
            # Generate search query from scene
            queries = [scene.get("primary_subject", "")]

        for query in queries[:3]:
            for attempt in range(self.max_retries):
                try:
                    result = await self._search_pexels(query, orientation="portrait", locale="pt-BR")

                    for photo in result.get("photos", [])[:2]:
                        asset_id = str(uuid.uuid4())
                        filename = f"{asset_id}.jpg"

                        # Download photo
                        photo_data = await self._download_photo(photo["src"]["original"])

                        # Save to storage
                        uri = storage.write(job_id, "assets", filename, photo_data)

                        candidates.append({
                            "asset_id": asset_id,
                            "provider": "pexels",
                            "uri": uri,
                            "width": photo["width"],
                            "height": photo["height"],
                            "source_url": photo["url"],
                            "attribution": f"Photo by {photo['photographer']} on Pexels",
                            "license_note": "Pexels License",
                            "selected": len(candidates) == 0,
                            "scores": {"source": "pexels"},
                        })

                        break  # Use first matching query

                except Exception as e:
                    logger.warning("pexels_search_failed", job_id=job_id, query=query, error=str(e))

        return candidates

    async def _search_pexels(self, query: str, orientation: str = "portrait", locale: str = "pt-BR") -> dict:
        """Search Pexels API."""
        headers = {"Authorization": self.api_key}
        params = {
            "query": query,
            "orientation": orientation,
            "locale": locale,
            "per_page": 5,
        }

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/search",
                headers=headers,
                params=params,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()

    async def _download_photo(self, url: str) -> bytes:
        """Download photo from Pexels."""
        async with httpx.AsyncClient() as client:
            response = await client.get(url, timeout=self.timeout)
            response.raise_for_status()
            return response.content