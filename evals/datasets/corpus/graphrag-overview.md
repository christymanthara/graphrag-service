# What is GraphRAG?

GraphRAG combines a knowledge graph with retrieval-augmented generation. Documents
are ingested into a graph of chunks, entities and relations; at question time the
system retrieves relevant chunks from the graph and the language model answers with
citations pointing back to the original sources.

Compared to plain RAG, GraphRAG can follow entity relations across documents: an
entity extracted from one document links to the chunks that mention it anywhere in
the corpus, so questions spanning multiple documents still resolve to connected
evidence.

The three retrieval legs in this service are vector search (embedding similarity),
keyword search (full-text index) and entity expansion (graph lookups), fused with
reciprocal rank fusion.
