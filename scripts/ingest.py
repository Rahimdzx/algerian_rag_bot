#!/usr/bin/env python3
"""Ingest documents into vector database - Windows Compatible."""

import sys
from pathlib import Path

# Add src to path (Windows compatible)
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

# استيراداتنا
from algerian_rag_bot.config import get_settings
from algerian_rag_bot.ingestion.ocr import PDFProcessor
from algerian_rag_bot.ingestion.chunker import LegalTextChunker
from algerian_rag_bot.ingestion.scraper import manual_download_instructions

settings = get_settings()


def main():
    """Main ingestion pipeline for Windows."""
    print("🚀 بدء معالجة الوثائق القانونية (وضع Windows)")
    print("=" * 50)
    
    # Step 1: Check PDFs
    raw_dir = Path("data/raw")
    raw_dir.mkdir(parents=True, exist_ok=True)
    
    pdfs = list(raw_dir.glob("*.pdf"))
    
    if not pdfs:
        print("\n⚠️ لا توجد ملفات PDF in data/raw/")
        print("ضع ملفات PDF يدوياً في المجلد")
        manual_download_instructions()
        return
    
    print(f"\n✅ وجدت {len(pdfs)} ملف PDF")
    
    # Step 2: Process PDFs
    processor = PDFProcessor()
    chunker = LegalTextChunker(
        chunk_size=512,
        chunk_overlap=50
    )
    
    all_chunks = []
    
    for pdf_path in pdfs:
        print(f"\n📄 معالجة: {pdf_path.name}")
        
        try:
            # Extract text
            text = processor.process_pdf(pdf_path)
            
            # Chunk
            law_id = pdf_path.stem
            chunks = chunker.chunk_document(text, law_id, law_id)
            all_chunks.extend(chunks)
            
            print(f"   تم استخراج {len(chunks)} جزء")
        except Exception as e:
            print(f"   ❌ خطأ في {pdf_path.name}: {e}")
    
    if not all_chunks:
        print("\n❌ لم يتم استخراج أي أجزاء!")
        return
    
    print(f"\n📊 المجموع: {len(all_chunks)} جزء")
    
    # Step 3: Initialize ChromaDB (بدون Docker، محلي 100%)
    print("\n🔧 تهيئة قاعدة البيانات المتجهة (ChromaDB)...")
    
    # إنشاء مجلد للبيانات
    chroma_dir = Path("data/chroma_db")
    chroma_dir.mkdir(parents=True, exist_ok=True)
    
    # تهيئة Chroma
    client = chromadb.Client(Settings(
        chroma_db_impl="duckdb+parquet",
        persist_directory=str(chroma_dir)
    ))
    
    # حذف المجموعة القديمة إذا وجدت
    try:
        client.delete_collection("algerian_laws")
        print("🗑️ تم حذف المجموعة القديمة")
    except:
        pass
    
    # إنشاء مجموعة جديدة
    collection = client.create_collection(
        name="algerian_laws",
        metadata={"hnsw:space": "cosine"}
    )
    print("✅ تم إنشاء المجموعة الجديدة")
    
    # Step 4: Load embedding model
    print("\n🧠 تحميل نموذج التضمين (قد يستغرق دقيقة)...")
    model = SentenceTransformer('BAAI/bge-m3')
    
    # Step 5: Generate embeddings and save
    print("\n💾 حفظ الوثائق...")
    
    for i, chunk in enumerate(all_chunks):
        # Generate embedding
        embedding = model.encode(chunk.content).tolist()
        
        # Add to collection
        collection.add(
            ids=[str(i)],
            embeddings=[embedding],
            documents=[chunk.content],
            metadatas=[{
                "law_reference": chunk.law_name,
                "article": chunk.article_numbers[0] if chunk.article_numbers else "",
                "page": chunk.page_number,
                "articles": ", ".join(chunk.article_numbers),
                "chunk_index": chunk.chunk_index
            }]
        )
        
        if (i + 1) % 5 == 0:
            print(f"   تم معالجة {i+1}/{len(all_chunks)}...")
    
    # Persist
    client.persist()
    
    print("\n" + "=" * 50)
    print("✅ تم الانتهاء بنجاح!")
    print(f"   المجموعة: algerian_laws")
    print(f"   الوثائق: {len(all_chunks)}")
    print(f"   الموقع: {chroma_dir.absolute()}")
    print("=" * 50)


if __name__ == "__main__":
    main()