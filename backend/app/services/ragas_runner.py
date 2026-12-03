"""RAGAS v0.4 metrics using the configured Groq judge and the same FastEmbed model."""
import asyncio
from functools import lru_cache
from openai import AsyncOpenAI
from fastembed import TextEmbedding
from app.core.config import settings

@lru_cache
def _client():
    return AsyncOpenAI(api_key=settings.groq_api_key,base_url="https://api.groq.com/openai/v1")

@lru_cache
def _llm():
    from ragas.llms import llm_factory
    return llm_factory(settings.groq_model,provider="openai",client=_client())

@lru_cache
def _embeddings():
    from ragas.embeddings.base import BaseRagasEmbeddings
    class LocalFastEmbed(BaseRagasEmbeddings):
        def __init__(self):
            super().__init__()
            self.model=TextEmbedding(model_name=settings.embedding_model)
        def embed_query(self,text):
            return list(next(self.model.embed([text])))
        def embed_documents(self,texts):
            return [list(vector) for vector in self.model.embed(texts)]
        async def aembed_query(self,text):
            return self.embed_query(text)
        async def aembed_documents(self,texts):
            return self.embed_documents(texts)
    return LocalFastEmbed()

async def _score_one(metric,kwargs):
    result=await metric.ascore(**kwargs)
    return float(result.value)

def score_ragas(question:str,answer:str,contexts:list[str],reference:str)->dict:
    """Return actual scores; failed/inapplicable metrics remain null with an explanation."""
    from ragas.metrics.collections import (Faithfulness,AnswerRelevancy,ContextPrecision,
        ContextRecall,AnswerCorrectness,NoiseSensitivity)
    llm=_llm()
    metrics={
        "faithfulness":(Faithfulness(llm=llm),{"user_input":question,"response":answer,"retrieved_contexts":contexts}),
        "answer_relevancy":(AnswerRelevancy(llm=llm,embeddings=_embeddings()),{"user_input":question,"response":answer}),
    }
    if reference.strip():
        metrics.update({
          "context_precision":(ContextPrecision(llm=llm),{"user_input":question,"reference":reference,"retrieved_contexts":contexts}),
          "context_recall":(ContextRecall(llm=llm),{"user_input":question,"reference":reference,"retrieved_contexts":contexts}),
          "answer_correctness":(AnswerCorrectness(llm=llm,embeddings=_embeddings()),{"user_input":question,"response":answer,"reference":reference}),
          "noise_sensitivity":(NoiseSensitivity(llm=llm),{"user_input":question,"response":answer,"reference":reference,"retrieved_contexts":contexts}),
        })
    result={}
    for name,(metric,kwargs) in metrics.items():
        try: result[name]={"score":asyncio.run(_score_one(metric,kwargs)),"status":"scored"}
        except Exception as exc: result[name]={"score":None,"status":"error","reason":str(exc)[:500]}
    for name in ("context_precision","context_recall","answer_correctness","noise_sensitivity"):
        if name not in result: result[name]={"score":None,"status":"not_applicable","reason":"Golden case has no reference answer"}
    return result
