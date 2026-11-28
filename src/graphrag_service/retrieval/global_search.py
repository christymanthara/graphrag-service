"""Global search: answer broad questions from community summaries (ADR-0014).

Map-reduce style, simplified for one level of communities: rank community
summaries by embedding similarity to the question and return the top ones as
context blocks. Cost is bounded by the number of communities (small in
practice); scale limits noted in ADR-0014.
"""

import numpy as np

from graphrag_service.ingestion.communities import community_summaries
from graphrag_service.llm.factory import get_embeddings
from graphrag_service.retrieval.base import Retrieved


def global_search(question: str, k: int = 3) -> list[Retrieved]:
    """Rank community summaries against the question by embedding similarity."""
    summaries = community_summaries()
    if not summaries:
        return []
    vectors = np.asarray(
        get_embeddings().embed_documents([question] + [s for _, s in summaries]),
        dtype=np.float32,
    )
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    unit = vectors / norms
    query = unit[0]
    similarities = unit[1:] @ query
    order = np.argsort(similarities)[::-1][:k]
    return [
        Retrieved(
            chunk_id=summaries[i][0],
            doc_id=summaries[i][0],
            source=summaries[i][0],
            text=summaries[i][1],
            score=float(similarities[i]),
            origin="global",
        )
        for i in order
    ]
