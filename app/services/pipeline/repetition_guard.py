"""Repetition Guard - prevents theme/hook repetition."""
from openai import OpenAI
from app.core.config import get_settings
from app.core.logging import get_logger
from typing import List
import hashlib

logger = get_logger(__name__)
settings = get_settings()
client = OpenAI(api_key=settings.openai_api_key)


class RepetitionGuard:
    def __init__(self):
        self.max_topic_similarity = 0.82
        self.max_hook_similarity = 0.88

    async def check(
        self,
        candidate_texts: List[str],
        historical_topics: List[dict],
        historical_hooks: List[str],
    ) -> dict:
        """Check for repetition against historical content."""
        results = {
            "pass": True,
            "topic_similarity_max": 0.0,
            "hook_similarity_max": 0.0,
            "repeated_ngrams": [],
            "rewrite_hints": [],
        }

        for candidate in candidate_texts:
            # Check topic similarity via embeddings
            topic_sim = await self._check_embedding_similarity(candidate, historical_topics)
            results["topic_similarity_max"] = max(results["topic_similarity_max"], topic_sim)

            # Check hook similarity
            hook_sim = await self._check_hook_similarity(candidate, historical_hooks)
            results["hook_similarity_max"] = max(results["hook_similarity_max"], hook_sim)

            # Check lexical similarity (Jaccard on bigrams)
            jaccard = self._jaccard_bigrams(candidate, [h for h in historical_hooks[:10]])
            if jaccard > 0.7:
                results["repeated_ngrams"].append(candidate)

        # Determine pass/fail
        if results["topic_similarity_max"] >= self.max_topic_similarity:
            results["pass"] = False
            results["rewrite_hints"].append("Topic too similar to recent content. Try a different angle.")

        if results["hook_similarity_max"] >= self.max_hook_similarity:
            results["pass"] = False
            results["rewrite_hints"].append("Hook too similar to recent content. Try a different approach.")

        return results

    async def _check_embedding_similarity(self, text: str, historical: List[dict]) -> float:
        """Check embedding similarity against historical topics."""
        if not historical:
            return 0.0

        try:
            # Get embedding for candidate
            response = client.embeddings.create(
                model="text-embedding-3-small",
                input=text,
            )
            candidate_embedding = response.data[0].embedding

            # Compare with historical embeddings
            max_similarity = 0.0
            for topic in historical:
                if topic.get("embedding"):
                    sim = self._cosine_similarity(candidate_embedding, topic["embedding"])
                    max_similarity = max(max_similarity, sim)

            return max_similarity
        except Exception as e:
            logger.warning("embedding_check_failed", error=str(e))
            return 0.0

    async def _check_hook_similarity(self, hook: str, historical_hooks: List[str]) -> float:
        """Check hook similarity against historical hooks."""
        if not historical_hooks:
            return 0.0

        try:
            response = client.embeddings.create(
                model="text-embedding-3-small",
                input=hook,
            )
            hook_embedding = response.data[0].embedding

            max_similarity = 0.0
            for historical_hook in historical_hooks[:10]:
                response = client.embeddings.create(
                    model="text-embedding-3-small",
                    input=historical_hook,
                )
                historical_embedding = response.data[0].embedding
                sim = self._cosine_similarity(hook_embedding, historical_embedding)
                max_similarity = max(max_similarity, sim)

            return max_similarity
        except Exception as e:
            logger.warning("hook_check_failed", error=str(e))
            return 0.0

    def _jaccard_bigrams(self, text: str, historical: List[str]) -> float:
        """Calculate Jaccard similarity on bigrams."""
        text_bigrams = set(self._get_bigrams(text))

        if not text_bigrams or not historical:
            return 0.0

        max_jaccard = 0.0
        for h in historical:
            h_bigrams = set(self._get_bigrams(h))
            intersection = len(text_bigrams & h_bigrams)
            union = len(text_bigrams | h_bigrams)
            jaccard = intersection / union if union > 0 else 0.0
            max_jaccard = max(max_jaccard, jaccard)

        return max_jaccard

    def _get_bigrams(self, text: str) -> List[str]:
        """Extract word bigrams from text."""
        words = text.lower().split()
        return [f"{words[i]}_{words[i+1]}" for i in range(len(words) - 1)]

    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        magnitude1 = sum(a * a for a in vec1) ** 0.5
        magnitude2 = sum(b * b for b in vec2) ** 0.5

        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0

        return dot_product / (magnitude1 * magnitude2)