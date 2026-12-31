PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    real_name     TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'student'
                          CHECK (role IN ('student', 'teacher', 'admin')),
    class_name    TEXT,
    student_no    TEXT,
    major         TEXT,
    phone         TEXT,
    email         TEXT,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS classes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    code        TEXT    NOT NULL UNIQUE,
    teacher_id  INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    description TEXT,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_classes_teacher ON classes (teacher_id);

CREATE TABLE IF NOT EXISTS class_applications (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    class_name  TEXT    NOT NULL,
    reason      TEXT,
    status      TEXT    NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'approved', 'rejected')),
    reviewed_by INTEGER REFERENCES users (id) ON DELETE SET NULL,
    review_note TEXT,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    reviewed_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_class_applications_user ON class_applications (user_id);
CREATE INDEX IF NOT EXISTS idx_class_applications_review ON class_applications (class_name, status);

CREATE TABLE IF NOT EXISTS intel_reports (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER REFERENCES users (id) ON DELETE SET NULL,
    content     TEXT    NOT NULL,
    status      TEXT    NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'approved', 'rejected')),
    label       TEXT,
    review_note TEXT,
    reviewed_by INTEGER REFERENCES users (id) ON DELETE SET NULL,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    reviewed_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_intel_reports_status ON intel_reports (status);
CREATE INDEX IF NOT EXISTS idx_intel_reports_user ON intel_reports (user_id);

CREATE TABLE IF NOT EXISTS model_versions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    version       INTEGER NOT NULL,
    total_samples INTEGER NOT NULL,
    intel_samples INTEGER NOT NULL DEFAULT 0,
    accuracy      REAL,
    macro_f1      REAL,
    note          TEXT,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS materials (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    title          TEXT    NOT NULL,
    kind           TEXT    NOT NULL DEFAULT 'text'
                   CHECK (kind IN ('image', 'text', 'doc')),
    group_name     TEXT    NOT NULL DEFAULT '文案',
    category       TEXT,
    content        TEXT,
    filename       TEXT,
    original_name  TEXT,
    mime           TEXT,
    size           INTEGER NOT NULL DEFAULT 0,
    extracted_text TEXT,
    keywords       TEXT    NOT NULL DEFAULT '[]',
    meta_json      TEXT    NOT NULL DEFAULT '{}',
    uploader_id    INTEGER REFERENCES users (id) ON DELETE SET NULL,
    status         TEXT    NOT NULL DEFAULT 'pending'
                   CHECK (status IN ('pending', 'approved', 'rejected')),
    review_note    TEXT,
    reviewed_by    INTEGER REFERENCES users (id) ON DELETE SET NULL,
    created_at     TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    reviewed_at    TEXT
);

CREATE INDEX IF NOT EXISTS idx_materials_status ON materials (status);
CREATE INDEX IF NOT EXISTS idx_materials_uploader ON materials (uploader_id);

CREATE TABLE IF NOT EXISTS scenarios (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT    NOT NULL UNIQUE,
    title       TEXT    NOT NULL,
    fraud_type  TEXT    NOT NULL,
    description TEXT    NOT NULL,
    difficulty  TEXT    NOT NULL DEFAULT '入门'
                        CHECK (difficulty IN ('入门', '进阶', '挑战')),
    status      INTEGER NOT NULL DEFAULT 1 CHECK (status IN (0, 1)),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS scene_nodes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_id INTEGER NOT NULL REFERENCES scenarios (id) ON DELETE CASCADE,
    node_key    TEXT    NOT NULL,
    speaker     TEXT    NOT NULL,
    content     TEXT    NOT NULL,
    is_ending   INTEGER NOT NULL DEFAULT 0 CHECK (is_ending IN (0, 1)),
    risk_tip    TEXT,
    UNIQUE (scenario_id, node_key)
);

CREATE TABLE IF NOT EXISTS scene_options (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    node_id       INTEGER NOT NULL REFERENCES scene_nodes (id) ON DELETE CASCADE,
    option_text   TEXT    NOT NULL,
    score         INTEGER NOT NULL DEFAULT 0 CHECK (score BETWEEN 0 AND 20),
    next_node_key TEXT    NOT NULL,
    feedback      TEXT    NOT NULL,
    is_risky      INTEGER NOT NULL DEFAULT 0 CHECK (is_risky IN (0, 1))
);

CREATE TABLE IF NOT EXISTS training_records (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    scenario_id   INTEGER NOT NULL REFERENCES scenarios (id) ON DELETE CASCADE,
    points        INTEGER NOT NULL DEFAULT 0,
    score         INTEGER NOT NULL DEFAULT 0 CHECK (score BETWEEN 0 AND 100),
    level         TEXT,
    status        TEXT    NOT NULL DEFAULT 'ongoing'
                          CHECK (status IN ('ongoing', 'finished')),
    current_node  TEXT,
    decisions     INTEGER NOT NULL DEFAULT 0,
    risky_count   INTEGER NOT NULL DEFAULT 0,
    started_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    finished_at   TEXT
);

CREATE TABLE IF NOT EXISTS training_answers (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id  INTEGER NOT NULL REFERENCES training_records (id) ON DELETE CASCADE,
    node_key   TEXT    NOT NULL,
    option_id  INTEGER NOT NULL REFERENCES scene_options (id),
    score      INTEGER NOT NULL,
    is_risky   INTEGER NOT NULL DEFAULT 0,
    feedback   TEXT    NOT NULL,
    created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS knowledge (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    category   TEXT NOT NULL,
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS quiz_questions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    fraud_type    TEXT NOT NULL,
    category      TEXT NOT NULL DEFAULT 'knowledge'
                  CHECK (category IN ('knowledge', 'scenario')),
    question_type TEXT NOT NULL DEFAULT 'single'
                  CHECK (question_type IN ('single', 'multi', 'blank', 'free')),
    question      TEXT NOT NULL,
    option_a      TEXT,
    option_b      TEXT,
    option_c      TEXT,
    option_d      TEXT,
    answer        TEXT NOT NULL,
    keywords      TEXT,
    analysis      TEXT NOT NULL,
    points        INTEGER NOT NULL DEFAULT 10
);

CREATE TABLE IF NOT EXISTS quiz_attempts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    total      INTEGER NOT NULL,
    correct    INTEGER NOT NULL,
    score      INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_quiz_attempts_user ON quiz_attempts (user_id);

CREATE TABLE IF NOT EXISTS favorites (
    user_id     INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    scenario_id INTEGER NOT NULL REFERENCES scenarios (id) ON DELETE CASCADE,
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    PRIMARY KEY (user_id, scenario_id)
);

CREATE TABLE IF NOT EXISTS scenario_reviews (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_id INTEGER NOT NULL REFERENCES scenarios (id) ON DELETE CASCADE,
    user_id     INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    rating      INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment     TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (scenario_id, user_id)
);

CREATE TABLE IF NOT EXISTS announcements (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    content    TEXT NOT NULL,
    active     INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS challenge_runs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    challenge_key TEXT    NOT NULL,
    stage         INTEGER NOT NULL DEFAULT 0,
    status        TEXT    NOT NULL DEFAULT 'ongoing'
                          CHECK (status IN ('ongoing', 'finished')),
    state_json    TEXT    NOT NULL DEFAULT '{}',
    score         INTEGER NOT NULL DEFAULT 0 CHECK (score BETWEEN 0 AND 100),
    level         TEXT,
    started_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    finished_at   TEXT
);

CREATE TABLE IF NOT EXISTS challenge_turns (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          INTEGER NOT NULL REFERENCES challenge_runs (id) ON DELETE CASCADE,
    turn_no         INTEGER NOT NULL,
    ai_message      TEXT    NOT NULL,
    user_reply      TEXT    NOT NULL,
    reply_kind      TEXT    NOT NULL CHECK (reply_kind IN ('choice', 'text')),
    choice_id       TEXT,
    ai_followup     TEXT    NOT NULL,
    effects_json    TEXT    NOT NULL DEFAULT '{}',
    evaluation_json TEXT    NOT NULL DEFAULT '{}',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_favorites_user ON favorites (user_id);
CREATE INDEX IF NOT EXISTS idx_challenge_runs_user ON challenge_runs (user_id);
CREATE INDEX IF NOT EXISTS idx_challenge_turns_run ON challenge_turns (run_id);
CREATE INDEX IF NOT EXISTS idx_reviews_scenario ON scenario_reviews (scenario_id);

CREATE INDEX IF NOT EXISTS idx_nodes_scenario ON scene_nodes (scenario_id);
CREATE INDEX IF NOT EXISTS idx_options_node ON scene_options (node_id);
CREATE INDEX IF NOT EXISTS idx_records_user ON training_records (user_id);
CREATE INDEX IF NOT EXISTS idx_records_scenario ON training_records (scenario_id);
CREATE INDEX IF NOT EXISTS idx_answers_record ON training_answers (record_id);
