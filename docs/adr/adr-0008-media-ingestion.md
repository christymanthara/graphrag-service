# ADR-0008: Media (audio/video) ingestion — metadata in the graph, bytes in files

**Status:** Accepted · **Date:** 2026-11-28

## Context

The corpus will include audio/video, which was not in the original phase plan.
Two questions had to be settled before building: where the bytes live, and how
timestamped content becomes retrievable knowledge.

## Decision

- **Neo4j stores metadata and transcripts, never binary media.** Files are copied to
  ``data/media/`` (or object storage later); the graph holds ``(:Document {kind:'video'})``
  plus ``(:VideoSegment {startS, endS, text})`` nodes.
- Audio is transcribed with OpenAI **whisper-1** (`OPENAI_TRANSCRIBE_MODEL`,
  `verbose_json` for timestamps). Video containers first extract a mono 16 kHz WAV
  track with **ffmpeg** (required only for video containers; audio files work without it).
- Raw transcript segments are grouped into ~60 s blocks (`transcription.group_segments`),
  each block is chunked normally, and every chunk keeps ``startS/endS`` plus a
  ``(:Chunk)-[:SEGMENT]->(:VideoSegment)`` link — so retrieval results can cite
  "at 12:34 in the video".
- Transcription uses the raw OpenAI client built in ``llm.factory.get_audio_client``:
  a sanctioned exception to ADR-0002 because langchain-openai 1.x has no transcription
  surface. Segments then flow through the standard text pipeline.
- Media identity comes from the **file bytes** (sha256), so re-uploading the same video
  is a no-op even though its text is produced at runtime.

## Consequences

- One retrieval path covers documents and videos: chunks are chunks.
- ffmpeg becomes an operational dependency for video containers (CI does not ingest
  video, so CI is unaffected).
- The whisper API is a per-minute cost at ingest time; batch/off-peak ingestion
  (phase 4 worker) should respect budgets.
- Playback citations need a player-deep-link convention (source URI + ``startS``),
  deferred to phase 3's citation layer.
