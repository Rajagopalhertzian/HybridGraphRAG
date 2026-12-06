# HybridGraphRAG architecture

## Request and retrieval path

React/TypeScript workspace → FastAPI authenticated API → workspace/document ACL filter → dense Qdrant retrieval and/or Neo4j claim/path retrieval → BM25 + dense reciprocal-rank fusion → evidence-grounded Groq generation → source citations and persisted conversation.

The API reports the retrieval mode, vector/lexical candidates, fused results, graph claims/path provenance, final evidence count, approximate context tokens and request latency. Graph claims are checked against live indexed chunk rows before being used or cited, so stale derived-index entries cannot independently authorize evidence.

## Document ingestion

Upload and duplicate detection → PostgreSQL document/job record → Redis/RQ durable queue → worker stages:

1. Parse PDF and record page count
2. Chunk and persist source-linked chunks
3. Embed and upsert Qdrant vectors
4. Extract canonical entities/claims and persist Neo4j provenance
5. Mark the document indexed only after successful completion

Stage and progress values are worker-reported. RQ retries are bounded and scheduled; job IDs are persisted and queued/processing records are reconciled after API restart. Re-indexing removes prior chunk/vector/claim artifacts before rebuilding. A failure is visible with an error and retry action.

## Data stores

- PostgreSQL is canonical for accounts, workspaces, ACLs, source files' metadata, chunks, conversations, audit events, Golden Dataset versions, evaluation runs and per-case results.
- Qdrant stores dense vectors with workspace/document metadata filters.
- Neo4j stores workspace-scoped entities and claim relations linked to source document and chunk IDs.
- Redis backs RQ queues, retry scheduling and API rate limiting.
- Compose stores original PDFs on a mounted local upload directory. Modal requires a durable external file/object store; container-local paths are not sufficient for production persistence.

## Evaluation path

Golden Dataset version snapshot → asynchronous evaluation worker → each question run independently through Vector, Graph and Hybrid modes → deterministic retrieval metrics plus RAGAS judge metrics → persisted case evidence, score/status, latency and run metadata.

RAGAS metrics use the configured Groq model as judge and FastEmbed for embedding-dependent metrics. Unavailable/error/not-applicable metrics remain explicitly marked. Runs record dataset snapshot/version, model, prompt version, retrieval parameters, build version and document ACL scope.

## Security and operations

- Server-side workspace membership and document ACL checks on retrieval and resource APIs.
- Restricted document grants and audit events.
- JWT authentication, request IDs, structured request logs, Redis-backed per-client rate limiting and Prometheus HTTP metrics.
- Alembic startup migration, liveness/readiness probes and Docker Compose worker.
- Modal API and worker entrypoints use external persistent services and secrets.

## Reliability boundary

This architecture includes durable local job handling and automated tests, but deployment readiness depends on live infrastructure validation, real service credentials, durable file storage, RAGAS quota/cost controls and operational worker supervision. Chat is currently request/response rather than token-streamed; global graph community summarization and candidate-question generation are not implemented.


## Adaptive retrieval planner

Chat supports an `adaptive` retrieval mode alongside explicit `vector`, `graph`, and `hybrid` modes. The planner is deterministic and transparent: relationship/multi-hop questions select hybrid retrieval plus bounded graph traversal; exact terms and identifiers select hybrid BM25+dense fusion; conceptual questions select dense vector retrieval; broad questions use the available hybrid and graph evidence components.

The API response `retrieval_trace.planner` reports the query category, selected mode, routing reason, and execution stages. Explicit user-selected modes are preserved. This initial planner is a lexical heuristic, not an LLM router, and broad queries do not yet use community-summary retrieval. Evaluate the routing against the workspace's golden dataset before treating it as optimal.


## Query decomposition and graph evidence paths

For graph-enabled retrieval plans, the API applies conservative, rule-based decomposition to explicit multi-part questions. The original question is retained as a context-bearing retrieval step, with up to three additional interrogative clauses (four total steps). Single-part questions remain unchanged. Each step runs under the same workspace and permitted-document filter; dense/BM25 results are deduplicated and fused across steps, and graph claims are deduplicated by their source claim identity.

The chat `retrieval_trace.decomposition` object reports each subquery and candidate/claim counts. `retrieval_trace.evidence_paths` and `graph_claims` record the entity path, hop count, source document/chunk, and originating subquery. The UI renders these paths and provides a source-chunk action. Decomposition is heuristic rather than LLM-based, capped to control retrieval fan-out, and should be measured against golden multi-hop questions before enabling as a default for all traffic.


## Graph quality and provenance dashboard

The workspace Graph Quality view calls `GET /api/v1/workspaces/{workspace_id}/graph/quality`. It reports indexed-document graph coverage, graph claim and unique-claim counts, structural source-ID completeness, and validation of distinct (document, chunk) source pairs against the SQL chunk/document records.

The endpoint first filters indexed documents through the caller's document-read permissions and only queries graph claims for those IDs. Source-pair verification is capped at 20,000 pairs; the response identifies when sampling was applied. These are auditable integrity and coverage indicators, not an inferred single graph-quality score. A high coverage rate does not prove extraction correctness; use sampled source inspection and a gold-standard graph evaluation set for semantic precision/recall.
