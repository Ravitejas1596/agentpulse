# 🤖 AgentPulse — My Personal AI Learning Brain

> *Because staying ahead in AI requires more than just bookmarking articles.*

I built AgentPulse out of a personal frustration: the AI ecosystem moves so fast that by the time I finished reading one paper, five more had dropped. I wanted a system that would **hunt down the best AI content for me, teach me about it, quiz me on what I learned, and track my growth over time** — all without me having to manually curate anything.

This is that system. It's my personalized AI learning companion that runs 24/7, surfaces the most relevant content across my focus areas (LangGraph, LangChain, MCP, Agentic AI, LLMs), synthesizes it into digestible notes, and even emails me a newsletter. Then it tests whether I actually learned anything.

---

## 🎯 What It Does

| Feature | Description |
|---------|-------------|
| 📰 **AI Newsletter** | Auto-generates a weekly newsletter from fresh DuckDuckGo news + GitHub repos |
| 📚 **Learn Today** | Pick any topic → AI searches the web → synthesizes a structured study note |
| 📝 **My Notes** | Saves every note to SQLite + Google Drive, searchable anytime |
| 🧠 **Smart Quiz** | Auto-generates MCQ questions from your notes using spaced repetition (SM-2 algorithm) |
| 📊 **Progress Dashboard** | Tracks study sessions, quiz scores, topic streaks, and learning trends |
| 📧 **Email Reports** | Sends you HTML progress reports and newsletters directly to Gmail |

---

## 🏗️ How It Works

```
┌─────────────────────────────────────────────────────────────┐
│                        AgentPulse                           │
│                                                             │
│  ┌──────────────┐    ┌────────────┐    ┌─────────────────┐ │
│  │  DuckDuckGo  │───▶│  Groq LLM  │───▶│  Structured     │ │
│  │  Web Search  │    │ (Llama-3.3)│    │  Study Notes    │ │
│  └──────────────┘    └────────────┘    └────────┬────────┘ │
│                                                 │           │
│  ┌──────────────┐                    ┌──────────▼────────┐ │
│  │  Gmail SMTP  │◀───────────────────│  SQLite Database  │ │
│  │  (Reports +  │                    │  + Google Drive   │ │
│  │  Newsletter) │                    └──────────┬────────┘ │
│  └──────────────┘                               │           │
│                                      ┌──────────▼────────┐ │
│                                      │  Quiz Generator   │ │
│                                      │  (SM-2 Spaced     │ │
│                                      │   Repetition)     │ │
│                                      └───────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

### Tech Stack

| Layer | Technology |
|-------|-----------|
| **LLM** | [Groq](https://groq.com) — Llama-3.3-70B-Versatile (free tier) |
| **Web Search** | [DuckDuckGo Search](https://pypi.org/project/duckduckgo-search/) — no API key needed |
| **Backend API** | FastAPI + Uvicorn |
| **Frontend UI** | Streamlit |
| **Database** | SQLite (local) |
| **Cloud Notes** | Google Drive API (OAuth2) |
| **Email** | Gmail SMTP with App Passwords |
| **Scheduling** | APScheduler (weekly pipeline) |

**Total cost to run: $0/month.** Everything uses free tiers.

---

## 🛠️ How I Built It

### The Problem I Was Solving
I follow AI development closely — LangGraph releases, new MCP tools, Anthropic papers, emerging agentic patterns. But I had no system. I was:
- Bookmarking articles I never re-read
- Taking disconnected notes in random places
- Forgetting what I learned a week ago
- Never testing whether concepts actually stuck

### The Solution
I designed a pipeline around three principles:
1. **Zero friction to learn** — type a topic, get a synthesized note in 15 seconds
2. **Active recall over passive reading** — every note automatically generates quiz questions
3. **Visible progress** — dashboard shows exactly how your knowledge is growing

### Key Design Decisions

**Why Groq?** Llama-3.3-70B on Groq is genuinely good at synthesizing technical content, and it's free. The response times are fast enough that the "search → synthesize" loop feels instant.

**Why DuckDuckGo?** No API key, no rate limits for personal use, and it consistently surfaces recent content. For a personal tool, it's perfect.

**Why SQLite + Drive?** SQLite is zero-ops — the database lives next to the code. Google Drive sync means my notes are searchable from anywhere, not locked in a local file.

**Why SM-2?** The SuperMemo SM-2 algorithm is proven for spaced repetition. It schedules review questions exactly when you're about to forget something — that's when recall is most valuable for long-term memory.

---

## 🚀 Setup & Running

### Prerequisites
- Python 3.11+
- [Groq API Key](https://console.groq.com) (free)
- Gmail App Password (for email reports)

### 1. Clone & Install
```bash
git clone https://github.com/YOUR_USERNAME/agentpulse.git
cd agentpulse
pip install -e .
```

### 2. Configure Environment
```bash
cp .env.example .env
# Edit .env with your keys:
# GROQ_API_KEY=your_groq_key
# GMAIL_ADDRESS=you@gmail.com
# GMAIL_APP_PASSWORD=your_16_char_app_password
```

### 3. Initialize Database
```bash
python -c "from db.database import init_db; init_db()"
```

### 4. Run the App
```bash
# Terminal 1 — API backend
uvicorn api.main:app --reload --port 8000

# Terminal 2 — Streamlit UI
streamlit run ui/app.py --server.port 8501
```

Open **http://localhost:8501** and start learning.

---

## 📖 Using AgentPulse

### Learn Today
1. Go to **📚 Learn Today** in the sidebar
2. Click any topic chip (e.g., "LangGraph state management") or type your own
3. Hit **Search & Summarize** — the agent fetches 10+ web sources and synthesizes a structured note
4. Your note auto-saves to SQLite (and Google Drive if configured)
5. **3 quiz questions are immediately generated** from your note

### Quiz Yourself
- Go to **🧠 Quiz** — all due questions appear automatically
- Answer each question, get instant feedback + explanation
- SM-2 schedules your next review based on how well you answered

### Newsletter Pipeline
- Click **▶ Run Newsletter Pipeline** in the sidebar
- AgentPulse fetches 30+ fresh AI articles from DuckDuckGo
- Groq writes a full editorial newsletter with Signal, Tools, Deep Dive, and Learn Next sections
- Newsletter is saved + emailed to your subscribers

### Progress Dashboard
- **📊 Dashboard** shows your study activity, quiz score trends, top topics, and upcoming reviews
- Hit **Send Report Now** to email yourself a full HTML progress report

---

## 📁 Project Structure

```
AgentPulse/
├── agents/
│   ├── pipeline.py        # Newsletter pipeline (DDG + Groq)
│   ├── learn_today.py     # On-demand learning agent
│   ├── quiz_from_notes.py # Quiz question generator
│   └── discovery.py       # Content discovery
├── api/
│   ├── main.py            # FastAPI app + all endpoints
│   └── drive_service.py   # Google Drive sync
├── db/
│   ├── database.py        # SQLite helpers
│   └── schema.sql         # DB schema
├── ui/
│   └── app.py             # Streamlit UI (6 pages)
├── mcp_servers/           # MCP tool servers
└── .env.example           # Environment variable template
```

---

## ⚙️ Google Drive Setup (Optional)

Notes can be synced to your Google Drive as proper Google Docs:

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a project → Enable **Google Drive API**
3. Create **OAuth 2.0 credentials** (Desktop app) → Download `credentials.json`
4. Place `credentials.json` in the project root
5. Add your email as a **Test User** in OAuth consent screen
6. Run `python -m agents.learn_today "test"` → authorize in browser
7. All future notes sync automatically 📄

---

## 🗺️ What I'm Learning With This

My current focus areas (configured in the Topics of Interest tab):
- **Agentic AI patterns** — how autonomous systems make decisions
- **LangGraph** — state machines for LLM workflows
- **MCP (Model Context Protocol)** — the emerging standard for AI tool access
- **RAG & vector databases** — retrieval-augmented generation at scale
- **LLM fine-tuning** — LoRA, QLoRA, and custom training

---

## 📄 License

MIT — use it, fork it, make it your own.

---

*Built for personal learning. Not a product. Just a developer who wanted to stay sharp.*
