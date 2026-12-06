from app.services.query_decomposition import decompose_question


def test_multi_interrogative_question_produces_context_and_subqueries():
    parts = decompose_question("Which company acquired Acme, and who founded Acme?")
    assert len(parts) >= 2
    assert parts[0]["kind"] == "context"
    assert any("who founded acme" in item["question"].lower() for item in parts)


def test_simple_question_is_not_artificially_split():
    parts = decompose_question("How does graph retrieval work?")
    assert len(parts) == 1
    assert parts[0]["question"] == "How does graph retrieval work?"


def test_duplicate_and_short_fragments_are_removed():
    parts = decompose_question("Who founded Acme; who founded Acme; and?")
    assert len(parts) <= 2


def test_decomposition_is_bounded():
    parts = decompose_question(
        "Who founded A; what did A build; where is A; when did A launch; who funded A",
        max_subqueries=3,
    )
    assert len(parts) <= 3
