#!/usr/bin/env bash
# AgentPulse — Quick Start Script
set -e

echo "🤖 AgentPulse — Quick Start"
echo "============================"

# 1. Check .env
if [ ! -f .env ]; then
    echo "📄 Creating .env from .env.example..."
    cp .env.example .env
    echo "⚠️  Please edit .env and add your GROQ_API_KEY before running the pipeline."
fi

# 2. Create virtual environment if not exists
if [ ! -d .venv ]; then
    echo "🐍 Creating virtual environment..."
    python3 -m venv .venv
fi

# 3. Activate venv
source .venv/bin/activate

# 4. Install dependencies
echo "📦 Installing dependencies..."
pip install -q -e ".[dev]"

# 5. Initialize database
echo "🗄️  Initializing database..."
python -c "from db.database import init_db; init_db()"

echo ""
echo "✅ Setup complete!"
echo ""
echo "Run commands:"
echo "  Pipeline:  python -m agents.graph"
echo "  API:       uvicorn api.main:app --reload --port 8000"
echo "  UI:        streamlit run ui/app.py --server.port 8501"
echo "  Tests:     python -m pytest tests/ -v"
echo "  Docker:    docker-compose up --build"
echo ""
echo "Open: http://localhost:8501"
