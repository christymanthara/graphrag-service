"""Audio transcription via OpenAI, keeping per-segment timestamps (ADR-0008).

Not a chat/embedding call — the raw client comes from ``llm.factory.get_audio_client``
(sanctioned exception to ADR-0002). Segments are grouped into ~minute-long blocks so
chunks carry usable citation windows.
"""

from pathlib import Path
from typing import Any

from graphrag_service.config import get_settings
from graphrag_service.ingestion.models import TranscriptSegment
from graphrag_service.llm.factory import get_audio_client


def transcribe(audio_path: Path) -> list[TranscriptSegment]:
    """Transcribe an audio file into timestamped segments."""
    client = get_audio_client()
    with audio_path.open("rb") as handle:
        result = client.audio.transcriptions.create(
            model=get_settings().openai.transcribe_model,
            file=handle,
            response_format="verbose_json",
        )
    raw_segments: list[Any] = list(getattr(result, "segments", None) or [])
    if not raw_segments:
        text = getattr(result, "text", "") or ""
        return [TranscriptSegment(idx=0, start_s=0.0, end_s=0.0, text=text)] if text.strip() else []

    def _field(segment: Any, name: str) -> float:
        value = segment[name] if isinstance(segment, dict) else getattr(segment, name)  # noqa: B009 — segments may be dicts or models
        return float(value or 0)

    def _text(segment: Any) -> str:
        value = segment["text"] if isinstance(segment, dict) else getattr(segment, "text")  # noqa: B009
        return str(value or "").strip()

    return [
        TranscriptSegment(idx=i, start_s=_field(s, "start"), end_s=_field(s, "end"), text=_text(s))
        for i, s in enumerate(raw_segments)
        if _text(s)
    ]


def group_segments(
    segments: list[TranscriptSegment], target_seconds: float = 60.0
) -> list[TranscriptSegment]:
    """Merge consecutive segments into roughly ``target_seconds`` blocks (pure)."""
    if not segments:
        return []
    grouped: list[TranscriptSegment] = []
    current: list[TranscriptSegment] = []
    for segment in segments:
        current.append(segment)
        span = segment.end_s - current[0].start_s
        if span >= target_seconds:
            grouped.append(_merge(current, len(grouped)))
            current = []
    if current:
        grouped.append(_merge(current, len(grouped)))
    return grouped


def _merge(parts: list[TranscriptSegment], idx: int) -> TranscriptSegment:
    return TranscriptSegment(
        idx=idx,
        start_s=parts[0].start_s,
        end_s=parts[-1].end_s,
        text=" ".join(p.text for p in parts).strip(),
    )
