"""Subtitle Aligner - generates synchronized subtitle track."""
import re
import srt
from pathlib import Path
from app.core.storage import get_storage
from app.core.logging import get_logger

logger = get_logger(__name__)
storage = get_storage()


class SubtitleAligner:
    def __init__(self):
        self.max_drift_ms = 300
        self.p95_drift_ms_limit = 150
        self.min_coverage = 0.99

    async def align(
        self,
        job_id: str,
        script_text: str,
        audio_uri: str,
        raw_srt_uri: str | None,
    ) -> dict:
        """Align subtitles with audio using SRT from TTS or ASR fallback."""
        # Parse SRT from TTS
        srt_path = Path(storage.base_dir) / raw_srt_uri if raw_srt_uri else None

        if srt_path and srt_path.exists():
            srt_content = srt_path.read_text()
            items = self._parse_srt(srt_content)
        else:
            # ASR fallback - not implemented in MVP
            raise ValueError("Raw SRT not available and ASR fallback not implemented")

        # Normalize tokens
        script_tokens = self._tokenize(script_text)
        subtitle_tokens = self._tokenize(" ".join(item["text"] for item in items))

        # Align tokens
        aligned_items = self._align_tokens(items, script_tokens, subtitle_tokens)

        # Validate alignment
        coverage = self._calculate_coverage(aligned_items, len(script_tokens))
        drift_stats = self._calculate_drift(aligned_items)

        if coverage < 0.95:
            logger.warning("subtitle_coverage_low", job_id=job_id, coverage=coverage)
            raise ValueError(f"Subtitle coverage {coverage} below threshold")

        if drift_stats["p95"] > self.p95_drift_ms_limit:
            logger.warning("subtitle_drift_high", job_id=job_id, p95=drift_stats["p95"])

        # Generate ASS file
        ass_content = self._generate_ass(aligned_items)

        return {
            "items": aligned_items,
            "coverage_ratio": coverage,
            "p95_drift_ms": drift_stats["p95"],
            "max_drift_ms": drift_stats["max"],
            "ass_content": ass_content,
        }

    def _parse_srt(self, content: str) -> list[dict]:
        """Parse SRT content into subtitle items."""
        items = []
        for subtitle in srt.parse(content):
            items.append({
                "idx": subtitle.index,
                "start_ms": int(subtitle.start.total_seconds() * 1000),
                "end_ms": int(subtitle.end.total_seconds() * 1000),
                "text": subtitle.content,
            })
        return items

    def _tokenize(self, text: str) -> list[str]:
        """Simple word tokenization."""
        return re.findall(r'\b\w+\b', text.lower())

    def _align_tokens(self, items: list[dict], script_tokens: list[str], subtitle_tokens: list[str]) -> list[dict]:
        """Sequentially align subtitle tokens to script tokens."""
        aligned = []
        script_idx = 0

        for item in items:
            item_words = self._tokenize(item["text"])
            start_token = script_idx
            end_token = start_token + len(item_words) - 1

            # Ensure we don't exceed script length
            end_token = min(end_token, len(script_tokens) - 1)

            aligned.append({
                "idx": item["idx"],
                "start_ms": item["start_ms"],
                "end_ms": item["end_ms"],
                "text": item["text"],
                "token_start": start_token,
                "token_end": end_token,
            })

            script_idx = end_token + 1

        return aligned

    def _calculate_coverage(self, aligned_items: list[dict], total_tokens: int) -> float:
        """Calculate token coverage ratio."""
        if not aligned_items:
            return 0.0

        first_token = aligned_items[0]["token_start"]
        last_token = aligned_items[-1]["token_end"]

        covered = last_token - first_token + 1
        return covered / total_tokens if total_tokens > 0 else 0.0

    def _calculate_drift(self, aligned_items: list[dict]) -> dict:
        """Calculate drift statistics."""
        drifts = []

        for i in range(1, len(aligned_items)):
            prev_end = aligned_items[i-1]["end_ms"]
            curr_start = aligned_items[i]["start_ms"]
            drift = curr_start - prev_end
            drifts.append(abs(drift))

        if not drifts:
            return {"p95": 0, "max": 0}

        drifts.sort()
        p95_idx = int(len(drifts) * 0.95)
        p95 = drifts[p95_idx] if p95_idx < len(drifts) else drifts[-1]

        return {
            "p95": p95,
            "max": max(drifts) if drifts else 0,
        }

    def _generate_ass(self, items: list[dict]) -> str:
        """Generate ASS subtitle file."""
        ass_header = """[Script Info]
Title: Shorts Generator Subtitles
ScriptType: v4.00+
Collisions: Normal
PlayDepth: 0

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Default,Arial,48,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,2,2,2,10,10,10,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""

        lines = [ass_header]

        for item in items:
            start_time = self._ms_to_ass_time(item["start_ms"])
            end_time = self._ms_to_ass_time(item["end_ms"])

            # Wrap text to max 42 chars per line, max 2 lines
            text = self._wrap_text(item["text"], 42, 22)

            lines.append(f"Dialogue: 0,{start_time},{end_time},Default,,0,0,0,,{text}")

        return "\n".join(lines)

    def _ms_to_ass_time(self, ms: int) -> str:
        """Convert milliseconds to ASS time format."""
        hours = ms // 3600000
        ms -= hours * 3600000
        minutes = ms // 60000
        ms -= minutes * 60000
        seconds = ms // 1000
        ms -= seconds * 1000

        return f"{hours}:{minutes:02d}:{seconds:02d}.{ms:03d}"

    def _wrap_text(self, text: str, max_chars: int, max_per_line: int) -> str:
        """Wrap text to fit subtitle constraints."""
        if len(text) <= max_chars:
            return text

        words = text.split()
        lines = []
        current_line = []

        for word in words:
            if len(" ".join(current_line + [word])) <= max_chars:
                current_line.append(word)
            else:
                if current_line:
                    lines.append(" ".join(current_line))
                current_line = [word]

        if current_line:
            lines.append(" ".join(current_line))

        # Limit to 2 lines
        if len(lines) > 2:
            lines = lines[:2]

        return "\\N".join(lines)