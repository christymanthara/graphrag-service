"""Audio/video loader.

Binary media never enters Neo4j: files are copied to ``data/media/`` and the
graph stores metadata plus timestamped transcript segments (ADR-0008).
Audio files can be transcribed directly; video containers first need ffmpeg
to extract the audio track.
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from graphrag_service.config import get_settings
from graphrag_service.ingestion.loaders.base import make_media_document
from graphrag_service.ingestion.models import DocumentKind, RawDocument

AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".ogg"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi"}


def media_dir() -> Path:
    """The persisted-media directory (gitignored by design)."""
    directory = Path(get_settings().app.media_dir)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def require_ffmpeg() -> str:
    """Return the ffmpeg binary path or raise a clear, actionable error."""
    binary = shutil.which("ffmpeg")
    if binary is None:
        msg = (
            "ffmpeg is required to extract audio from video containers "
            "(audio files work without it). Install it, e.g.: brew install ffmpeg"
        )
        raise RuntimeError(msg)
    return binary


def extract_audio(video_path: Path) -> Path:
    """Extract a mono 16 kHz WAV track from a video container via ffmpeg."""
    binary = require_ffmpeg()
    descriptor, name = tempfile.mkstemp(suffix=".wav")
    os.close(descriptor)
    out = Path(name)
    subprocess.run(  # noqa: S603 — fixed argument list, no shell
        [binary, "-y", "-i", str(video_path), "-vn", "-ac", "1", "-ar", "16000", str(out)],
        check=True,
        capture_output=True,
    )
    return out


def load_media(path: Path) -> RawDocument:
    """Persist media into the media dir and return its RawDocument."""
    suffix = path.suffix.lower()
    if suffix not in AUDIO_EXTS | VIDEO_EXTS:
        msg = f"unsupported media type: {suffix} ({path.name})"
        raise ValueError(msg)
    doc, data = make_media_document(path.name, path, DocumentKind.VIDEO)
    dest = media_dir() / f"{doc.id}{suffix}"
    if not dest.exists():
        dest.write_bytes(data)
    doc.media_path = str(dest)
    if suffix in VIDEO_EXTS:
        doc.audio_path = str(extract_audio(path))
    else:
        doc.audio_path = str(dest)
    return doc
