"""TTS Generator - synthesizes narration using Edge TTS."""
import edge_tts
import asyncio
import uuid
from pathlib import Path
from app.core.config import get_settings
from app.core.storage import get_storage
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()
storage = get_storage()


class TTSGenerator:
    def __init__(self):
        self.voice = "pt-BR-FranciscaNeural"
        self.timeout = 20
        self.max_retries = 2

    async def generate(self, job_id: str, text: str) -> dict:
        """Synthesize narration audio and subtitles."""
        output_dir = Path(storage.base_dir) / job_id[:2] / job_id / "tts"
        output_dir.mkdir(parents=True, exist_ok=True)

        audio_path = output_dir / f"{uuid.uuid4()}.mp3"
        srt_path = output_dir / f"{uuid.uuid4()}.srt"

        for attempt in range(self.max_retries):
            try:
                # Synthesize with edge-tts
                communicate = edge_tts.Communicate(text, self.voice)
                await communicate.save(str(audio_path))

                # Generate subtitles
                sub_communicate = edge_tts.Communicate(text, self.voice)
                await sub_communicate.save(str(srt_path))

                # Get duration
                import struct
                duration_ms = await self._get_duration(str(audio_path))

                # Normalize audio
                normalized_path = output_dir / f"{uuid.uuid4()}_normalized.mp3"
                await self._normalize_audio(str(audio_path), str(normalized_path))

                audio_uri = str(audio_path.relative_to(storage.base_dir))
                normalized_uri = str(normalized_path.relative_to(storage.base_dir))
                srt_uri = str(srt_path.relative_to(storage.base_dir))

                return {
                    "audio_uri": audio_uri,
                    "normalized_audio_uri": normalized_uri,
                    "raw_subtitles_uri": srt_uri,
                    "duration_ms": duration_ms,
                    "provider": "edge_tts",
                    "voice": self.voice,
                }

            except Exception as e:
                logger.warning("tts_generation_failed", job_id=job_id, attempt=attempt+1, error=str(e))

                if attempt == self.max_retries - 1:
                    raise

                # Retry with sanitized text
                text = self._sanitize_text(text)

        raise ValueError("TTS generation failed after max retries")

    def _sanitize_text(self, text: str) -> str:
        """Remove problematic characters."""
        import re
        # Remove special characters that may cause issues
        text = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', text)
        # Collapse multiple spaces
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    async def _get_duration(self, audio_path: str) -> int:
        """Get audio duration in milliseconds using ffprobe."""
        import subprocess
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            audio_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        duration = float(result.stdout.strip())
        return int(duration * 1000)

    async def _normalize_audio(self, input_path: str, output_path: str):
        """Normalize audio levels."""
        import subprocess
        cmd = [
            "ffmpeg", "-y", "-i", input_path,
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar", "24000",
            "-ac", "1",
            output_path
        ]
        subprocess.run(cmd, capture_output=True, text=True)