# Architecture notes

PostgreSQL is the canonical application store. Qdrant and Neo4j are derived indexes. Original files are stored in a persistent file/object store. Redis is reserved for cache and coordination.

The initial implementation uses FastAPI BackgroundTasks, which are not durable across process termination. Production must use a durable job ledger, retryable stages and versioned index publication. A document must not be queryable until indexing validation passes.

Dense Qdrant candidates and BM25 candidates are fused using Reciprocal Rank Fusion. Graph claims supplement retrieval when entity candidates are found. Global GraphRAG is not implemented in this starter.

Every workspace data operation must verify membership. Search includes workspace filters; graph records carry workspace_id. More adversarial isolation tests are required before production.
