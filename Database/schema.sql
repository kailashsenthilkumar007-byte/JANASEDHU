CREATE TABLE IF NOT EXISTS ai_analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id INTEGER NOT NULL UNIQUE,

    detected_category TEXT,
    detected_priority TEXT,
    confidence REAL,

    ai_summary TEXT,
    recommended_action TEXT,

    model_name TEXT,
    verification_status TEXT DEFAULT 'Pending',

    verified_by INTEGER,
    verified_at TEXT,

    created_at TEXT NOT NULL,

    FOREIGN KEY(report_id) REFERENCES reports(id),
    FOREIGN KEY(verified_by) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS ai_audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    performed_by INTEGER,
    details TEXT,
    created_at TEXT NOT NULL,

    FOREIGN KEY(report_id) REFERENCES reports(id),
    FOREIGN KEY(performed_by) REFERENCES users(id)
);