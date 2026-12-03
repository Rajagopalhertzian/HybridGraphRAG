import json
from neo4j import GraphDatabase
from groq import Groq
from app.core.config import settings

def extract_claims(text: str) -> list[dict]:
    if not settings.groq_api_key:
        return []
    client = Groq(api_key=settings.groq_api_key)
    prompt = (
        'Extract explicit factual relationships. Return JSON only: '
        '{"claims":[{"subject":"...","predicate":"...","object":"..."}]}. '
        'Use short names and uppercase snake-case predicates. Do not infer. Text:\n' + text[:10000]
    )
    response = client.chat.completions.create(
        model=settings.groq_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        response_format={"type": "json_object"}
    )
    data = json.loads(response.choices[0].message.content or "{}")
    return data.get("claims", [])[:40]

def store_claims(workspace_id: str, document_id: str, chunk_id: str, claims: list[dict]):
    if not claims:
        return 0, 0
    entity_names = set()
    relation_count = 0
    driver = GraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_username, settings.neo4j_password))
    try:
        with driver.session() as session:
            for claim in claims:
                subject = str(claim.get("subject", "")).strip()
                predicate = str(claim.get("predicate", "RELATED_TO")).upper()
                obj = str(claim.get("object", "")).strip()
                if not subject or not obj:
                    continue
                entity_names.update((subject, obj)); relation_count += 1
                session.run(
                    'MERGE (s:Entity {workspace_id:$ws, canonical_name:$subject}) '
                    'MERGE (o:Entity {workspace_id:$ws, canonical_name:$object}) '
                    'MERGE (c:Claim {workspace_id:$ws, document_id:$doc, chunk_id:$chunk, '
                    'subject:$subject, predicate:$predicate, object:$object}) '
                    'MERGE (s)-[:SUBJECT_OF]->(c) MERGE (c)-[:OBJECT_OF]->(o)',
                    ws=workspace_id, doc=document_id, chunk=chunk_id,
                    subject=subject, predicate=predicate, object=obj
                )
    finally:
        driver.close()
    return len(entity_names), relation_count

def graph_search(workspace_id: str, entity_names: list[str], limit: int = 20, document_ids: list[str] | None = None):

    driver = GraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_username, settings.neo4j_password))
    try:
        with driver.session() as session:
            result = session.run(
                'MATCH (e:Entity {workspace_id:$ws})-[:SUBJECT_OF|OBJECT_OF]-(c:Claim) '
                'WHERE ($names IS NULL OR any(term IN $names WHERE toLower(e.canonical_name) CONTAINS term)) AND ($doc_ids IS NULL OR c.document_id IN $doc_ids) '
                'RETURN DISTINCT c.subject AS subject, c.predicate AS predicate, c.object AS object, '
                'c.document_id AS document_id, c.chunk_id AS chunk_id LIMIT $limit',
                ws=workspace_id, names=[n.lower() for n in entity_names] if entity_names else None, limit=limit, doc_ids=document_ids
            )
            return [dict(row) for row in result]
    finally:
        driver.close()

def delete_document_claims(document_id: str):
    driver = GraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_username, settings.neo4j_password))
    try:
        with driver.session() as session:
            session.run('MATCH (c:Claim {document_id:$id}) DETACH DELETE c', id=document_id)
            session.run('MATCH (e:Entity) WHERE NOT (e)-[:SUBJECT_OF|OBJECT_OF]-() DETACH DELETE e')
    finally:
        driver.close()
