# HybridGraphRAG — Agentic Upgrade Plan

## Scope and constraints

Build on the existing `HybridGraphRAG` repository. Preserve its FastAPI/React application, PostgreSQL canonical metadata and ACLs, Qdrant dense retrieval, BM25 + reciprocal-rank fusion, Neo4j source-linked claims, Redis/RQ jobs, citations, audit events, and evaluation harness.

**In scope:** an explicit query router, defense-in-depth input/retrieval/tool/output guardrails, bounded agent orchestration, read-only MCP server integration, better evaluation/security tests, and production-readiness improvements.

**Out of scope:** a separate Search product/API/UI, replacing the existing retriever, an autonomous unrestricted agent, write-capable MCP tools in the first release, and claiming production scale/security certification without tests.

## Repository baseline observed

The current chat route in `backend/app/api/routes.py` accepts a fixed `retrieval_mode` (vector/graph/hybrid), calls retrieval directly, then calls `generate_answer`. This is a useful deterministic RAG path but is not yet an intent-aware router or agent workflow.

Existing controls include JWT authentication, workspace membership, document ACLs, document filters, Pydantic request bounds, basic upload validation, a system prompt that labels source documents untrusted, per-client rate limiting, request IDs/logging, audit events, and retrieval/evaluation traces.

Gaps to address based on repository inspection:
- No central request policy pipeline or risk/intent classifier.
- No explicit input injection/abuse screening, per-user quota, or login throttling policy.
- No distinct retrieval planner that selects graph only when useful and falls back safely.
- No centralized tool registry/policy executor; no tool actions today.
- No citation integrity / claim-support validator before response persistence.
- Generation returns plain text; structured refusal/partial-support state is not consistently validated.
- Graph extraction inserts source text into the extraction prompt and needs a stronger structured/untrusted-data boundary plus output validation.
- Security checklist itself lists refresh/revocation, CSRF/cookie strategy, org administration, malware scanning, private object storage, audit retention, and cross-tenant testing as outstanding.
- Upload endpoint currently accepts PDF only and reads the entire file into memory; do not expand formats without size, parser and storage controls.

These are code-review findings from the repository snapshot, not a live penetration test.

## Target request pipeline

`HTTP/MCP caller → identity + tenant context → schema/canonicalization → deterministic input policy → intent/risk router → authorized retrieval plan → ACL-enforced retrieval → evidence validation/reranking → bounded generation/agent step → output policy + citation checks → persist/audit → response`

A single shared application service must implement this path for REST and MCP. MCP must never call database, Qdrant, Neo4j or model clients directly.

## Router design

Implement a small typed `QueryPlan` (Pydantic) with:
- `intent`: document_qa | summarize | compare | explain_relationship | sql_read | tool_request | unsupported
- `retrieval_strategy`: dense | hybrid | graph | hybrid_plus_graph | none
- `needs_retrieval`, `needs_tool`, `risk_level`
- bounded `top_k`, `graph_depth`, selected authorized document IDs
- `reason_code` and router confidence

Routing policy:
1. Deterministic rules first for simple requests, explicit modes and unsupported actions.
2. A model may classify ambiguous intent into the strict schema; it cannot grant access or permissions.
3. Hybrid is the default evidence path. Add graph retrieval for entity/relationship or multi-hop questions; use graph-only only when the query is genuinely graph-centric.
4. SQL is read-only, parameterized and limited to allowlisted tables/columns. Do not allow model-authored arbitrary SQL.
5. Tools are selected from a fixed registry and filtered by caller scope and risk.
6. Low confidence, conflicting intent or policy uncertainty routes to clarification/refusal, not broader permissions.
7. Always enforce workspace/document ACLs in service code after planning and immediately before tool execution.

## Guardrail layers

### Input guardrails
- Request schemas, character/token limits, normalization, encoding checks and safe error messages.
- Rate/concurrency/token budgets per user, tenant and endpoint; login throttling and abuse signals.
- Detect prompt-injection and jailbreak indicators, but do not rely on keyword/regex detection as the security boundary.
- Separate user instruction from quoted/source content; use server-authoritative conversation history.
- Classify requests for prohibited, sensitive, out-of-scope or high-risk actions. Ask a clarifying question or refuse when needed.
- Avoid logging full prompts or documents by default; redact secrets and PII.

### Retrieval and context guardrails
- Apply workspace and document ACL filters before content is returned to the model.
- Re-check document status, version and authorization for every evidence item; stale vectors/claims must not authorize access.
- Limit top-k, graph hops, context bytes/tokens, query expansion and retrieval time.
- Mark document chunks and MCP/tool results as untrusted data; never merge them into trusted system instructions.
- Detect conflicting evidence and retain source metadata. Use only authorized sources in citations.
- Add optional hidden-text / OCR anomaly detection when expanding to scanned or Office formats; send suspicious or incomplete extraction to review.

### Tool/action guardrails
- Central `ToolRegistry` with name, typed schema, description, required scopes, risk class, timeout, rate limit and side-effect flag.
- Policy enforcement point validates user intent, tool name, exact arguments, resource IDs and caller permissions at execution time.
- Least-privilege service credentials; read-only DB/tool credentials; network egress allowlist where applicable.
- Tool outputs are untrusted and pass through output/context controls.
- Human approval required for write, delete, publish, external send, or other consequential actions. Approval shows the exact action, target, arguments and impact; re-authorize at execution time.
- First iteration has no destructive tools and no general shell, arbitrary HTTP, filesystem, or arbitrary SQL tool.

### Output guardrails
- Generate a structured internal response: answer, support status, citations, claim/evidence mapping, refusal reason and follow-up requirement.
- Validate schema and citation IDs against the retrieved evidence set; reject fabricated/unknown source labels.
- Check answer claims against evidence with deterministic checks first and optional evaluator model second. Evaluator model is advisory, not a security authority.
- If support is weak, return an explicit insufficient-evidence response rather than confident completion.
- Apply PII/secrets policy and tenant-specific output restrictions before persistence/return.
- Sanitize Markdown/HTML and URLs before frontend rendering; prevent unsafe links and injection.
- Never expose system prompts, credentials, internal traces or chain-of-thought. Return concise decision/evidence metadata instead.

## MCP integration (only external protocol addition)

Implement a read-only MCP **server** using the official Python SDK, isolated in `backend/app/mcp/`. Prefer Streamable HTTP for remote deployment; use stdio only for local desktop integrations. Pin a tested SDK major/minor and keep MCP transport dependencies isolated from core RAG.

Initial tools:
- `ask_knowledge_base(question, workspace_id, selected_document_ids?)`
- `retrieve_evidence(question, workspace_id, limit?)`
- `get_document_metadata(document_id)`
- `get_document_excerpt(document_id, source_location)`

Each tool calls the canonical application service, obtains caller identity/tenant from authenticated transport context, validates arguments, applies the same input and ACL policies, limits returned content, and emits audit/trace IDs. Do not trust caller-supplied workspace identity without verifying membership. No standalone search endpoint or search UI is added. Do not expose raw DB, vector, graph or file-system operations.

## Agent architecture: bounded, not multi-agent for its own sake

Start with a single orchestrator state machine:
- `classify → plan → retrieve → assess_evidence → answer`
- optional `tool_proposal → policy_check → approval → execute → verify`

Use explicit states, typed inputs/outputs, max steps, timeouts, retry budgets and token/cost ceilings. Preserve deterministic RAG as a fallback and make agent mode opt-in until evaluated. Avoid CrewAI/LangGraph/etc. merely for branding; adopt a graph runtime only if durable pause/resume, branching or HITL state becomes necessary.

## Features to prioritize

### P0 — Safe foundation
1. Central `QueryService` shared by REST and MCP.
2. Typed router/QueryPlan with hybrid default and graph-on-demand.
3. Input policy and per-user/tenant budgets.
4. Citation/evidence validation and structured answer contract.
5. Tool policy boundary (even before tools are enabled).
6. Adversarial tests: direct/indirect injection, cross-tenant IDs, unauthorized document filters, stale citations, malformed router/tool JSON.

### P1 — Useful agentic behavior
1. Read-only MCP server and MCP Inspector integration tests.
2. Evidence sufficiency/contradiction assessment.
3. Query decomposition for comparison and multi-document questions, with bounded subqueries.
4. Read-only parameterized SQL over explicitly approved structured datasets.
5. Human approval state/persistence for future side-effect tools.
6. Prompt/model/retriever versioned regression evaluation and security test suite.

### P2 — Operational maturity
1. Refresh-token rotation/revocation or short-lived sessions with a documented strategy.
2. Login throttling, per-user rate/cost budgets and circuit breakers.
3. Private object storage and malware scanning; streaming upload limits.
4. Structured telemetry for route, guardrail decision, retrieval quality, model latency/cost and tool calls; redact content.
5. Live integration tests against real service containers; dependency/container scanning and secret checks.
6. Streaming response only after cancellation, authorization, partial-output and output-guardrail semantics are defined.

### P3 — Scale and advanced retrieval (only after evidence)
- Versioned document snapshots and atomic index publication.
- Reranking if measured evaluation improves ranking enough to justify latency/cost.
- Graph community summaries/global GraphRAG only for questions where graph evaluation demonstrates value.
- Queue/storage/tenant partitioning and load testing before making scale claims.

## Acceptance criteria

- REST and MCP produce equivalent policy decisions for the same caller and request.
- No cross-workspace or restricted-document content is disclosed by vector, graph, citations, previews, MCP or tool results.
- Every model-proposed route/tool/action is validated in application code.
- High-risk side effects cannot execute without exact-action approval and a fresh authorization check.
- Every returned citation resolves to an authorized, indexed source chunk and supports the cited passage.
- Prompt injection in user text, PDFs and tool output cannot change tool permissions or trusted instructions.
- Router/tool failures safely fall back or return a typed error; no unrestricted fallback.
- Regression and adversarial tests run in CI; no production-readiness claim until live infrastructure, security and load tests pass.

## Implementation discipline

Implement in small PRs against `feat/agentic-guardrails-mcp`. Inspect and test each existing service before changing it. Keep current REST and frontend behavior backward-compatible. Add dependencies only when a concrete feature requires them. Do not mark a capability implemented until code, tests and runtime validation prove it.
