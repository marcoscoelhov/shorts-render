"""Scene Planner - maps script into renderable scenes."""
from openai import OpenAI
from app.core.config import get_settings
from app.contracts.models import ScenePlan, Scene, VisualIntent, Script as ScriptContract
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()
client = OpenAI(api_key=settings.openai_api_key)


class ScenePlanner:
    def __init__(self):
        self.target_scene_count = 6

    async def generate(
        self,
        job_id: str,
        script: ScriptContract,
    ) -> ScenePlan:
        """Generate scene plan from script."""
        system_prompt = """You are a scene planner for YouTube Shorts. Given a script, divide it into 5-8 visually distinct scenes.

For each scene provide:
- scene_id: unique identifier
- order: scene number (0-indexed)
- narration_text: script text for this scene
- token_start: start token index in full narration
- token_end: end token index in full narration
- estimated_duration_sec: expected duration
- visual_intent: one of (subject_closeup, subject_in_context, process_or_mechanism, comparison, scale_reference, historical_evocation, symbolic_fallback)
- primary_subject: main visual subject
- image_prompt: detailed prompt for AI image generation (include subject, action, context, style, negative constraints)
- fallback_queries: 2-3 Pexels search queries if AI fails

Return JSON with scene_plan_id and scenes array.
Total tokens across all scenes must cover 100% of the script tokens.
Each scene must have a clear visual intent."""

        for attempt in range(3):
            try:
                response = client.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": f"""Create scene plan for script:
Title: {script.title}
Hook: {script.hook}
Body: {' '.join(script.body_beats)}
Ending: {script.ending}

Full narration: {script.full_narration}
Estimated duration: {script.estimated_duration_sec}s
Target scenes: {self.target_scene_count}"""},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.7,
                )

                import json
                data = json.loads(response.choices[0].message.content)

                # Validate coverage
                scenes = []
                total_tokens = script.token_count

                for i, scene_data in enumerate(data.get("scenes", [])):
                    scene = Scene(
                        scene_id=scene_data.get("scene_id", f"scene-{i}"),
                        order=i,
                        narration_text=scene_data["narration_text"],
                        token_start=scene_data.get("token_start", 0),
                        token_end=scene_data.get("token_end", total_tokens),
                        estimated_duration_sec=scene_data.get("estimated_duration_sec", 4),
                        visual_intent=VisualIntent(scene_data.get("visual_intent", "symbolic_fallback")),
                        primary_subject=scene_data["primary_subject"],
                        image_prompt=scene_data["image_prompt"],
                        fallback_queries=scene_data.get("fallback_queries", []),
                    )
                    scenes.append(scene)

                # Validate
                if len(scenes) < 5 or len(scenes) > 8:
                    logger.warning("scene_count_invalid", count=len(scenes))
                    continue

                # Check token coverage
                first_token = scenes[0].token_start if scenes else 0
                last_token = scenes[-1].token_end if scenes else total_tokens
                coverage = (last_token - first_token) / total_tokens if total_tokens > 0 else 0

                if coverage < 1.0:
                    logger.warning("token_coverage_incomplete", coverage=coverage)
                    continue

                return ScenePlan(
                    scene_plan_id=data.get("scene_plan_id", f"sp-{job_id}"),
                    scene_count=len(scenes),
                    scenes=scenes,
                )

            except Exception as e:
                logger.warning("scene_planner_retry", job_id=job_id, attempt=attempt+1, error=str(e))

        raise ValueError("Scene planner failed after max retries")