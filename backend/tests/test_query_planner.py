from app.services.query_planner import classify_query, plan_retrieval


def test_relationship_question_routes_to_hybrid_graph():
    plan = plan_retrieval("How are Company A and Company B connected?", "adaptive")
    assert plan["query_type"] == "relational"
    assert plan["selected_mode"] == "hybrid"
    assert plan["include_graph"] is True
    assert "bounded_graph_traversal" in plan["stages"]


def test_exact_identifier_uses_hybrid_without_graph():
    plan = plan_retrieval("Find the exact version identifier for model X", "adaptive")
    assert plan["query_type"] == "lexical"
    assert plan["selected_mode"] == "hybrid"
    assert plan["include_graph"] is False
    assert "bm25_lexical_search" in plan["stages"]


def test_conceptual_question_uses_vector_search():
    plan = plan_retrieval("Explain the intuition behind attention mechanisms", "adaptive")
    assert plan["query_type"] == "semantic"
    assert plan["selected_mode"] == "vector"
    assert plan["include_graph"] is False


def test_broad_question_uses_available_hybrid_graph_components():
    plan = plan_retrieval("Summarize the overall themes across all documents", "adaptive")
    assert plan["query_type"] == "broad"
    assert plan["selected_mode"] == "hybrid"
    assert plan["include_graph"] is True
    assert "community_summary_search" not in plan["stages"]


def test_explicit_mode_is_not_overridden():
    plan = plan_retrieval("How are these entities related?", "vector")
    assert plan["selected_mode"] == "vector"
    assert plan["include_graph"] is False
    assert plan["requested_mode"] == "vector"
