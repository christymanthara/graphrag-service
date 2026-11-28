"""Ontology: the label/relationship vocabulary that constrains extraction.

Relation *types* are written as a property on a generic ``:RELATED`` edge
(``kind``) because dynamic relationship types in Cypher are version-sensitive;
keeping one edge type with a kind property is queryable and stable (ADR-0009).
"""

from dataclasses import dataclass

DEFAULT_NODE_LABELS: tuple[str, ...] = (
    "Person",
    "Organization",
    "Location",
    "Product",
    "Event",
    "Technology",
    "Concept",
)

DEFAULT_RELATION_KINDS: tuple[str, ...] = (
    "RELATED_TO",
    "PART_OF",
    "WORKS_FOR",
    "LOCATED_IN",
    "CREATED",
    "PARTICIPATED_IN",
)


@dataclass(frozen=True)
class Ontology:
    """Allowed extraction vocabulary plus optional extra LLM instructions."""

    node_labels: tuple[str, ...] = DEFAULT_NODE_LABELS
    relation_kinds: tuple[str, ...] = DEFAULT_RELATION_KINDS
    additional_instructions: str = ""


DEFAULT_ONTOLOGY = Ontology()
