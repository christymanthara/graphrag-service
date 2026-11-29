# Decision records

ADRs capture **why** the repo is built the way it is, so future contributors (and
future sessions with AI assistants) don't re-litigate settled choices or break them
by accident.

Rules of thumb:

- One ADR per decision, numbered `adr-NNNN-short-title.md`, never renumbered.
- Accepted ADRs are **immutable** — to change course, write a new ADR that supersedes
  the old one and mark the old one `Superseded by ADR-NNNN`.
- Keep them short: Context → Decision → Consequences.

| # | Decision | Status |
|---|---|---|
| [0001](adr-0001-uv-single-package.md) | uv + single-package src layout | Accepted |
| [0002](adr-0002-langchain-model-surface.md) | LangChain as the only model-call surface; Neo4j libraries confined | Accepted |
| [0003](adr-0003-langfuse-observability.md) | Langfuse for tracing, evals, prompt management | Accepted |
| [0004](adr-0004-gradio-mounted-in-fastapi.md) | Gradio UI mounted into the FastAPI app | Accepted |
| [0005](adr-0005-import-contracts.md) | Architecture boundaries enforced by import-linter | Accepted |
| [0006](adr-0006-mkdocs-over-docusaurus.md) | MkDocs Material over Docusaurus for the docs site | Accepted |
| [0007](adr-0007-tiered-conversation-memory.md) | Tiered conversation memory (tier 1: Neo4j-backed threads) | Accepted |
| [0008](adr-0008-media-ingestion.md) | Media ingestion: bytes on disk, metadata + transcripts in the graph | Accepted |
| [0009](adr-0009-ingestion-pipeline-chunking.md) | Ingestion pipeline, identity scheme, chunking & extraction strategy | Accepted |
| [0010](adr-0010-hybrid-retrieval-citations.md) | Hybrid retrieval (vector/keyword/entity, RRF) and the citation contract | Accepted |
| [0011](adr-0011-golden-set-evals.md) | Golden-set evals as a regression gate (retrieval gate + LLM judge) | Accepted |
| [0012](adr-0012-local-embeddings-embeddinggemma.md) | Local embeddings: google/embeddinggemma-2 (768d) via sentence-transformers | Accepted |
| [0013](adr-0013-async-ingestion-arq.md) | Async ingestion on Redis/ARQ with a job-status API | Accepted |
| [0014](adr-0014-resolution-communities-global.md) | Entity resolution, GDS communities and global search | Accepted |
| [0015](adr-0015-versioning-governance-conflicts.md) | Document supersession, merge governance, conflict detection (utopia borrowings) | Accepted |
