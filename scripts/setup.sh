#!/bin/bash
# Setup script for Algerian RAG Bot

set -e

echo "🚀 إعداد بيئة Algerian RAG Bot"

# Check Python version
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "✅ Python version: $python_version"

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "📦 إنشاء البيئة الافتراضية..."
    python3 -m venv venv
fi

# Activate
source venv/bin/activate

# Upgrade pip
pip install --upgrade pip

# Install package in editable mode
echo "📥 تثبيت المتطلبات..."
pip install -e .

# Install dev dependencies
pip install -e ".[dev]"

# Create directories
echo "📁 إنشاء المجلدات..."
mkdir -p data/raw data/processed data/vector_store
mkdir -p logs

# Copy environment file
if [ ! -f ".env" ]; then
    echo "⚙️ إنشاء ملف .env..."
    cp .env.example .env
    echo "⚠️ يرجى تعديل ملف .env بمعلوماتك"
fi

echo ""
echo "✅ تم الإعداد بنجاح!"
echo ""
echo "الخطوات التالية:"
echo "1. عدل ملف .env وأضف TELEGRAM_TOKEN"
echo "2. ضع ملفات PDF في data/raw/"
echo "3. شغل: python scripts/ingest.py"
echo "4. شغل: python -m algerian_rag_bot"