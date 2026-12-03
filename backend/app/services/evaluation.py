"""Reproducible evaluation runner. Retrieval metrics are deterministic; judged metrics are explicitly marked unavailable until configured."""
import math, time, json
from datetime import datetime, timezone
from sqlalchemy import select
from app.models.entities import GoldenCase, EvaluationResult, EvaluationRun, Document
from app.services.retrieval import retrieve
from app.services.generation import generate_answer
from app.services.graph_store import graph_search
from app.services.retrieval import query_entities

def _rank_metrics(retrieved, expected, k):
    relevant = set(expected or [])
    ids = [str(x.get("chunk_id")) for x in retrieved[:k]]
    hits = [1 if x in relevant else 0 for x in ids]
    precision = sum(hits) / max(len(ids), 1)
    recall = sum(hits) / max(len(relevant), 1) if relevant else None
    rr = next((1 / i for i, hit in enumerate(hits, 1) if hit), 0.0)
    dcg = sum(hit / math.log2(i + 1) for i, hit in enumerate(hits, 1))
    ideal = sum(1 / math.log2(i + 1) for i in range(1, min(len(relevant), k) + 1))
    return {"precision_at_k": precision, "recall_at_k": recall, "mrr_at_k": rr,
            "ndcg_at_k": dcg / ideal if ideal else None}

def run_evaluation(db, run):
    run.status = "running"; run.started_at = datetime.now(timezone.utc); db.commit()
    cases = db.scalars(select(GoldenCase).where(GoldenCase.dataset_id == run.dataset_id)).all()
    selected_document_ids = json.loads(run.document_ids_json or "[]") or None
    scores = {mode: {"n": 0, "precision": [], "recall": [], "mrr": [], "ndcg": [], "latency_ms": []}
              for mode in ("vector", "graph", "hybrid")}
    try:
        for case in cases:
            if run.status == "cancelled": return
            for mode in ("vector", "graph", "hybrid"):
                started = time.perf_counter()
                if mode == "graph":
                    claims = graph_search(run.workspace_id, query_entities(case.question), limit=run.top_k, document_ids=selected_document_ids)
                    retrieved = [{"chunk_id": c.get("chunk_id"), "document_id": c.get("document_id"),
                                  "text": f"{c.get('subject')} {c.get('predicate')} {c.get('object')}",
                                  "page_number": 1, "filename": "Graph evidence"} for c in claims]
                else:
                    retrieved = retrieve(db, run.workspace_id, case.question, run.top_k, mode=mode,
                                        document_ids=selected_document_ids)
                elapsed = (time.perf_counter() - started) * 1000
                expected = json.loads(case.reference_chunk_ids_json or "[]")
                metrics = _rank_metrics(retrieved, expected, run.top_k)
                row = EvaluationResult(run_id=run.id, case_id=case.id, retrieval_mode=mode,
                    retrieved_chunk_ids=[str(x.get("chunk_id")) for x in retrieved],
                    evidence_json=json.dumps(retrieved, default=str), metrics_json=json.dumps(metrics),
                    latency_ms=elapsed)
                db.add(row); bucket = scores[mode]; bucket["n"] += 1; bucket["latency_ms"].append(elapsed)
                for key, target in (("precision_at_k","precision"),("recall_at_k","recall"),("mrr_at_k","mrr"),("ndcg_at_k","ndcg")):
                    if metrics[key] is not None: bucket[target].append(metrics[key])
            db.commit()
        summary = {}
        for mode, b in scores.items():
            summary[mode] = {"sample_count": b["n"], "precision_at_k": _mean(b["precision"]),
                "recall_at_k": _mean(b["recall"]), "mrr_at_k": _mean(b["mrr"]),
                "ndcg_at_k": _mean(b["ndcg"]), "mean_latency_ms": _mean(b["latency_ms"]),
                "ragas_judged_metrics": "not_configured"}
        run.summary_json = json.dumps(summary); run.status = "completed"
    except Exception as exc:
        run.status = "failed"; run.error = str(exc)[:2000]
    finally:
        run.finished_at = datetime.now(timezone.utc); db.commit()

def _mean(values):
    return sum(values) / len(values) if values else None
