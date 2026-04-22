"""Pipeline coordinator - orchestrates job execution."""
from app.core import get_db_session, get_logger, get_storage
from app.core.database import engine
from app.models.orm import (
    JobModel, TopicRequestModel, ScriptModel, ScenePlanModel,
    SceneAssetModel, NarrationAssetModel, SubtitleTrackModel,
    RenderOutputModel, FallbackEventModel, ErrorLogModel,
    StepExecutionModel, TopicRegistryModel
)
from app.contracts import JobStatus, ErrorSeverity
from app.contracts.models import TopicPlan, Script as ScriptContract, ScenePlan as ScenePlanContract, NichePack
from app.services.pipeline.topic_planner import TopicPlanner
from app.services.pipeline.script_generator import ScriptGenerator
from app.services.pipeline.repetition_guard import RepetitionGuard
from app.services.pipeline.scene_planner import ScenePlanner
from datetime import datetime
import json

logger = get_logger(__name__)


class PipelineCoordinator:
    def __init__(self, job_id: str):
        self.job_id = job_id
        self.storage = get_storage()

    async def run(self):
        """Run the full pipeline for this job."""
        logger.info("pipeline_started", job_id=self.job_id)

        try:
            # Step 1: Topic Planning
            await self._step_topic_plan()

            # Step 2: Script Generation
            await self._step_script()

            # Step 3: Scene Planning
            await self._step_scene_plan()

            # Step 4: Asset Generation (Phase 3)
            await self._step_asset_generation()

            # Step 5: TTS (Phase 4)
            await self._step_tts()

            # Step 6: Subtitle Alignment (Phase 4)
            await self._step_subtitle_alignment()

            # Step 7: Render (Phase 4)
            await self._step_render()

            # Step 8: Publish to review hub
            await self._publish_to_review_hub()

        except Exception as e:
            logger.error("pipeline_failed", job_id=self.job_id, error=str(e))
            await self._mark_failed(str(e))

    async def _step_topic_plan(self):
        """Execute topic planning step."""
        logger.info("step_started", job_id=self.job_id, step="topic_plan")
        self._update_job_step("topic_plan")

        with get_db_session() as db:
            job = db.query(JobModel).filter(JobModel.job_id == self.job_id).first()
            topic_request = db.query(TopicRequestModel).filter(TopicRequestModel.job_id == self.job_id).first()

            if not topic_request:
                raise ValueError("Topic request not found")

            # Get recent topics for repetition guard
            recent_topics = db.query(TopicRegistryModel).filter(
                TopicRegistryModel.created_at >= datetime.utcnow().replace(day=1)
            ).all()

            planner = TopicPlanner()
            niche_pack = self._get_niche_pack(job.niche_id)

            result = await planner.generate(
                job_id=self.job_id,
                topic_request=topic_request.seed_theme,
                niche_pack=niche_pack,
                recent_topics=recent_topics,
            )

            # Save topic plan
            self.storage.write_json(
                self.job_id, "topic_plan",
                "topic_plan.json",
                result.model_dump()
            )

            # Register in topic registry
            registry = TopicRegistryModel(
                job_id=self.job_id,
                canonical_topic=result.canonical_topic,
                title=result.title_candidates[0] if result.title_candidates else "",
                hook=result.hook_promise,
                entities=result.entities,
            )
            db.add(registry)
            db.commit()

            logger.info("step_completed", job_id=self.job_id, step="topic_plan")
            self._record_step_execution("topic_plan", "succeeded", result.model_dump())

    async def _step_script(self):
        """Execute script generation step."""
        logger.info("step_started", job_id=self.job_id, step="script")
        self._update_job_step("script")

        with get_db_session() as db:
            job = db.query(JobModel).filter(JobModel.job_id == self.job_id).first()
            topic_plan = self.storage.read_json(self.job_id, "topic_plan", "topic_plan.json")

            planner = ScriptGenerator()
            niche_pack = self._get_niche_pack(job.niche_id)

            result = await planner.generate(
                job_id=self.job_id,
                topic_plan=TopicPlan(**topic_plan),
                niche_pack=niche_pack,
            )

            # Save script
            script_model = ScriptModel(
                job_id=self.job_id,
                title=result.title,
                hook=result.hook,
                body_beats=result.body_beats,
                ending=result.ending,
                full_narration=result.full_narration,
                estimated_duration_sec=result.estimated_duration_sec,
                token_count=result.token_count,
                qa_metrics=result.qa_metrics,
            )
            db.add(script_model)
            db.commit()

            self.storage.write_json(self.job_id, "script", "script.json", result.model_dump())

            logger.info("step_completed", job_id=self.job_id, step="script", title=result.title)
            self._record_step_execution("script", "succeeded", result.model_dump())

    async def _step_scene_plan(self):
        """Execute scene planning step."""
        logger.info("step_started", job_id=self.job_id, step="scene_plan")
        self._update_job_step("scene_plan")

        with get_db_session() as db:
            job = db.query(JobModel).filter(JobModel.job_id == self.job_id).first()
            script_data = self.storage.read_json(self.job_id, "script", "script.json")

            from app.contracts.models import Script as ScriptClass
            script = ScriptClass(**script_data)

            planner = ScenePlanner()
            result = await planner.generate(
                job_id=self.job_id,
                script=script,
            )

            # Save scene plan
            scene_plan_model = ScenePlanModel(
                job_id=self.job_id,
                scene_count=result.scene_count,
                scenes=[s.model_dump() for s in result.scenes],
            )
            db.add(scene_plan_model)
            db.commit()

            self.storage.write_json(self.job_id, "scene_plan", "scene_plan.json",
                                    {"scene_plan_id": result.scene_plan_id, "scenes": [s.model_dump() for s in result.scenes], "scene_count": result.scene_count})

            logger.info("step_completed", job_id=self.job_id, step="scene_plan", scene_count=result.scene_count)
            self._record_step_execution("scene_plan", "succeeded", {"scene_count": result.scene_count})

    async def _step_asset_generation(self):
        """Execute asset generation step."""
        logger.info("step_started", job_id=self.job_id, step="asset_generation")
        self._update_job_step("asset_generation")

        from app.services.pipeline.image_generator import ImageGenerator
        from app.services.pipeline.stock_resolver import StockImageResolver
        from app.services.pipeline.asset_selector import AssetSelector

        scene_plan = self.storage.read_json(self.job_id, "scene_plan", "scene_plan.json")

        for scene in scene_plan["scenes"]:
            try:
                # Try AI image generation
                img_gen = ImageGenerator()
                candidates = await img_gen.generate(scene, self.job_id)

                if candidates:
                    # Select best asset
                    selector = AssetSelector()
                    selected = await selector.select(scene, candidates)

                    # Save asset
                    with get_db_session() as db:
                        for candidate in candidates:
                            asset_model = SceneAssetModel(
                                job_id=self.job_id,
                                scene_id=scene["scene_id"],
                                provider=candidate["provider"],
                                uri=candidate["uri"],
                                width=candidate.get("width", 1024),
                                height=candidate.get("height", 1536),
                                selected=(candidate["asset_id"] == selected["asset_id"]),
                                scores=candidate.get("scores", {}),
                                prompt_snapshot=candidate.get("prompt_snapshot"),
                            )
                            db.add(asset_model)
                        db.commit()
                else:
                    # Fallback to stock
                    stock = StockImageResolver()
                    stock_candidates = await stock.resolve(scene, self.job_id)

                    with get_db_session() as db:
                        for candidate in stock_candidates:
                            asset_model = SceneAssetModel(
                                job_id=self.job_id,
                                scene_id=scene["scene_id"],
                                provider="pexels",
                                uri=candidate["uri"],
                                width=candidate.get("width", 1024),
                                height=candidate.get("height", 1536),
                                selected=candidate.get("selected", False),
                                scores=candidate.get("scores", {}),
                                attribution=candidate.get("attribution"),
                                source_url=candidate.get("source_url"),
                            )
                            db.add(asset_model)

                        # Record fallback event
                        fallback = FallbackEventModel(
                            job_id=self.job_id,
                            step="asset_generation",
                            reason_code="ai_fallback",
                            attempt=1,
                            scene_id=scene["scene_id"],
                            from_provider="ai",
                            to_provider="pexels",
                        )
                        db.add(fallback)
                        db.commit()

            except Exception as e:
                logger.error("asset_generation_failed", job_id=self.job_id, scene_id=str(scene["scene_id"]), error=str(e))
                self._log_error("asset_generation", "error", "asset_generation_failed", str(e), True, scene["scene_id"])

        logger.info("step_completed", job_id=self.job_id, step="asset_generation")

    async def _step_tts(self):
        """Execute TTS generation step."""
        logger.info("step_started", job_id=self.job_id, step="tts")
        self._update_job_step("tts")

        from app.services.pipeline.tts_generator import TTSGenerator

        script_data = self.storage.read_json(self.job_id, "script", "script.json")

        generator = TTSGenerator()
        result = await generator.generate(
            job_id=self.job_id,
            text=script_data["full_narration"],
        )

        # Save narration asset
        with get_db_session() as db:
            narration = NarrationAssetModel(
                job_id=self.job_id,
                provider="edge_tts",
                voice="pt-BR-FranciscaNeural",
                audio_uri=result["audio_uri"],
                duration_ms=result["duration_ms"],
                raw_subtitles_uri=result.get("raw_subtitles_uri"),
            )
            db.add(narration)
            db.commit()

        logger.info("step_completed", job_id=self.job_id, step="tts", duration_ms=result["duration_ms"])

    async def _step_subtitle_alignment(self):
        """Execute subtitle alignment step."""
        logger.info("step_started", job_id=self.job_id, step="subtitle_alignment")
        self._update_job_step("subtitle_alignment")

        from app.services.pipeline.subtitle_aligner import SubtitleAligner

        script_data = self.storage.read_json(self.job_id, "script", "script.json")

        with get_db_session() as db:
            narration = db.query(NarrationAssetModel).filter(NarrationAssetModel.job_id == self.job_id).first()
            if not narration:
                raise ValueError("Narration asset not found")

        aligner = SubtitleAligner()
        result = await aligner.align(
            job_id=self.job_id,
            script_text=script_data["full_narration"],
            audio_uri=narration.audio_uri,
            raw_srt_uri=narration.raw_subtitles_uri,
        )

        # Save subtitle track
        with get_db_session() as db:
            subtitles = SubtitleTrackModel(
                job_id=self.job_id,
                format="ass",
                items=result["items"],
                coverage_ratio=result["coverage_ratio"],
                p95_drift_ms=result["p95_drift_ms"],
                max_drift_ms=result["max_drift_ms"],
            )
            db.add(subtitles)
            db.commit()

        # Save ASS file
        self.storage.write(self.job_id, "subtitles", "subtitles.ass", result["ass_content"])

        logger.info("step_completed", job_id=self.job_id, step="subtitle_alignment",
                    coverage=result["coverage_ratio"])

    async def _step_render(self):
        """Execute video rendering step."""
        logger.info("step_started", job_id=self.job_id, step="render")
        self._update_job_step("render")

        from app.services.pipeline.video_composer import VideoComposer

        scene_plan = self.storage.read_json(self.job_id, "scene_plan", "scene_plan.json")

        with get_db_session() as db:
            assets = db.query(SceneAssetModel).filter(
                SceneAssetModel.job_id == self.job_id,
                SceneAssetModel.selected == True
            ).all()
            narration = db.query(NarrationAssetModel).filter(NarrationAssetModel.job_id == self.job_id).first()
            subtitles_path = self.storage.read(self.job_id, "subtitles", "subtitles.ass").decode()

        composer = VideoComposer()
        result = await composer.compose(
            job_id=self.job_id,
            scene_plan=scene_plan,
            assets=[{"scene_id": str(a.scene_id), "uri": a.uri} for a in assets],
            narration_uri=narration.audio_uri,
            subtitle_ass=subtitles_path,
        )

        # Save render output
        with get_db_session() as db:
            render = RenderOutputModel(
                job_id=self.job_id,
                video_uri=result["video_uri"],
                duration_ms=result["duration_ms"],
                filesize_bytes=result["filesize_bytes"],
                ffmpeg_log_uri=result["ffmpeg_log_uri"],
            )
            db.add(render)
            db.commit()

        logger.info("step_completed", job_id=self.job_id, step="render", video_uri=result["video_uri"])

    async def _publish_to_review_hub(self):
        """Move job to waiting_review status."""
        logger.info("publishing_to_review_hub", job_id=self.job_id)

        with get_db_session() as db:
            job = db.query(JobModel).filter(JobModel.job_id == self.job_id).first()
            job.status = JobStatus.WAITING_REVIEW
            job.current_step = "publish_to_review_hub"
            job.updated_at = datetime.utcnow()
            db.commit()

        logger.info("job.waiting_review", job_id=self.job_id)

    async def _mark_failed(self, reason: str):
        with get_db_session() as db:
            job = db.query(JobModel).filter(JobModel.job_id == self.job_id).first()
            job.status = JobStatus.FAILED
            job.failure_reason = reason
            job.updated_at = datetime.utcnow()
            db.commit()

    def _update_job_step(self, step: str):
        with get_db_session() as db:
            job = db.query(JobModel).filter(JobModel.job_id == self.job_id).first()
            job.current_step = step
            job.updated_at = datetime.utcnow()
            db.commit()

    def _record_step_execution(self, step_name: str, status: str, output: dict):
        with get_db_session() as db:
            execution = StepExecutionModel(
                job_id=self.job_id,
                step_name=step_name,
                status=status,
                input_hash="",
                output_refs=[f"{step_name}/{step_name}.json"],
                finished_at=datetime.utcnow(),
            )
            db.add(execution)
            db.commit()

    def _log_error(self, step: str, severity: str, code: str, message: str, recoverable: bool, scene_id: str = None):
        with get_db_session() as db:
            error = ErrorLogModel(
                job_id=self.job_id,
                step=step,
                severity=ErrorSeverity[severity.upper()],
                error_code=code,
                message=message,
                recoverable=recoverable,
                scene_id=scene_id,
            )
            db.add(error)
            db.commit()

    def _get_niche_pack(self, niche_id: str) -> NichePack:
        """Get niche pack configuration."""
        niche_packs = {
            "curiosidades": NichePack(
                niche_id="curiosidades",
                description="Conteúdo de curiosidades gerais",
                allowed_narrative_patterns=["pergunta_inicial", "revelacao", "contexto", "fato_chave", "fechamento"],
                forbidden_patterns=["opiniao_pessoal", "conteudo_divisivo"],
                default_visual_style="clean",
                allowed_cta_styles=["none", "soft"],
                reading_level="accessible",
                safety_notes=["verificar fontes", "evitar informacoes sensiveis"],
            )
        }
        return niche_packs.get(niche_id, niche_packs["curiosidades"])