"""Conservative query decomposition for explainable multi-hop retrieval.

This is intentionally heuristic: it preserves the original question, emits a small
number of answerable clauses, and never invents entities or facts.
"""
import re


def decompose_question(question: str, max_subqueries: int = 4) -> list[dict]:
    original = re.sub(r"\s+", " ", question).strip()
    if not original:
        return []

    # Split explicit multi-part interrogatives and semicolon-separated clauses.
    # Keep generic "X and Y" intact because it often names a single comparison.
    patterns = [
        r"\s*;\s*",
        r"\s+and\s+(?=(?:who|what|where|when|why|how|which|whose|whether)\b)",
        r"\s*,\s*(?=(?:and\s+)?(?:who|what|where|when|why|how|which|whose)\b)",
    ]
    pieces = [original]
    for pattern in patterns:
        next_pieces = []
        for piece in pieces:
            next_pieces.extend(re.split(pattern, piece, flags=re.IGNORECASE))
        pieces = next_pieces

    cleaned=[]
    for piece in pieces:
        text=re.sub(r"^(?:and\s+)?", "", piece.strip(), flags=re.IGNORECASE)
        text=text.strip(" ?.!;")
        if len(text.split()) < 2:
            continue
        if text and text.casefold() not in {x.casefold() for x in cleaned}:
            cleaned.append(text)

    if len(cleaned) <= 1:
        return [{"index": 1, "question": original, "kind": "original"}]

    # Add the original question as a context-bearing first step, followed by
    # subquestions. The cap prevents accidental retrieval fan-out.
    selected=cleaned[:max_subqueries-1]
    result=[{"index":1,"question":original,"kind":"context"}]
    result.extend({"index":i+2,"question":clause+"?", "kind":"subquestion"}
                  for i,clause in enumerate(selected))
    return result[:max_subqueries]
