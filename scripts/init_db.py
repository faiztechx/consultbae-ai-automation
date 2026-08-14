from pathlib import Path
import sqlite3

DB = Path(__file__).resolve().parents[1] / "consultbae.db"

schema = '''
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS people (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    normalized_name TEXT,
    phone TEXT,
    normalized_phone TEXT,
    email TEXT,
    normalized_email TEXT,
    skill_category TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS source_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id INTEGER NOT NULL,
    source_file TEXT NOT NULL,
    source_row INTEGER NOT NULL,
    raw_json TEXT NOT NULL,
    match_method TEXT,
    match_score REAL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(person_id) REFERENCES people(id)
);

CREATE TABLE IF NOT EXISTS data_issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_file TEXT,
    source_row INTEGER,
    issue_type TEXT NOT NULL,
    details TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audio_submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id INTEGER NOT NULL,
    original_filename TEXT NOT NULL,
    stored_filename TEXT NOT NULL,
    duration_seconds REAL,
    sample_rate_khz REAL,
    bitrate_kbps REAL,
    loudness_db REAL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(person_id) REFERENCES people(id)
);

CREATE INDEX IF NOT EXISTS idx_people_phone ON people(normalized_phone);
CREATE INDEX IF NOT EXISTS idx_people_email ON people(normalized_email);
CREATE INDEX IF NOT EXISTS idx_people_name ON people(normalized_name);
'''

conn = sqlite3.connect(DB)
conn.executescript(schema)
conn.close()
print(f"Initialized {DB}")
