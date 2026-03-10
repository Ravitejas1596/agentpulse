-- AgentPulse Database Schema
-- SQLite database for user memory, articles, quizzes, and newsletter issues

-- Users table
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    email TEXT,
    created_at TEXT NOT NULL,
    preferences TEXT DEFAULT '{}'
);

-- User topic interests and skill levels
CREATE TABLE IF NOT EXISTS user_topics (
    user_id TEXT NOT NULL,
    topic TEXT NOT NULL,
    skill_level TEXT DEFAULT 'beginner' CHECK(skill_level IN ('beginner', 'intermediate', 'advanced', 'expert')),
    interest_weight REAL DEFAULT 1.0,
    PRIMARY KEY (user_id, topic),
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

-- Articles read by users
CREATE TABLE IF NOT EXISTS articles_read (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    title TEXT NOT NULL,
    source TEXT,
    url TEXT,
    topics TEXT DEFAULT '[]',  -- JSON array of topic strings
    read_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

-- Quiz questions bank
CREATE TABLE IF NOT EXISTS quiz_questions (
    quiz_id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    difficulty TEXT DEFAULT 'intermediate',
    question TEXT NOT NULL,
    options TEXT NOT NULL,  -- JSON: {"A": "...", "B": "...", "C": "...", "D": "..."}
    correct_answer TEXT NOT NULL,
    explanation TEXT,
    source_article TEXT,
    created_at TEXT NOT NULL
);

-- Quiz results
CREATE TABLE IF NOT EXISTS quiz_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    quiz_id TEXT NOT NULL,
    topic TEXT,
    score REAL NOT NULL,
    taken_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id),
    FOREIGN KEY (quiz_id) REFERENCES quiz_questions(quiz_id)
);

-- SM-2 spaced repetition state
CREATE TABLE IF NOT EXISTS sm2_state (
    user_id TEXT NOT NULL,
    quiz_id TEXT NOT NULL,
    repetitions INTEGER DEFAULT 0,
    easiness REAL DEFAULT 2.5,
    interval_days INTEGER DEFAULT 0,
    next_review TEXT,
    last_review TEXT,
    PRIMARY KEY (user_id, quiz_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id),
    FOREIGN KEY (quiz_id) REFERENCES quiz_questions(quiz_id)
);

-- Newsletter issues archive
CREATE TABLE IF NOT EXISTS newsletter_issues (
    issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT,
    title TEXT,
    content_html TEXT,
    content_markdown TEXT,
    sections TEXT,  -- JSON with section data
    created_at TEXT NOT NULL,
    sent_at TEXT,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

-- Email subscribers
CREATE TABLE IF NOT EXISTS subscribers (
    email TEXT PRIMARY KEY,
    user_id TEXT,
    subscribed_at TEXT NOT NULL,
    active INTEGER DEFAULT 1,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_articles_user ON articles_read(user_id);
CREATE INDEX IF NOT EXISTS idx_articles_read_at ON articles_read(read_at);
CREATE INDEX IF NOT EXISTS idx_quiz_results_user ON quiz_results(user_id);
CREATE INDEX IF NOT EXISTS idx_sm2_next_review ON sm2_state(next_review);
CREATE INDEX IF NOT EXISTS idx_newsletter_created ON newsletter_issues(created_at);

-- ── Phase 2 additions ────────────────────────────────────────

-- Notes: AI-generated summaries from Learn Today sessions
CREATE TABLE IF NOT EXISTS notes (
    note_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL DEFAULT 'default',
    topic TEXT NOT NULL,
    summary TEXT NOT NULL,
    key_points TEXT DEFAULT '[]',    -- JSON list of bullet points
    sources TEXT DEFAULT '[]',       -- JSON list of {title, url}
    difficulty TEXT DEFAULT 'intermediate',
    related_topics TEXT DEFAULT '[]',-- JSON list of strings
    tags TEXT DEFAULT '[]',          -- JSON list of user tags
    drive_file_id TEXT,              -- Google Drive file ID if synced
    drive_url TEXT,                  -- Google Drive doc URL
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

-- Learning sessions: tracks each time user studies a topic
CREATE TABLE IF NOT EXISTS learning_sessions (
    session_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL DEFAULT 'default',
    topic TEXT NOT NULL,
    duration_minutes INTEGER DEFAULT 5,
    note_id INTEGER,                 -- FK to notes if a note was created
    studied_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id),
    FOREIGN KEY (note_id) REFERENCES notes(note_id)
);

-- Indexes for new tables
CREATE INDEX IF NOT EXISTS idx_notes_user ON notes(user_id);
CREATE INDEX IF NOT EXISTS idx_notes_topic ON notes(topic);
CREATE INDEX IF NOT EXISTS idx_notes_created ON notes(created_at);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON learning_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_studied ON learning_sessions(studied_at);

