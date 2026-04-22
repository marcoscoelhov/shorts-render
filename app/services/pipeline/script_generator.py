"""Script Generator - produces retention-oriented script."""
from openai import OpenAI
from app.core.config import get_settings
from app.contracts.models import Script, TopicPlan, NichePack
from app.core.logging import get_logger
import re

logger = get_logger(__name__)
settings = get_settings()
client = OpenAI(api_key=settings.openai_api_key)


class ScriptGenerator:
    def __init__(self):
        self.max_retries = 3

    async def generate(
        self,
        job_id: str,
        topic_plan: TopicPlan,
        niche_pack: NichePack,
    ) -> Script:
        """Generate a script from topic plan."""
        constraints = self._get_constraints()

        system_prompt = f"""You are a script writer for YouTube Shorts (25-45 seconds) specialized in {niche_pack.description}.

Generate a viral script following these STRICT constraints:
{constraints}

The script must:
1. Start with a strong HOOK in the first 3 seconds
2. First sentence: max 12 words
3. Average words per sentence: <= 14
4. Max words per sentence: 20
5. Maximum 8% filler words
6. Strong ending in last 3 seconds
7. CTA if present: max 8 words
8. Progress continuously - each beat adds new information

Forbidden: {', '.join(niche_pack.forbidden_patterns)}

Return JSON with:
- title: Engaging title
- hook: First sentence (max 12 words, surprising)
- body_beats: Array of 3-5 key points
- ending: Closing statement
- full_narration: Complete spoken script
- estimated_duration_sec: Estimated spoken duration
- key_facts: Array of 3-5 verifiable facts
- qa_metrics: Quality assessment scores (hook_score, clarity_score, information_density_score, repetition_score, ending_strength_score, avg_words_per_sentence)"""

        for attempt in range(self.max_retries):
            try:
                response = client.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": f"""Create script for:
Topic: {topic_plan.canonical_topic}
Angle: {topic_plan.angle}
Hook Promise: {topic_plan.hook_promise}
Entities: {', '.join(topic_plan.entities)}"""},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.8,
                )

                import json
                data = json.loads(response.choices[0].message.content)

                # Validate constraints
                script = Script(
                    title=data["title"],
                    hook=data["hook"],
                    body_beats=data["body_beats"],
                    ending=data["ending"],
                    full_narration=data["full_narration"],
                    estimated_duration_sec=data["estimated_duration_sec"],
                    token_count=len(data["full_narration"].split()),
                    key_facts=data.get("key_facts", []),
                    qa_metrics=data.get("qa_metrics", {}),
                )

                if self._validate_script(script):
                    return script

            except Exception as e:
                logger.warning("script_generator_retry", job_id=job_id, attempt=attempt+1, error=str(e))

            if attempt == self.max_retries - 1:
                raise ValueError("Script generator failed after max retries")

        raise ValueError("Script generator failed")

    def _get_constraints(self) -> str:
        return """
STRICT CONSTRAINTS (violate = reject):
- Hook first sentence: <= 12 words, must have surprise/question/contrast
- Avg words/sentence: <= 14
- Max words/sentence: 20
- Estimated duration: 28-42 seconds
- Ending strength score: >= 0.75
- Repetition score: < 0.88
- Information density score: >= 0.75
- hook_score: >= 0.80
"""

    def _validate_script(self, script: Script) -> bool:
        """Validate script against quality gates."""
        words = script.full_narration.split()
        sentences = re.split(r'[.!?]+', script.full_narration)
        sentences = [s.strip() for s in sentences if s.strip()]

        if not sentences:
            return False

        avg_words = sum(len(s.split()) for s in sentences) / len(sentences)
        max_words = max(len(s.split()) for s in sentences)

        hook_words = len(script.hook.split())

        # Check constraints
        if hook_words > 12:
            logger.warning("script_validation_failed", reason="hook_too_long", words=hook_words)
            return False

        if avg_words > 14:
            logger.warning("script_validation_failed", reason="avg_too_high", avg=avg_words)
            return False

        if max_words > 20:
            logger.warning("script_validation_failed", reason="max_sentence_too_long", max=max_words)
            return False

        if script.qa_metrics:
            if script.qa_metrics.get("hook_score", 0) < 0.80:
                logger.warning("script_validation_failed", reason="hook_score_low")
                return False
            if script.qa_metrics.get("repetition_score", 1) >= 0.88:
                logger.warning("script_validation_failed", reason="repetition_too_high")
                return False

        return True