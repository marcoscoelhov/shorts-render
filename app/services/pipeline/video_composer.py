"""Video Composer - composes final MP4 from scenes, audio, and subtitles."""
import subprocess
import uuid
from pathlib import Path
from app.core.config import get_settings
from app.core.storage import get_storage
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()
storage = get_storage()


class VideoComposer:
    def __init__(self):
        self.resolution = "1080x1920"
        self.fps = 30
        self.timeout = 120

    async def compose(
        self,
        job_id: str,
        scene_plan: dict,
        assets: list[dict],
        narration_uri: str,
        subtitle_ass: str,
    ) -> dict:
        """Compose final video from components."""
        output_dir = Path(storage.base_dir) / job_id[:2] / job_id / "render"
        output_dir.mkdir(parents=True, exist_ok=True)

        video_path = output_dir / f"{uuid.uuid4()}.mp4"
        log_path = output_dir / f"{uuid.uuid4()}_ffmpeg.log"

        # Build FFmpeg command
        cmd = self._build_ffmpeg_cmd(
            scene_plan,
            assets,
            narration_uri,
            subtitle_ass,
            str(video_path),
            str(log_path),
        )

        logger.info("render_starting", job_id=job_id, cmd=str(cmd[:5]))

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )

            if result.returncode != 0:
                logger.error("render_failed", job_id=job_id, error=result.stderr)
                raise ValueError(f"FFmpeg failed: {result.stderr}")

            # Get video info
            duration_ms = await self._get_duration(str(video_path))
            filesize = video_path.stat().st_size

            return {
                "video_uri": str(video_path.relative_to(storage.base_dir)),
                "duration_ms": duration_ms,
                "resolution": self.resolution,
                "filesize_bytes": filesize,
                "ffmpeg_log_uri": str(log_path.relative_to(storage.base_dir)),
            }

        except subprocess.TimeoutExpired:
            logger.error("render_timeout", job_id=job_id)
            raise ValueError("Render timeout")

    def _build_ffmpeg_cmd(
        self,
        scene_plan: dict,
        assets: list[dict],
        narration_uri: str,
        subtitle_ass: str,
        output_path: str,
        log_path: str,
    ) -> list[str]:
        """Build FFmpeg command for video composition."""
        # Create concat file for images
        concat_file = Path(output_path).parent / "concat.txt"

        scenes = scene_plan.get("scenes", [])

        with open(concat_file, "w") as f:
            for i, scene in enumerate(scenes):
                # Find matching asset
                asset_uri = next((a["uri"] for a in assets if a.get("scene_id") == scene.get("scene_id")), None)

                if not asset_uri:
                    # Use placeholder
                    continue

                # Calculate duration based on narration tokens
                token_start = scene.get("token_start", 0)
                token_end = scene.get("token_end", token_start + 100)
                tokens_count = token_end - token_start

                # Duration based on ~3 words per second, ~5 chars per word
                est_duration = max(2.5, min(7.0, tokens_count / 15))

                # Get absolute path to asset
                asset_path = storage.base_dir / asset_uri

                f.write(f"file '{asset_path}'\n")
                f.write(f"duration {est_duration}\n")

        # Build complex FFmpeg command
        cmd = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_file),
            "-i", str(storage.base_dir / narration_uri),
            "-i", str(subtitle_ass),
            "-filter_complex",
            "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1[v];[v][2:s]overlay=0:0:enable='between(t,0,999)'",
            "-map", "[v]",
            "-map", "1:a",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "23",
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            str(output_path),
        ]

        return cmd

    async def _get_duration(self, video_path: str) -> int:
        """Get video duration in milliseconds."""
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            video_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        duration = float(result.stdout.strip())
        return int(duration * 1000)