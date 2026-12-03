# HybridGraphRAG

Multi-tenant HybridGraphRAG platform foundation using FastAPI, React, Qdrant, Neo4j, PostgreSQL, Groq and Docker Compose.

## Included
- JWT register/login and workspace membership
- PDF upload and page-aware text extraction
- Chunking and dense embeddings with FastEmbed
- Qdrant vector search and BM25 + Reciprocal Rank Fusion
- Groq grounded answer generation
- Optional Neo4j claim extraction with source provenance
- React + TypeScript starter interface
- Docker Compose infrastructure and basic tests

## Important scope note
This is a runnable engineering foundation, not yet a production-complete HybridGraphRAG release. Global GraphRAG community detection/map-reduce, durable Modal worker orchestration, full refresh-token lifecycle, advanced entity resolution, migrations, comprehensive evaluation and production security hardening remain planned milestones. The current local ingestion uses FastAPI BackgroundTasks and is not durable across process termination.

## Quick start
1. Copy `.env.example` to `.env`.
2. Set `GROQ_API_KEY`.
3. Run `docker compose up --build`.
4. Open `http://localhost:5173` and `http://localhost:8000/docs`.

Register, create a workspace, upload a PDF, wait for `indexed`, then ask a question.

## API
All endpoints use `/api/v1`. See `docs/API_EXAMPLES.md`.

## Architecture
- PostgreSQL: users, workspaces, documents, chunks, conversations
- Qdrant: dense vector index
- Neo4j: extracted entities and provenance-linked claims
- Redis: coordination/cache infrastructure
- MinIO: local object storage service (upload path currently uses local mounted storage)
- Groq: generation and graph extraction
- FastEmbed: local embedding model; Groq is not used for embeddings

Never use the included development secrets in production.

## Modal deployment entrypoint

`modal_app.py` defines the ASGI deployment entrypoint. Use the existing Modal Secret named `graphintel-secrets` containing the production environment variables, then deploy from the repository root with `modal deploy modal_app.py`. This entrypoint is a deployment starting point; external database connectivity, private networking, object storage, worker dispatch, and production scaling still require environment-specific validation.
