from app.models.entities import Document, Chunk
from app.services.parser import parse_pdf
from app.services.chunker import chunk_pages
from app.services.vector_store import upsert_chunks
from app.services.graph_store import extract_claims, store_claims

def process_document(db, document_id: str):
    doc = db.get(Document, document_id)
    if not doc:
        return
    try:
        doc.status = "processing"
        doc.error = None
        db.commit()
        pieces = chunk_pages(parse_pdf(doc.file_path))
        created = []
        for piece in pieces:
            chunk = Chunk(document_id=doc.id, workspace_id=doc.workspace_id,
                          text=piece["text"], page_number=piece["page_number"])
            db.add(chunk)
            db.flush()
            created.append({"id": chunk.id, **piece})
        db.commit()
        upsert_chunks(doc.workspace_id, doc.id, created)
        for item in created:
            store_claims(doc.workspace_id, doc.id, item["id"], extract_claims(item["text"]))
        doc.status = "indexed"
        db.commit()
    except Exception as exc:
        db.rollback()
        doc = db.get(Document, document_id)
        if doc:
            doc.status = "failed"
            doc.error = str(exc)[:2000]
            db.commit()
