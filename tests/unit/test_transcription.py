"""Unit tests for transcript segment grouping."""

from graphrag_service.ingestion.transcription import group_segments


def _seg(idx: int, start: float, end: float) -> object:  # returns TranscriptSegment
    from graphrag_service.ingestion.models import TranscriptSegment

    return TranscriptSegment(idx=idx, start_s=start, end_s=end, text=f"line {idx}")


def test_group_segments_merges_into_target_blocks() -> None:
    segments = [_seg(i, i * 10.0, (i + 1) * 10.0) for i in range(12)]  # 10s each, 120s total
    grouped = group_segments(segments, target_seconds=60.0)
    assert len(grouped) == 2
    assert grouped[0].idx == 0
    assert grouped[0].start_s == 0.0
    assert grouped[1].end_s == 120.0
    assert "line 0" in grouped[0].text and "line 5" in grouped[0].text
    assert "line 11" in grouped[1].text


def test_group_segments_handles_empty_and_short() -> None:
    assert group_segments([]) == []
    one = group_segments([_seg(0, 0.0, 5.0)], target_seconds=60.0)
    assert len(one) == 1 and one[0].text == "line 0"
