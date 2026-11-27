"""Gradio frontend: a thin client over the rag/ingestion layers.

No business logic here — callbacks call the same functions the API uses.
The demo is mounted into the API app at /ui (see api.main) and can also run
standalone via ``graphrag ui`` for local development.
"""
