"""Version handling and conflict detection for re-ingested documents (ADR-0015).

Designs borrowed from deeplethe/utopia (issue #1): a changed re-ingestion of the
same source supersedes the previous version (supersession chain) instead of
leaving unrelated duplicates, and entity-level differences between versions are
recorded as open conflicts for review — silently overwriting knowledge is never
an option.
"""

import hashlib

from graphrag_service.graph.repositories import versioning as repo
from graphrag_service.ingestion.models import RawDocument
from graphrag_service.observability.logging import get_logger

logger = get_logger(__name__)


def _norm(name: str) -> str:
    return " ".join(name.lower().split())


def superseded_doc_id(doc: RawDocument) -> str | None:
    """Return the current version's id when its content differs from ``doc``.

    Same content → None (the existing idempotent MERGE handles it); different
    content under the same source/kind → the old document id to supersede.
    """
    current = repo.current_version(doc.source, doc.kind.value)
    if current and current["contentHash"] != doc.content_hash:
        return current["id"]
    return None


def link_version(old_id: str, new_id: str) -> None:
    """Record the supersession edge between two document versions."""
    repo.link_superseded_by(old_id, new_id)


def classify_entity_conflicts(
    old: dict[str, dict[str, str]], new: dict[str, dict[str, str]]
) -> list[tuple[str, str, str]]:
    """Pure: compare entity versions → (type, key, detail) triples.

    ``old``/``new`` map normalized entity name → {name, type}.
    """
    conflicts: list[tuple[str, str, str]] = []
    for key, new_entity in sorted(new.items()):
        old_entity = old.get(key)
        if old_entity and old_entity["type"] != new_entity["type"]:
            conflicts.append(
                (
                    "entity_type_changed",
                    key,
                    f"entity '{new_entity['name']}' changed type "
                    f"{old_entity['type']} → {new_entity['type']}",
                )
            )
    for key, old_entity in sorted(old.items()):
        if key not in new:
            conflicts.append(
                (
                    "entity_absent",
                    key,
                    f"entity '{old_entity['name']}' ({old_entity['type']}) is no "
                    "longer mentioned in this version",
                )
            )
    return conflicts


def detect_version_conflicts(old_doc_id: str, new_doc_id: str) -> list[str]:
    """Record entity-level conflicts between two versions of the same source."""
    old = {_norm(e["name"]): e for e in repo.document_entity_versions(old_doc_id)}
    new = {_norm(e["name"]): e for e in repo.document_entity_versions(new_doc_id)}
    created: list[str] = []
    for conflict_type, key, detail in classify_entity_conflicts(old, new):
        digest = hashlib.sha256(f"{new_doc_id}:{conflict_type}:{key}".encode()).hexdigest()[:16]
        conflict_id = f"conflict:{digest}"
        repo.create_conflict(conflict_id, conflict_type, detail, new_doc_id)
        created.append(conflict_id)
    if created:
        logger.warning("version_conflicts_detected", count=len(created), new_doc=new_doc_id)
    return created
