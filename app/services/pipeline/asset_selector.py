"""Asset Selector - chooses best asset per scene using multimodal scoring."""
from openai import OpenAI
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()
client = OpenAI(api_key=settings.openai_api_key)


class AssetSelector:
    def __init__(self):
        self.min_semantic_score = 0.80
        self.min_total_score = 0.75

    async def select(self, scene: dict, candidates: list[dict]) -> dict:
        """Select the best asset from candidates using multimodal scoring."""
        if not candidates:
            raise ValueError("No candidates to select from")

        scored_candidates = []

        for candidate in candidates:
            scores = await self._score_asset(scene, candidate)
            candidate["scores"] = scores

            total_score = self._calculate_total_score(scores)
            candidate["total_score"] = total_score

            # Check minimum thresholds
            if scores.get("semantic_match", 0) >= self.min_semantic_score and \
               total_score >= self.min_total_score:
                scored_candidates.append(candidate)

        if not scored_candidates:
            logger.warning("no_assets_meet_threshold", scene_id=scene.get("scene_id"))
            # Return best effort
            for c in candidates:
                if "total_score" not in c:
                    c["total_score"] = self._calculate_total_score(c.get("scores", {}))
            return max(candidates, key=lambda x: x.get("total_score", 0))

        # Return highest scoring candidate
        return max(scored_candidates, key=lambda x: x["total_score"])

    async def _score_asset(self, scene: dict, candidate: dict) -> dict:
        """Score an asset across multiple dimensions."""
        # Semantic match: does the image match the scene's visual intent?
        semantic_score = await self._score_semantic_match(scene, candidate)

        # Subject salience: is the primary subject prominent?
        salience_score = self._score_subject_salience(scene, candidate)

        # Style match: does the style match the niche?
        style_score = self._score_style_match(scene, candidate)

        # Crop fit: can it be cropped to 9:16 without losing subject?
        crop_score = self._score_crop_fit(candidate)

        # Safety: no inappropriate content
        safety_score = 1.0  # Assume safe unless flagged

        # Artifact penalty: watermark, text, etc.
        artifact_penalty = 0.0
        if self._has_watermark(candidate):
            artifact_penalty = 0.15

        # Text penalty
        text_penalty = 0.0
        if self._has_text(candidate):
            text_penalty = 0.20

        return {
            "semantic_match": semantic_score,
            "subject_salience": salience_score,
            "style_match": style_score,
            "crop_fit": crop_score,
            "safety": safety_score,
            "artifact_penalty": artifact_penalty,
            "text_or_watermark_penalty": text_penalty,
        }

    async def _score_semantic_match(self, scene: dict, candidate: dict) -> float:
        """Score how well the image matches the scene's visual intent."""
        try:
            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are an image similarity scorer. Rate how well an image matches a scene description on a scale of 0 to 1."},
                    {"role": "user", "content": f"""Scene: {scene.get('narration_text', '')[:200]}
Primary subject: {scene.get('primary_subject', '')}
Visual intent: {scene.get('visual_intent', '')}

Image prompt: {candidate.get('prompt_snapshot', candidate.get('uri', ''))}

Rate semantic match (0-1):"""},
                ],
                max_tokens=10,
                temperature=0.0,
            )

            score_text = response.choices[0].message.content.strip()
            score = float(score_text) if score_text.replace(".", "").isdigit() else 0.5
            return min(1.0, max(0.0, score))

        except Exception as e:
            logger.warning("semantic_scoring_failed", error=str(e))
            return 0.7  # Default middle score

    def _score_subject_salience(self, scene: dict, candidate: dict) -> float:
        """Score subject prominence (0-1)."""
        primary_subject = scene.get("primary_subject", "").lower()
        prompt = candidate.get("prompt_snapshot", "").lower()

        if primary_subject in prompt:
            return 0.9
        elif any(word in prompt for word in primary_subject.split()[:2]):
            return 0.7
        return 0.5

    def _score_style_match(self, scene: dict, candidate: dict) -> float:
        """Score style consistency with niche."""
        # Default to clean style for curiosidades niche
        return 0.8

    def _score_crop_fit(self, candidate: dict) -> float:
        """Score how well the image fits vertical 9:16 crop."""
        width = candidate.get("width", 1024)
        height = candidate.get("height", 1536)

        aspect_ratio = width / height

        # 9:16 = 0.5625
        target_ratio = 9 / 16

        if abs(aspect_ratio - target_ratio) < 0.1:
            return 1.0
        elif abs(aspect_ratio - target_ratio) < 0.3:
            return 0.8
        elif width >= 1024 and height >= 1536:
            return 0.7
        return 0.5

    def _has_watermark(self, candidate: dict) -> bool:
        """Check if image has watermark indicator."""
        # In production, this would use actual image analysis
        uri = candidate.get("uri", "").lower()
        return "pexels" in uri or "watermark" in uri

    def _has_text(self, candidate: dict) -> bool:
        """Check if image likely has text overlay."""
        # In production, use OCR or vision model
        prompt = candidate.get("prompt_snapshot", "")
        forbidden = ["text", "caption", "watermark", "logo", "brand"]
        return any(word in prompt.lower() for word in forbidden)

    def _calculate_total_score(self, scores: dict) -> float:
        """Calculate weighted total score."""
        weights = {
            "semantic_match": 0.45,
            "subject_salience": 0.20,
            "style_match": 0.10,
            "crop_fit": 0.10,
            "safety": 0.10,
        }

        penalties = {
            "artifact_penalty": -0.15,
            "text_or_watermark_penalty": -0.20,
        }

        total = sum(scores.get(k, 0) * w for k, w in weights.items())
        total += sum(scores.get(k, 0) for k in penalties)

        return min(1.0, max(0.0, total))