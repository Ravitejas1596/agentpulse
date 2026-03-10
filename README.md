# 🤖 AgentPulse — Personal AI Learning Brain

> *Because staying ahead in AI requires more than just bookmarking articles.*

![Python](https://img.shields.io/badge/Python-3.11+-blue?style=flat-square&logo=python)
![Groq](https://img.shields.io/badge/LLM-Groq%20Llama%203.3-purple?style=flat-square)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?style=flat-square&logo=fastapi)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-red?style=flat-square&logo=streamlit)
![SQLite](https://img.shields.io/badge/DB-SQLite-003B57?style=flat-square&logo=sqlite)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=flat-square&logo=docker)
![Cost](https://img.shields.io/badge/Cost-$0%2Fmonth-brightgreen?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)

[![Live Demo](https://img.shields.io/badge/🚀%20Live%20Demo-Open%20AgentPulse-red?style=for-the-badge)](https://agentpulse-personalai.streamlit.app)

---

## 💡 Why I Built This

The AI ecosystem moves faster than any human can keep up with manually.

I was trying. I was bookmarking articles I never re-read, taking
disconnected notes in random apps, following 50 newsletters I'd
batch-delete on Sundays. A week after reading something, it was gone.
Two weeks later, I'd stumble across the same concept and realize I
had zero retention.

The problem wasn't the content. The problem was the system — or rather,
the complete absence of one.

I wanted something that would:
- **Hunt down** the best AI content for me automatically
- **Synthesize** it into structured study notes, not raw links
- **Test me** on what I actually learned, not what I skimmed
- **Track my progress** so I could see knowledge growing over time
- **Email me** so I'd actually engage with it

So I built it. AgentPulse is my personal AI learning companion —
a pipeline that runs 24/7, surfaces the most relevant content across
my focus areas (LangGraph, LangChain, MCP, Agentic AI, LLMs),
turns it into digestible notes, quizzes me using spaced repetition,
and emails me a weekly newsletter. All at zero cost.

---

## ✨ What It Does

| Feature | Description |
|---|---|
| 📰 **AI Newsletter** | Auto-generates a weekly editorial from fresh DuckDuckGo news + GitHub repos |
| 📚 **Learn Today** | Pick any topic → AI searches the web → synthesizes a structured study note in 15s |
| 📝 **My Notes** | Every note saved to SQLite + Google Drive, searchable anytime |
| 🧠 **Smart Quiz** | Auto-generates MCQ questions from your notes using SM-2 spaced repetition |
| 📊 **Progress Dashboard** | Study sessions, quiz scores, topic streaks, learning trends |
| 📧 **Email Reports** | HTML progress reports + newsletters sent directly to Gmail |

---

## 🏗️ How It Works
```
Topic or keyword
       │
       ▼
┌──────────────────────────────────────────────────┐
│                  AgentPulse                       │
│                                                   │
│  ┌─────────────┐   ┌──────────────┐              │
│  │ DuckDuckGo  │──▶│  Groq LLM   │              │
│  │ Web Search  │   │ Llama 3.3   │              │
│  │ (30+ sources│   │ 70B          │              │
│  │  no API key)│   └──────┬───────┘              │
│  └─────────────┘          │                      │
│                            ▼                      │
│                   ┌─────────────────┐             │
│                   │ Structured Note │             │
│                   │ + 3 Quiz Qs     │             │
│                   └────────┬────────┘             │
│                            │                      │
│              ┌─────────────┼──────────────┐       │
│              ▼             ▼              ▼       │
│        ┌──────────┐ ┌──────────┐ ┌────────────┐  │
│        │  SQLite  │ │  Google  │ │   SM-2     │  │
│        │  Local   │ │  Drive   │ │  Spaced    │  │
│        │  DB      │ │  Sync    │ │  Repetition│  │
│        └──────────┘ └──────────┘ └─────┬──────┘  │
│                                         │         │
│                            ┌────────────▼──────┐  │
│                            │   Gmail SMTP      │  │
│                            │   Weekly digest   │  │
│                            │   + HTML report   │  │
│                            └───────────────────┘  │
└──────────────────────────────────────────────────┘
```

### The 3 Principles Behind The Design

**1. Zero friction to learn** — type a topic, get a synthesized
note in 15 seconds. No tab-switching, no copy-pasting, no manual
summarization. The agent does it.

**2. Active recall over passive reading** — every note automatically
generates 3 quiz questions the moment it's saved. You're tested on
what you just learned before you forget it.

**3. Visible progress** — the dashboard shows exactly how your
knowledge is growing. Streaks, scores, topics covered. Learning
becomes measurable.

---

## 🛠️ Tech Stack

| Layer | Technology | Why |
|---|---|---|
| **LLM** | Groq — Llama 3.3 70B | Free, fast, genuinely good at technical synthesis |
| **Web Search** | DuckDuckGo Search | No API key, no rate limits, surfaces recent content |
| **Backend API** | FastAPI + Uvicorn | Clean REST endpoints for all agent operations |
| **Frontend UI** | Streamlit | 6-page app, fast to build and use |
| **Database** | SQLite | Zero-ops, lives next to the code |
| **Cloud Notes** | Google Drive API (OAuth2) | Notes accessible from anywhere, not locked locally |
| **Email** | Gmail SMTP + App Passwords | Direct HTML reports + newsletter delivery |
| **Scheduling** | APScheduler | Weekly newsletter pipeline runs automatically |
| **Containerization** | Docker + docker-compose | Reproducible single-command deployment |

**Total monthly cost: $0.** Every component uses a free tier.

---

## 🧠 The SM-2 Spaced Repetition System

AgentPulse uses the **SuperMemo SM-2 algorithm** to schedule quiz
reviews — the same algorithm behind Anki, the most widely used
flashcard app in the world.
```
You answer a quiz question
          │
          ▼
   How well did you do?

   Score 0-2 (forgot)  → Review again tomorrow
   Score 3   (hard)    → Review in 3 days
   Score 4   (good)    → Review in 6 days
   Score 5   (easy)    → Interval grows with each success
```

The algorithm schedules the next review at the exact point when
you're about to forget — which is when recall practice has the
highest impact on long-term memory. Passive re-reading doesn't do
this. SM-2 does.

---

## 📰 The Newsletter Pipeline

Every week AgentPulse auto-generates a full editorial newsletter:
```
Step 1 → DuckDuckGo fetches 30+ fresh AI articles
Step 2 → GitHub trending repos scanned for AI tools
Step 3 → Groq synthesizes into 4 editorial sections:

  📡 Signal       — the most important development this week
  🛠️ Tools        — new frameworks, repos, releases worth trying
  🔬 Deep Dive    — one concept explained properly
  📚 Learn Next   — what to study based on this week's trends

Step 4 → Saved to DB + emailed to subscribers
```

---

## 🚀 Getting Started

### Prerequisites
- Python 3.11+
- Groq API key (free) → [console.groq.com](https://console.groq.com)
- Gmail App Password (for email reports)

### Installation
```bash
# 1. Clone the repository
git clone https://github.com/Ravitejas1596/agentpulse.git
cd agentpulse

# 2. Install dependencies
pip install -e .

# 3. Set up environment variables
cp .env.example .env
# Edit .env:
# GROQ_API_KEY=your_groq_key
# GMAIL_ADDRESS=you@gmail.com
# GMAIL_APP_PASSWORD=your_16_char_app_password

# 4. Initialize database
python -c "from db.database import init_db; init_db()"
```

### Run the App
```bash
# Terminal 1 — API backend
uvicorn api.main:app --reload --port 8000

# Terminal 2 — Streamlit UI
streamlit run ui/app.py --server.port 8501
```

Open [http://localhost:8501](http://localhost:8501) 🚀

### Run with Docker
```bash
docker-compose up --build
```

---

## 📖 Using AgentPulse

### 📚 Learn Today
1. Click any topic chip or type your own topic
2. Hit **Search & Summarize**
3. Agent fetches 10+ sources → synthesizes a structured note
4. Note auto-saves to SQLite (+ Google Drive if configured)
5. 3 quiz questions generated immediately from the note

### 🧠 Quiz Yourself
- All due questions appear automatically based on SM-2 schedule
- Answer → get instant feedback + explanation
- SM-2 updates your next review date based on performance

### 📰 Weekly Newsletter
- Click **▶ Run Newsletter Pipeline**
- AgentPulse fetches 30+ fresh AI articles + GitHub repos
- Groq writes a full editorial newsletter
- Saved to DB + emailed automatically

### 📊 Progress Dashboard
- Study activity heatmap, quiz score trends, topic streaks
- Hit **Send Report Now** → full HTML report to your inbox

---

## ⚙️ Google Drive Setup (Optional)

Sync notes to Google Drive as proper Google Docs:
```
1. console.cloud.google.com → New Project
2. Enable Google Drive API
3. OAuth 2.0 credentials → Desktop App → Download credentials.json
4. Place credentials.json in project root
5. Add your email as a Test User in OAuth consent screen
6. python -m agents.learn_today "test" → authorize in browser
7. All future notes sync automatically
```

---

## 📁 Project Structure
```
agentpulse/
├── agents/
│   ├── pipeline.py          # Newsletter pipeline (DDG + Groq)
│   ├── learn_today.py       # On-demand learning agent
│   ├── quiz_from_notes.py   # SM-2 quiz generator
│   └── discovery.py         # Content discovery
│
├── api/
│   ├── main.py              # FastAPI app + all endpoints
│   └── drive_service.py     # Google Drive sync
│
├── db/
│   ├── database.py          # SQLite helpers
│   └── schema.sql           # DB schema
│
├── ui/
│   └── app.py               # Streamlit UI (6 pages)
│
├── mcp_servers/             # MCP tool servers
├── scheduler.py             # APScheduler weekly jobs
├── docker-compose.yml
├── Dockerfile
└── .env.example
```

---

## 🌐 Live Demo

**Try it → [https://agentpulse-personalai.streamlit.app](https://agentpulse-personalai.streamlit.app)**

> Type any AI topic, get a synthesized study note in 15 seconds.
> No setup needed.

---

## 🗺️ Roadmap

- [x] On-demand learning agent (topic → structured note)
- [x] SM-2 spaced repetition quiz system
- [x] Weekly AI newsletter pipeline
- [x] Progress dashboard with streaks + trends
- [x] Gmail HTML reports + newsletter delivery
- [x] Google Drive sync
- [x] Docker deployment
- [ ] Obsidian vault export
- [ ] Podcast/YouTube transcript ingestion
- [ ] Slack bot interface
- [ ] Multi-user support
- [ ] ArXiv paper ingestion + summarization
- [ ] Knowledge graph visualization

---

## 🗺️ What I'm Currently Learning With This

My active focus areas inside AgentPulse right now:

- **Agentic AI patterns** — how autonomous systems plan and recover
- **LangGraph** — stateful LLM workflows and agent graphs
- **MCP (Model Context Protocol)** — the emerging standard for AI tool access
- **RAG & vector databases** — retrieval-augmented generation at scale
- **LLM fine-tuning** — LoRA, QLoRA, and custom training pipelines

---

## 📄 License

MIT — use it, fork it, make it your own learning brain.

---

## 🙏 Acknowledgements

- [Groq](https://groq.com) — for free, fast LLM inference
- [DuckDuckGo](https://pypi.org/project/duckduckgo-search/) — for no-key web search
- [SuperMemo](https://www.supermemo.com/en/blog/application-of-a-computer-to-improve-the-results-obtained-in-working-with-the-supermemo-method) — for the SM-2 algorithm
- [Streamlit](https://streamlit.io) — for making Python UIs painless

---

<p align="center">
  Built for personal learning. Not a product.<br>
  Just a developer who got tired of forgetting everything they read.
</p>
