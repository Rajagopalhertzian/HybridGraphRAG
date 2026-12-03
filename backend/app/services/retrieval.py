import re
from rank_bm25 import BM25Okapi
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.entities import Chunk, Document
from app.services import vector_store
from app.services.graph_store import graph_search

def tokens(text: str):
    return re.findall(r"[a-zA-Z0-9_]+", text.lower())

def retrieve(db: Session, workspace_id: str, question: str, top_k: int = 6):
    dense = vector_store.search(workspace_id, question, limit=max(top_k * 3, 12))
    rows = db.execute(select(Chunk, Document).join(Document, Chunk.document_id == Document.id)
        .where(Chunk.workspace_id == workspace_id, Document.status == "indexed")).all()
    lexical = []
    if rows:
        chunks = [row[0] for row in rows]
        bm25 = BM25Okapi([tokens(c.text) for c in chunks])
        scores = bm25.get_scores(tokens(question))
        lexical = sorted(zip(chunks, scores), key=lambda pair: pair[1], reverse=True)[:top_k * 3]

    fused, payloads = {}, {}
    for rank, point in enumerate(dense, 1):
        p = point.payload
        cid = str(p["chunk_id"])
        fused[cid] = fused.get(cid, 0) + 1 / (60 + rank)
        payloads[cid] = {"chunk_id": cid, "text": p["text"], "page_number": p["page_number"], "document_id": p["document_id"]}
    for rank, (chunk, _) in enumerate(lexical, 1):
        fused[chunk.id] = fused.get(chunk.id, 0) + 1 / (60 + rank)
        payloads[chunk.id] = {"chunk_id": chunk.id, "text": chunk.text, "page_number": chunk.page_number, "document_id": chunk.document_id}

    output = []
    for cid in sorted(fused, key=fused.get, reverse=True)[:top_k]:
        item = payloads[cid]
        doc = db.get(Document, item["document_id"])
        if doc and doc.workspace_id == workspace_id and doc.status == "indexed":
            item.update({"filename": doc.filename, "score": fused[cid]})
            output.append(item)
    return output

def query_entities(question: str):
    return list(dict.fromkeys(re.findall(r"\b[A-Z][A-Za-z0-9_-]{2,}\b", question)))[:8]
