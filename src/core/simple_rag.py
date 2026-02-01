"""Simple RAG using ChromaDB (no external server needed)."""

import asyncio
from pathlib import Path
from typing import List, Dict, Any

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

from algerian_rag_bot.config import get_settings

settings = get_settings()

# Initialize Chroma
chroma_client = chromadb.Client(Settings(
    chroma_db_impl="duckdb+parquet",
    persist_directory=str(settings.DATA_DIR / "chroma_db")
))

# Embedding model
embedding_model = SentenceTransformer(settings.EMBEDDING_MODEL)

def add_documents(chunks: List[Dict]):
    """Add documents to ChromaDB."""
    collection = chroma_client.get_or_create_collection(name="algerian_laws")
    
    for i, chunk in enumerate(chunks):
        embedding = embedding_model.encode(chunk['content']).tolist()
        collection.add(
            ids=[str(i)],
            embeddings=[embedding],
            documents=[chunk['content']],
            metadatas=[{
                "law_reference": chunk['law_reference'],
                "article": chunk.get('article', '')
            }]
        )
    print(f"✅ تم إضافة {len(chunks)} وثيقة")

def query(question: str, n_results: int = 3) -> Dict:
    """Query the database."""
    collection = chroma_client.get_or_create_collection(name="algerian_laws")
    
    query_embedding = embedding_model.encode(question).tolist()
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results
    )
    
    # Format results
    sources = []
    for i in range(len(results['ids'][0])):
        sources.append({
            'content': results['documents'][0][i],
            'law_reference': results['metadatas'][0][i]['law_reference'],
            'score': results['distances'][0][i] if results['distances'] else 0.9
        })
    
    return {
        'results': sources,
        'answer': f"وجدت {len(sources)} نتيجة"
    }