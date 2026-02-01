"""Main RAG Engine."""

import asyncio
import hashlib
import time
from dataclasses import dataclass
from typing import List, Dict, Any, Optional

import numpy as np
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

from algerian_rag_bot.config import get_settings
from algerian_rag_bot.utils.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()


@dataclass
class SearchResult:
    """Search result from vector DB."""
    content: str
    score: float
    metadata: Dict[str, Any]
    law_reference: str


class RAGEngine:
    """Retrieval-Augmented Generation Engine."""
    
    def __init__(self):
        self.settings = get_settings()
        
        # Lazy loading
        self._embedding_model: Optional[SentenceTransformer] = None
        self._qdrant_client: Optional[QdrantClient] = None
    
    @property
    def embedding_model(self) -> SentenceTransformer:
        """Lazy load embedding model."""
        if self._embedding_model is None:
            logger.info(f"Loading embedding model: {self.settings.EMBEDDING_MODEL}")
            self._embedding_model = SentenceTransformer(
                self.settings.EMBEDDING_MODEL,
                device='cuda' if self._check_cuda() else 'cpu'
            )
        return self._embedding_model
    
    @property
    def qdrant(self) -> QdrantClient:
        """Lazy load Qdrant client."""
        if self._qdrant_client is None:
            self._qdrant_client = QdrantClient(
                host=self.settings.QDRANT_HOST,
                port=self.settings.QDRANT_PORT
            )
        return self._qdrant_client
    
    def _check_cuda(self) -> bool:
        """Check if CUDA is available."""
        try:
            import torch
            return torch.cuda.is_available()
        except ImportError:
            return False
    
    async def embed_query(self, query: str) -> List[float]:
        """Embed query text."""
        embedding = await asyncio.to_thread(
            self.embedding_model.encode,
            query,
            convert_to_numpy=True,
            normalize_embeddings=True
        )
        return embedding.tolist()
    
    async def search(
        self,
        query: str,
        top_k: Optional[int] = None,
        score_threshold: Optional[float] = None
    ) -> List[SearchResult]:
        """Search vector database."""
        start_time = time.time()
        
        # Generate embedding
        query_vector = await self.embed_query(query)
        
        # Search Qdrant
        results = await asyncio.to_thread(
            self.qdrant.search,
            collection_name=self.settings.QDRANT_COLLECTION,
            query_vector=query_vector,
            limit=top_k or self.settings.TOP_K_RETRIEVAL,
            score_threshold=score_threshold or self.settings.MIN_CONFIDENCE_SCORE,
            with_payload=True
        )
        
        # Format results
        search_results = []
        for hit in results:
            search_results.append(SearchResult(
                content=hit.payload.get("content", ""),
                score=hit.score,
                metadata=hit.payload.get("metadata", {}),
                law_reference=hit.payload.get("law_reference", "غير محدد")
            ))
        
        logger.info(f"Search completed in {time.time() - start_time:.2f}s, found {len(results)} results")
        return search_results
    
    async def generate_answer(
        self,
        query: str,
        contexts: List[SearchResult]
    ) -> Dict[str, Any]:
        """Generate answer from contexts."""
        if not contexts:
            return {
                "answer": "عذراً، لم أجد معلومات متعلقة بسؤالك في قوانين الوظيفة العمومية المتوفرة حالياً.",
                "sources": [],
                "confidence": 0.0
            }
        
        # Build context string
        context_str = "\n\n".join([
            f"[المصدر {i+1}: {ctx.law_reference}]\n{ctx.content}"
            for i, ctx in enumerate(contexts[:3])  # Top 3 only
        ])
        
        # Build prompt (for local LLM)
        prompt = f"""أنت مساعد قانوني متخصص في قوانين الوظيفة العمومية الجزائرية.
        استخدم المعلومات التالية للإجابة على السؤال بدقة واختصار.
        إذا لم تكن المعلومات كافية، قل ذلك بوضوح.
        
        السياق:
        {context_str}
        
        السؤال: {query}
        
        الإجابة (باللغة العربية الفصحى، مع ذكر المادة والقانون):
        """
        
        # Call LLM (simplified - implement based on your setup)
        answer = await self._call_llm(prompt)
        
        # Calculate confidence
        avg_score = np.mean([ctx.score for ctx in contexts]) if contexts else 0
        
        return {
            "answer": answer,
            "sources": [
                {
                    "law": ctx.law_reference,
                    "article": ctx.metadata.get("article", ""),
                    "score": round(ctx.score, 3)
                }
                for ctx in contexts[:3]
            ],
            "confidence": round(avg_score, 3)
        }
    
    async def _call_llm(self, prompt: str) -> str:
        """Call LLM (local or API)."""
        if self.settings.USE_LOCAL_LLM:
            return await self._call_local_llm(prompt)
        else:
            return await self._call_openai(prompt)
    
    async def _call_local_llm(self, prompt: str) -> str:
        """Call Ollama local LLM."""
        import httpx
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.post(
                    f"{self.settings.LOCAL_LLM_URL}/api/generate",
                    json={
                        "model": "mistral",
                        "prompt": prompt,
                        "stream": False,
                        "options": {
                            "temperature": 0.3,
                            "num_predict": 500
                        }
                    }
                )
                return response.json().get("response", "")
            except Exception as e:
                logger.error(f"Local LLM error: {e}")
                return "عذراً، حدث خطأ في معالجة السؤال. يرجى المحاولة لاحقاً."
    
    async def _call_openai(self, prompt: str) -> str:
        """Call OpenAI API."""
        from openai import AsyncOpenAI
        
        client = AsyncOpenAI(api_key=self.settings.OPENAI_API_KEY)
        
        try:
            response = await client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "أنت مساعد قانوني متخصص في القوانين الجزائرية."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=500
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"OpenAI error: {e}")
            return "عذراً، حدث خطأ في الاتصال بالخدمة."
    
    async def query(self, question: str) -> Dict[str, Any]:
        """Main entry point: retrieve and generate."""
        start_time = time.time()
        
        # Retrieve
        contexts = await self.search(question)
        
        # Generate
        result = await self.generate_answer(question, contexts)
        result["processing_time"] = round(time.time() - start_time, 2)
        
        return result


# Singleton instance
rag_engine = RAGEngine()