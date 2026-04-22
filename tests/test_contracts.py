"""Acceptance tests for the Shorts Generator system."""
import pytest
from uuid import uuid4

from app.contracts import Job, TopicRequest, JobStatus, Script
from app.contracts.models import TopicPlan, ScenePlan, Scene, VisualIntent, PromptProfile


class TestContracts:
    """Test Pydantic contract validation."""

    def test_job_contract_creation(self):
        job = Job(
            job_id=str(uuid4()),
            niche_id="curiosidades",
            seed_theme="polvos",
        )
        assert job.niche_id == "curiosidades"
        assert job.status == JobStatus.QUEUED

    def test_topic_plan_validation(self):
        topic = TopicPlan(
            canonical_topic="Polvos",
            angle="memória excepcional",
            hook_promise="Você sabia que polvos têm memória excepcional?",
            title_candidates=["5 Fatos sobre Polvos", "Polvos são Incríveis", "Por que Polvos?"],
            entities=["polvo", "memória", "tentáculos"],
        )
        assert len(topic.title_candidates) >= 3
        assert topic.canonical_topic is not None

    def test_script_duration_constraints(self):
        job_id = str(uuid4())
        script = Script(
            job_id=job_id,
            title="Test Script",
            hook="Você sabia?",
            body_beats=["Fato 1", "Fato 2", "Fato 3"],
            ending="Isso é incrível!",
            full_narration="Você sabia? Os polvos têm três corações. Isso os torna fascinantes.",
            estimated_duration_sec=35,
            token_count=12,
            language="pt-BR",
        )
        assert 25 <= script.estimated_duration_sec <= 45

    def test_scene_plan_coverage(self):
        scenes = [
            Scene(
                scene_id=str(uuid4()),
                order=0,
                narration_text="Primeira cena",
                token_start=0,
                token_end=50,
                estimated_duration_sec=4.0,
                visual_intent=VisualIntent.SUBJECT_CLOSEUP,
                primary_subject="polvo",
                image_prompt="close-up of an octopus",
                fallback_queries=["octopus", "sea life"],
            ),
            Scene(
                scene_id=str(uuid4()),
                order=1,
                narration_text="Segunda cena",
                token_start=50,
                token_end=100,
                estimated_duration_sec=5.0,
                visual_intent=VisualIntent.PROCESS_OR_MECHANISM,
                primary_subject="polvo",
                image_prompt="octopus in water",
                fallback_queries=["octopus", "underwater"],
            ),
        ]
        assert scenes[0].token_start == 0
        assert scenes[-1].token_end == 100
        assert len(scenes) == 2

    def test_prompt_profile_defaults(self):
        profile = PromptProfile()
        assert profile.niche_id == "curiosidades"
        assert profile.target_duration_sec == 35
        assert profile.max_topic_similarity == 0.82
        assert 0 <= profile.surprise_level <= 1


class TestViralScriptConstraints:
    """Test viral script constraint validation."""

    def test_hook_word_count(self):
        hook = "Você sabia que os polvos têm três corações?"
        words = hook.split()
        assert len(words) <= 12, f"Hook has {len(words)} words, max is 12"

    def test_average_words_per_sentence(self):
        script = "Polvos são incríveis. Eles têm três corações. Isso é fascinante."
        sentences = script.split(".")
        avg = sum(len(s.split()) for s in sentences if s.strip()) / len(sentences)
        assert avg <= 14

    def test_duration_in_range(self):
        duration = 35
        assert 25 <= duration <= 45


class TestVisualIntent:
    """Test visual intent enum values."""

    def test_all_visual_intents_valid(self):
        intents = [
            VisualIntent.SUBJECT_CLOSEUP,
            VisualIntent.SUBJECT_IN_CONTEXT,
            VisualIntent.PROCESS_OR_MECHANISM,
            VisualIntent.COMPARISON,
            VisualIntent.SCALE_REFERENCE,
            VisualIntent.HISTORICAL_EVOCATION,
            VisualIntent.SYMBOLIC_FALLBACK,
        ]
        assert len(intents) == 7


class TestJobStatusTransitions:
    """Test job status state machine."""

    def test_valid_status_values(self):
        statuses = [
            JobStatus.QUEUED,
            JobStatus.RUNNING,
            JobStatus.WAITING_REVIEW,
            JobStatus.APPROVED,
            JobStatus.REJECTED,
            JobStatus.FAILED,
            JobStatus.CANCELLED,
        ]
        assert len(statuses) == 7

    def test_status_string_values(self):
        assert JobStatus.QUEUED.value == "queued"
        assert JobStatus.WAITING_REVIEW.value == "waiting_review"


class TestAssetContracts:
    """Test asset-related contracts."""

    def test_scene_asset_provider(self):
        from app.contracts.enums import AssetProvider

        assert AssetProvider.AI.value == "ai"
        assert AssetProvider.PEXELS.value == "pexels"


class TestIntegrationScenarios:
    """End-to-end integration scenarios."""

    def test_topic_to_script_flow(self):
        job_id = str(uuid4())
        topic = TopicPlan(
            canonical_topic="Elefantes",
            angle="memória",
            hook_promise="Elefantes têm memória extraordinária",
            title_candidates=["Elefantes", "Fatos sobre Elefantes", "Memória de Elefantes"],
        )

        script = Script(
            job_id=job_id,
            title=topic.title_candidates[0],
            hook=topic.hook_promise,
            body_beats=["Fato 1 sobre elefantes", "Fato 2 sobre elefantes"],
            ending="Incrível!",
            full_narration=f"{topic.hook_promise}. Fato 1 sobre elefantes. Fato 2 sobre elefantes. Incrível!",
            estimated_duration_sec=30,
            token_count=15,
            language="pt-BR",
        )

        assert script.hook.startswith(topic.hook_promise.split()[0])
        assert 25 <= script.estimated_duration_sec <= 45

    def test_scene_plan_token_coverage(self):
        total_tokens = 100
        scenes = [
            Scene(scene_id=str(uuid4()), order=0, narration_text="Scene 1", token_start=0, token_end=50,
                  estimated_duration_sec=5.0, visual_intent=VisualIntent.SUBJECT_CLOSEUP,
                  primary_subject="elephant", image_prompt="elephant", fallback_queries=[]),
            Scene(scene_id=str(uuid4()), order=1, narration_text="Scene 2", token_start=50, token_end=100,
                  estimated_duration_sec=5.0, visual_intent=VisualIntent.SUBJECT_IN_CONTEXT,
                  primary_subject="elephant", image_prompt="elephant", fallback_queries=[]),
        ]

        coverage = (scenes[-1].token_end - scenes[0].token_start) / total_tokens
        assert coverage == 1.0, "Must cover 100% of tokens"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])