"""Deterministic, inspectable routing for adaptive retrieval.

This planner selects among retrieval primitives already supported by the service.
It does not call an LLM, and it never changes workspace/document authorization.
"""
import re

RELATIONSHIP_TERMS = {
    "related", "relationship", "relation", "connected", "connection", "between",
    "founded", "founder", "acquired", "acquisition", "partnered", "works with",
    "depends", "dependency", "caused", "influenced", "used by", "created by",
    "belongs to", "part of", "linked", "path", "chain", "how are",
}
EXACT_LOOKUP_TERMS = {
    "exact", "id", "identifier", "version", "serial", "code", "named", "list",
    "quote", "quoted", "specific", "definition",
}
BROAD_TERMS = {
    "across", "overall", "all documents", "corpus", "compare", "comparison",
    "summarize", "summary", "themes", "trends", "overview",
}


def classify_query(question: str) -> str:
    """Return a stable query category using transparent lexical heuristics."""
    normalized = re.sub(r"[^a-z0-9_ -]", " ", question.lower())
    words = set(normalized.split())
    if any(term in normalized for term in RELATIONSHIP_TERMS):
        return "relational"
    if any(term in normalized for term in BROAD_TERMS):
        return "broad"
    if words.intersection(EXACT_LOOKUP_TERMS) or re.search(r"\b[A-Z]{2,}[-_]?\d{2,}\b", question):
        return "lexical"
    return "semantic"


def plan_retrieval(question: str, requested_mode: str) -> dict:
    """Resolve a user-selected mode or return an adaptive plan."""
    if requested_mode not in {"adaptive", "vector", "graph", "hybrid"}:
        raise ValueError("unsupported retrieval mode")

    query_type = classify_query(question)
    if requested_mode != "adaptive":
        mode = requested_mode
        include_graph = mode in {"graph", "hybrid"}
        reason = "User-selected retrieval mode; adaptive routing was bypassed."
    elif query_type == "relational":
        mode, include_graph = "hybrid", True
        reason = "Relationship or multi-hop wording benefits from lexical/dense evidence plus graph traversal."
    elif query_type == "lexical":
        mode, include_graph = "hybrid", False
        reason = "Exact terms, identifiers, or lists benefit from BM25+dense reciprocal-rank fusion."
    elif query_type == "broad":
        mode, include_graph = "hybrid", True
        reason = "Broad corpus questions use hybrid evidence and available graph claims; community-summary retrieval is not enabled."
    else:
        mode, include_graph = "vector", False
        reason = "Conceptual wording is routed to dense semantic retrieval."

    stages = []
    if mode in {"vector", "hybrid"}:
        stages.append("dense_vector_search")
    if mode == "hybrid":
        stages.extend(["bm25_lexical_search", "reciprocal_rank_fusion"])
    if include_graph:
        stages.extend(["entity_candidate_extraction", "bounded_graph_traversal", "source_provenance_validation"])
    stages.append("evidence_grounded_generation")
    return {
        "requested_mode": requested_mode,
        "query_type": query_type,
        "selected_mode": mode,
        "include_graph": include_graph,
        "reason": reason,
        "stages": stages,
    }
