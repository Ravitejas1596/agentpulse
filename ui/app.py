"""
AgentPulse — Enhanced Streamlit UI (Phase 2 — Visual Fix)
6 pages: Newsletter · Learn Today · My Notes · Quiz · Dashboard · Settings
Theme-aware CSS — no hardcoded dark backgrounds so it works in both dark and light mode.
"""

import json
import os
from datetime import datetime

import requests
import streamlit as st

st.set_page_config(
    page_title="AgentPulse 🤖",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

API_URL = os.getenv("AGENTPULSE_API_URL", "http://localhost:8000")

# ── Theme-aware CSS ──────────────────────────────────────────────────────────
# Uses CSS variables so it works in BOTH Streamlit dark & light mode.
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

/* Cards — inherits Streamlit background, adds visible border */
.ap-card {
    border: 1.5px solid rgba(128,128,128,0.25);
    border-radius: 14px;
    padding: 20px 22px;
    margin: 10px 0 16px 0;
    border-left: 4px solid #6366f1;
}
.note-card {
    border: 1.5px solid rgba(128,128,128,0.2);
    border-radius: 12px;
    padding: 14px 18px;
    margin: 6px 0;
    transition: border-color 0.2s;
}
.note-card:hover { border-color: #6366f1; }

/* Key-point row — left accent stripe only, no background */
.key-point {
    border-left: 3px solid #6366f1;
    padding: 7px 14px;
    margin: 5px 0;
    border-radius: 0 8px 8px 0;
    font-size: 0.92rem;
    line-height: 1.5;
}

/* Difficulty badges */
.diff-badge {
    display: inline-block; padding: 2px 10px; border-radius: 20px;
    font-size: 0.72rem; font-weight: 700; letter-spacing: 0.04em;
    border: 1.5px solid;
}
.badge-beginner  { color: #16a34a; border-color: #16a34a; }
.badge-intermediate { color: #2563eb; border-color: #2563eb; }
.badge-advanced  { color: #dc2626; border-color: #dc2626; }

/* Stat boxes */
.stat-box {
    border: 1.5px solid rgba(128,128,128,0.2);
    border-radius: 14px;
    padding: 22px 12px 16px 12px;
    text-align: center;
    border-top: 4px solid #6366f1;
}
.metric-big   { font-size: 2.6rem; font-weight: 800; color: #6366f1; line-height: 1.1; }
.metric-label { font-size: 0.78rem; opacity: 0.65; margin-top: 5px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; }

/* Quiz card */
.quiz-card {
    border: 1.5px solid rgba(128,128,128,0.2);
    border-radius: 12px;
    padding: 20px 22px;
    margin: 14px 0;
    border-left: 4px solid #f59e0b;
}
/* Source links */
.source-link { font-size: 0.83rem; }
/* Drive badge */
.drive-badge {
    display: inline-block; padding: 3px 10px; border-radius: 6px;
    color: #16a34a; border: 1.5px solid #16a34a;
    font-size: 0.75rem; font-weight: 600;
}
/* Topic chips */
.stButton > button {
    border-radius: 20px !important;
    font-size: 0.83rem !important;
    padding: 4px 12px !important;
}
/* Progress bar */
.prog-bar-wrap { width:100%; height:7px; border-radius:4px; background:rgba(128,128,128,0.15); margin-bottom:8px; }
.prog-bar-fill { height:7px; border-radius:4px; background: linear-gradient(90deg, #6366f1, #8b5cf6); }
</style>
""", unsafe_allow_html=True)

# ── Helpers ──────────────────────────────────────────────────────────────────

def api_get(path, params=None):
    try:
        r = requests.get(f"{API_URL}{path}", params=params or {}, timeout=15)
        return r.json() if r.ok else None
    except Exception:
        return None

def api_post(path, data):
    try:
        r = requests.post(f"{API_URL}{path}", json=data, timeout=120)
        return r.json() if r.ok else None
    except Exception:
        return None

def api_delete(path):
    try:
        r = requests.delete(f"{API_URL}{path}", timeout=10)
        return r.json() if r.ok else None
    except Exception:
        return None

def fmt_date(iso):
    try:
        return datetime.fromisoformat(iso.replace("Z", "")).strftime("%b %d, %Y")
    except Exception:
        return iso or "—"

def difficulty_badge(d):
    css = {"beginner": "badge-beginner", "intermediate": "badge-intermediate", "advanced": "badge-advanced"}.get(d or "", "badge-intermediate")
    return f'<span class="diff-badge {css}">{(d or "?").upper()}</span>'

# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🤖 AgentPulse")
    st.caption("Your personalized AI learning brain")
    st.divider()
    page = st.radio("", ["📰 Newsletter", "📚 Learn Today", "📝 My Notes",
                          "🧠 Quiz", "📊 Dashboard", "⚙️ Settings"],
                    label_visibility="collapsed")
    st.divider()
    if st.button("▶ Run Newsletter Pipeline", use_container_width=True):
        with st.spinner("🔍 Fetching AI news + composing with Groq… (30-60s)"):
            r = api_post("/run-pipeline", {})
        if r and r.get("success"):
            n = r.get('items_discovered', 0)
            q = r.get('quiz_questions', 0)
            e = r.get('emails_sent', 0)
            st.success(f"✅ Issue #{r.get('issue_id')} created · {n} news items · {q} quizzes · {e} email(s) sent")
            st.rerun()
        elif r and r.get("error"):
            st.error(f"Pipeline error: {r['error'][:200]}")
        else:
            st.error("API offline — make sure uvicorn is running on port 8000.")
    st.caption("💰 $0 total · Groq + DuckDuckGo + Gmail SMTP")


# ══════════════════════════════════════════════════════════════════════════════
# 1. NEWSLETTER
# ══════════════════════════════════════════════════════════════════════════════
if page == "📰 Newsletter":
    st.title("📰 Latest Issue")
    issue = api_get("/latest-issue")
    if not issue:
        st.info("No newsletter yet. Click **▶ Run Newsletter Pipeline** to generate your first one.")
        st.markdown("""
        **AgentPulse now discovers from:**
        🐙 GitHub Trending · 📄 arXiv · 🔮 Hacker News · 📰 Substack · 📡 DuckDuckGo AI News
        """)
    else:
        col1, col2 = st.columns([5, 1])
        col1.subheader(issue.get("title", "Newsletter"))
        col2.caption(fmt_date(issue.get("created_at", "")))

        sections = issue.get("sections", {})
        import re as _re
        for key, emoji, heading in [
            ("signal",     "🔥", "This Week's Signal"),
            ("repos",      "📦", "Repos & Tools Worth Watching"),
            ("paper",      "📄", "Deep Dive"),
            ("learn_next", "🗺️", "What To Learn This Week"),
        ]:
            content = sections.get(key, "")
            if content:
                # Strip the leading ## heading Groq adds — UI provides its own
                content = _re.sub(r'^#{1,3}[^\n]*\n+', '', content.strip(), count=1)
                st.markdown(f'<div class="ap-card">', unsafe_allow_html=True)
                st.markdown(f"### {emoji} {heading}")
                st.markdown(content)
                st.markdown("</div>", unsafe_allow_html=True)

        st.divider()
        st.subheader("📚 Archive")
        past_issues = api_get("/issues?limit=10")
        if past_issues and past_issues.get("issues"):
            for i in past_issues["issues"]:
                with st.expander(f"{i.get('title','Issue')}  ·  {fmt_date(i.get('created_at',''))}"):
                    st.caption(f"Issue #{i['issue_id']}")


# ══════════════════════════════════════════════════════════════════════════════
# 2. LEARN TODAY
# ══════════════════════════════════════════════════════════════════════════════
elif page == "📚 Learn Today":
    st.title("📚 Learn Today")
    st.caption("Pick a topic → AI searches the web → synthesizes a note → saves to SQLite + Google Drive + auto-generates quiz questions")

    # Suggested topic chips
    suggested = [
        "LangGraph state management", "MCP protocol explained",
        "LangChain ReAct agents",    "RAG with vector databases",
        "Groq LLM inference",        "OpenAI function calling",
        "Agentic AI patterns",       "LLM fine-tuning RLHF",
        "Claude 3 vs GPT-4o",       "AI agents with memory",
        "Multimodal LLMs",          "Prompt engineering techniques",
    ]
    st.markdown("**💡 Quick start — click any topic:**")
    cols = st.columns(4)
    for i, t in enumerate(suggested):
        if cols[i % 4].button(t, key=f"chip_{i}", use_container_width=True):
            st.session_state["lt_topic"] = t

    st.divider()

    with st.form("learn_form", clear_on_submit=False):
        topic_input = st.text_input(
            "What do you want to learn?",
            value=st.session_state.get("lt_topic", ""),
            placeholder="e.g. LangGraph conditional edges, RAG chunking strategies…",
        )
        sync_drive = st.checkbox("📄 Save to Google Drive", value=True)
        go = st.form_submit_button("🔍 Search & Summarize  →", use_container_width=True, type="primary")

    if go and topic_input:
        st.session_state["lt_topic"] = topic_input
        with st.spinner(f"Searching the web for **{topic_input}** and synthesizing your note…"):
            note = api_post("/learn", {"topic": topic_input, "sync_to_drive": sync_drive})
        if note and not note.get("error"):
            st.session_state["lt_note"] = note
        else:
            st.error(note.get("error", "API offline or no results found.") if note else "API offline.")

    note = st.session_state.get("lt_note")
    if note and not note.get("error"):
        st.divider()
        hcol1, hcol2 = st.columns([6, 1])
        hcol1.subheader(f"📝 {note['topic']}")
        hcol2.markdown(difficulty_badge(note.get("difficulty")), unsafe_allow_html=True)

        # Drive / DB status badges
        badges = []
        if note.get("drive_url"):
            badges.append(f'<a href="{note["drive_url"]}" target="_blank"><span class="drive-badge">📄 Saved to Drive</span></a>')
        badges.append('<span class="drive-badge" style="color:#2563eb; border-color:#2563eb;">💾 Saved to SQLite</span>')
        n_quiz = note.get("quizzes_generated", 0)
        if n_quiz:
            badges.append(f'<span class="drive-badge" style="color:#f59e0b; border-color:#f59e0b;">🧠 {n_quiz} quiz Qs generated</span>')
        st.markdown("  ".join(badges), unsafe_allow_html=True)

        if note.get("one_liner"):
            st.info(f"💡 **In one sentence:** {note['one_liner']}")

        # Summary card
        st.markdown('<div class="ap-card">', unsafe_allow_html=True)
        st.markdown("### 📖 Summary")
        st.markdown(note.get("summary", ""))
        st.markdown("</div>", unsafe_allow_html=True)

        # Practical example
        if note.get("practical_example"):
            with st.expander("🔧 Practical Example"):
                st.markdown(note["practical_example"])

        # Key points — theme-safe rendering
        key_points = note.get("key_points", [])
        if key_points:
            st.markdown("### 🔑 Key Takeaways")
            for kp in key_points:
                st.markdown(f'<div class="key-point">▸ {kp}</div>', unsafe_allow_html=True)

        # Sources
        sources = note.get("sources", [])
        if sources:
            st.markdown("### 🔗 Sources")
            s_cols = st.columns(2)
            for i, s in enumerate(sources[:8]):
                url   = s.get("url", s)   if isinstance(s, dict) else s
                title = s.get("title", url)[:60] if isinstance(s, dict) else url[:60]
                s_cols[i % 2].markdown(f"[{title}]({url})")

        # Related topics
        related = note.get("related_topics", [])
        if related:
            st.markdown("### 🗺️ Explore Next")
            r_cols = st.columns(min(len(related), 4))
            for i, rt in enumerate(related[:8]):
                if r_cols[i % len(r_cols)].button(f"→ {rt}", key=f"rel_{i}"):
                    st.session_state["lt_topic"] = rt
                    st.session_state.pop("lt_note", None)
                    st.rerun()

        if n_quiz:
            st.success(f"✅ {n_quiz} quiz questions auto-created! Go to **🧠 Quiz** to test yourself.")


# ══════════════════════════════════════════════════════════════════════════════
# 3. MY NOTES
# ══════════════════════════════════════════════════════════════════════════════
elif page == "📝 My Notes":
    st.title("📝 My Notes")
    st.caption("All your AI-generated study notes — searchable, expandable, Drive-synced")

    search = st.text_input("🔍 Search notes", placeholder="Topic, keyword…")
    notes_data = api_get("/notes", params={"search": search, "limit": 50})

    if not notes_data or not notes_data.get("notes"):
        st.info("No notes yet! Go to **📚 Learn Today** and study your first topic.")
    else:
        notes = notes_data["notes"]
        st.caption(f"**{len(notes)} notes** in your library")

        for note in notes:
            st.markdown('<div class="note-card">', unsafe_allow_html=True)
            c1, c2, c3, c4 = st.columns([6, 1, 1, 1])
            with c1:
                drive_icon = " 📄" if note.get("drive_url") else ""
                st.markdown(f"**{note['topic']}**{drive_icon} {difficulty_badge(note.get('difficulty'))}",
                            unsafe_allow_html=True)
                st.caption(fmt_date(note.get("created_at", "")))
            with c2:
                if note.get("drive_url"):
                    st.markdown(f"[Drive]({note['drive_url']})")
            with c3:
                if st.button("🔁", key=f"re_{note['note_id']}", help="Restudy this topic"):
                    st.session_state["lt_topic"] = note["topic"]
                    st.session_state.pop("lt_note", None)
                    st.rerun()
            with c4:
                if st.button("🗑️", key=f"del_{note['note_id']}", help="Delete note"):
                    api_delete(f"/notes/{note['note_id']}")
                    st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

            with st.expander(f"📖 Read: {note['topic']}"):
                full = api_get(f"/notes/{note['note_id']}")
                if full:
                    st.markdown(full.get("summary", ""))
                    kps = full.get("key_points", [])
                    if kps:
                        st.markdown("**Key Takeaways:**")
                        for kp in kps:
                            st.markdown(f'<div class="key-point">▸ {kp}</div>', unsafe_allow_html=True)
                    srcs = full.get("sources", [])
                    if srcs:
                        st.markdown("**Sources:**")
                        for s in srcs[:5]:
                            url   = s.get("url", s)  if isinstance(s, dict) else s
                            title = s.get("title", url)[:65] if isinstance(s, dict) else url[:65]
                            st.markdown(f"- [{title}]({url})")
                    rts = full.get("related_topics", [])
                    if rts:
                        st.markdown("**Explore next:** " + " · ".join(f"`{t}`" for t in rts))


# ══════════════════════════════════════════════════════════════════════════════
# 4. QUIZ
# ══════════════════════════════════════════════════════════════════════════════
elif page == "🧠 Quiz":
    st.title("🧠 Quiz Mode")
    st.caption("Spaced repetition — questions are scheduled by the SM-2 algorithm based on how well you answered last time")

    quiz_data = api_get("/quiz?limit=8")

    if not quiz_data or not quiz_data.get("questions"):
        st.info("🎉 No review questions due right now!")
        st.markdown("""
**How to get quiz questions:**
1. Go to **📚 Learn Today** → study any topic → questions are **auto-generated**
2. Or run **▶ Run Newsletter Pipeline** which also generates topic-based questions
        """)
        # Button to force-generate from existing notes
        if st.button("⚡ Generate Quizzes from My Notes Now", type="primary"):
            with st.spinner("Generating quiz questions from your notes…"):
                import subprocess, sys
                result = subprocess.run(
                    [sys.executable, "-m", "agents.quiz_from_notes"],
                    capture_output=True, text=True,
                    cwd="/Users/jacksparrow/Desktop/Agent_pulse"
                )
            st.success("Done! Refresh this page to take your quiz.")
            st.code(result.stdout[-500:] if result.stdout else result.stderr[-500:])
    else:
        questions = quiz_data["questions"]
        st.markdown(f"**{len(questions)} question(s)** ready — take them all!")

        if "q_answers" not in st.session_state:
            st.session_state.q_answers = {}
        if "q_revealed" not in st.session_state:
            st.session_state.q_revealed = {}

        for i, q in enumerate(questions):
            qid = q["quiz_id"]
            st.markdown(f'<div class="quiz-card">', unsafe_allow_html=True)
            st.markdown(f"**Q{i+1}** &nbsp; `{q.get('topic', 'AI')}` &nbsp; {difficulty_badge(q.get('difficulty'))}",
                       unsafe_allow_html=True)
            st.markdown(f"#### {q['question']}")

            opts = q.get("options", {})
            chosen = st.radio("", [f"**{k}** — {v}" for k, v in sorted(opts.items())],
                              key=f"q_{qid}", label_visibility="collapsed")

            if st.button("Submit Answer", key=f"sub_{qid}", type="primary") or st.session_state.q_revealed.get(qid):
                st.session_state.q_revealed[qid] = True
                correct_key = q.get("correct_answer", "A")
                chosen_key  = chosen.split("**")[1].strip() if chosen else ""
                is_correct  = chosen_key == correct_key

                if is_correct:
                    st.success(f"✅ Correct!  Answer: **{correct_key}**")
                    quality = 5
                else:
                    st.error(f"❌ Incorrect. Correct answer: **{correct_key}** — {opts.get(correct_key, '')}")
                    quality = 2

                if q.get("explanation"):
                    st.info(f"💡 {q['explanation']}")

                if qid not in st.session_state.q_answers:
                    res = api_post("/quiz-answer", {"quiz_id": qid, "quality": quality})
                    st.session_state.q_answers[qid] = res
                    if res:
                        st.caption(f"📅 SM-2: next review in {res.get('interval_days', 1)} day(s)")

            st.markdown("</div>", unsafe_allow_html=True)

        if st.button("🔄 Refresh Questions"):
            st.session_state.q_answers = {}
            st.session_state.q_revealed = {}
            st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# 5. DASHBOARD
# ══════════════════════════════════════════════════════════════════════════════
elif page == "📊 Dashboard":
    st.title("📊 My Learning Dashboard")

    stats   = api_get("/dashboard/stats")
    profile = api_get("/user-profile")

    if not stats:
        st.error("API offline. Run: `uvicorn api.main:app --reload --port 8000`")
        st.stop()

    quiz_s = (profile or {}).get("quiz_stats", {})

    # ── Stats row ──
    c1, c2, c3, c4 = st.columns(4)
    for col, val, lbl in [
        (c1, stats.get("total_sessions", 0),  "Study Sessions"),
        (c2, stats.get("unique_topics",  0),  "Unique Topics"),
        (c3, stats.get("notes_count",    0),  "Notes Saved"),
        (c4, f"{int(quiz_s.get('avg_score', 0) * 100)}%", "Avg Quiz Score"),
    ]:
        col.markdown(f'<div class="stat-box"><div class="metric-big">{val}</div>'
                     f'<div class="metric-label">{lbl}</div></div>', unsafe_allow_html=True)

    st.divider()
    left, right = st.columns([3, 2])

    with left:
        daily = stats.get("daily_sessions", [])
        if daily:
            import pandas as pd
            df = pd.DataFrame(daily)
            df["day"] = pd.to_datetime(df["day"])
            st.subheader("📅 Study Activity (last 30 days)")
            st.bar_chart(df.set_index("day")["count"], color="#6366f1")
        else:
            st.subheader("📅 Study Activity")
            st.info("Start studying to see your activity chart here!")

        qt = stats.get("quiz_trend", [])
        if qt:
            import pandas as pd
            df_q = pd.DataFrame(qt)
            df_q["day"] = pd.to_datetime(df_q["day"])
            st.subheader("📈 Quiz Score Trend (%)")
            st.line_chart(df_q.set_index("day")["avg_score"], color="#10b981")

    with right:
        tops = stats.get("top_topics", [])
        if tops:
            max_c = max(t["count"] for t in tops) or 1
            st.subheader("🏆 Most Studied Topics")
            for t in tops[:8]:
                pct = int(t["count"] / max_c * 100)
                st.markdown(
                    f"<div style='margin:2px 0;'><span style='font-size:0.88rem;'>{t['topic']}</span>"
                    f"<span style='float:right; opacity:0.6; font-size:0.8rem;'>{t['count']}×</span></div>"
                    f'<div class="prog-bar-wrap"><div class="prog-bar-fill" style="width:{pct}%;"></div></div>',
                    unsafe_allow_html=True,
                )
        else:
            st.info("Start studying topics to see your leaderboard!")

        upcoming = stats.get("upcoming_reviews", [])
        if upcoming:
            st.subheader("🗓️ Upcoming Reviews")
            for r in upcoming[:6]:
                day = r.get("next_review", "")[:10] if r.get("next_review") else "today"
                st.markdown(
                    f"<div style='display:flex; justify-content:space-between; "
                    f"padding:6px 10px; border-radius:8px; margin:3px 0; "
                    f"border:1px solid rgba(128,128,128,0.2);'>"
                    f"<span style='font-size:0.88rem;'>{r['topic']}</span>"
                    f"<span style='font-size:0.78rem; opacity:0.6;'>{day}</span></div>",
                    unsafe_allow_html=True,
                )

    st.divider()
    st.subheader("📧 Email Me a Progress Report")
    st.caption("Sends your current stats, top topics, and quiz results to your Gmail")
    rec = st.text_input("Recipient email", value="ravitejaannam007@gmail.com")
    if st.button("📧 Send Report Now", type="primary"):
        with st.spinner("Sending report…"):
            r = api_post("/send-report", {"email": rec})
        if r and r.get("success"):
            st.success(f"✅ Report sent to {rec}")
        elif r:
            st.error(r.get("error", "Failed to send"))
        else:
            st.error("API offline.")


# ══════════════════════════════════════════════════════════════════════════════
# 6. SETTINGS
# ══════════════════════════════════════════════════════════════════════════════
elif page == "⚙️ Settings":
    st.title("⚙️ Settings")
    tab1, tab2, tab3 = st.tabs(["📧 Email / Drive", "🎯 My Topics", "🧰 System"])

    with tab1:
        st.subheader("Email Subscription")
        with st.form("sub_form"):
            em = st.text_input("Your email", placeholder="you@example.com")
            if st.form_submit_button("Subscribe"):
                r = api_post("/subscribe", {"email": em})
                (st.success(r.get("message","Done!")) if r else st.error("API offline."))

        st.divider()
        st.subheader("Google Drive")
        drive_ok = False
        try:
            from api.drive_service import is_drive_configured
            drive_ok = is_drive_configured()
        except Exception:
            pass

        if drive_ok:
            st.success("✅ Google Drive is connected — notes sync automatically")
        else:
            st.warning("⚠️ Google Drive not connected yet")
            st.markdown("""
**Setup (5 min):**
1. [Google Cloud Console](https://console.cloud.google.com) → New project
2. Enable **Google Drive API**
3. Credentials → **OAuth 2.0 Client ID** (Desktop) → Download `credentials.json`
4. Place `credentials.json` in: `/Users/jacksparrow/Desktop/Agent_pulse/`
5. Add yourself as test user in **OAuth consent screen → Test users**
6. Run `python -m agents.learn_today "test"` → browser opens → Allow
""")

    with tab2:
        st.subheader("Topics of Interest")
        all_topics = [
            "AI Agents", "LangGraph", "LangChain", "LLM", "RAG", "MCP",
            "Fine-tuning", "Computer Vision", "NLP", "Agentic AI",
            "Claude", "OpenAI", "Groq", "Multimodal AI", "Prompt Engineering",
            "Vector Databases", "Embeddings", "Hugging Face", "CrewAI",
        ]
        with st.form("topics_form"):
            sel = st.multiselect("Select topics to follow", all_topics,
                                  default=["AI Agents", "LLM", "MCP", "LangGraph", "Agentic AI"])
            wt  = st.slider("Interest weight", 0.5, 2.0, 1.5, 0.1)
            if st.form_submit_button("Save", type="primary"):
                r = api_post("/user-interests",
                              {"topics": [{"topic": t, "interest_weight": wt} for t in sel]})
                (st.success(f"✅ Saved {len(sel)} topics") if r else st.error("API offline."))

    with tab3:
        st.subheader("Stack Overview")
        st.markdown("""
| Component | Tech | Cost |
|-----------|------|------|
| LLM | Groq Llama-3.3-70B | **Free** |
| Web Search | DuckDuckGo | **Free** |
| Email | Gmail SMTP | **Free** |
| Storage | SQLite | **Free** |
| Notes | Google Drive API | **Free** |
| **Total** | | **$0/month** |
""")
        health = api_get("/")
        if health:
            st.success(f"✅ API online — {len(health.get('endpoints',[]))} endpoints")
        else:
            st.error("❌ API offline")
