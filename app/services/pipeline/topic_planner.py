"""Topic Planner module - generates topic/angle from request."""
from openai import OpenAI
from app.core.config import get_settings
from app.contracts.models import TopicPlan, NichePack
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()
client = OpenAI(api_key=settings.openai_api_key)


class TopicPlanner:
    def __init__(self):
        self.max_retries = 3

    async def generate(
        self,
        job_id: str,
        topic_request: str,
        niche_pack: NichePack,
        recent_topics: list,
    ) -> TopicPlan:
        """Generate a topic plan from the request."""
        recent_summaries = [f"{t.canonical_topic} - {t.title}" for t in recent_topics[-10:]]

        system_prompt = f"""You are a topic planner for a YouTube Shorts generator specialized in {niche_pack.description}.

Your task is to propose a specific angle on the given theme that creates curiosity and surprise.

Follow the niche pack guidelines:
- Allowed patterns: {', '.join(niche_pack.allowed_narrative_patterns)}
- Forbidden patterns: {', '.join(niche_pack.forbidden_patterns)}
- Reading level: {niche_pack.reading_level}

Generate a topic plan with:
1. canonical_topic: The main subject
2. angle: A specific, surprising perspective
3. hook_promise: What the viewer will learn/discover
4. title_candidates: 3-5 engaging titles
5. entities: Key subjects involved
6. search_terms: Terms for image search

Avoid similar topics from recent history: {recent_summaries}

Return JSON only."""

        for attempt in range(self.max_retries):
            try:
                response = client.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": f"Generate a topic plan for: {topic_request}"},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.9,
                )

                result = response.choices[0].message.content
                import json
                data = json.loads(result)

                return TopicPlan(
                    canonical_topic=data["canonical_topic"],
                    angle=data["angle"],
                    hook_promise=data["hook_promise"],
                    title_candidates=data["title_candidates"],
                    entities=data.get("entities", []),
                    search_terms=data.get("search_terms", []),
                )

            except Exception as e:
                logger.warning("topic_planner_retry", job_id=job_id, attempt=attempt+1, error=str(e))
                if attempt == self.max_retries - 1:
                    raise

        raise ValueError("Topic planner failed after max retries")