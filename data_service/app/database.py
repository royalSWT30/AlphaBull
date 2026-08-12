import sqlite3
from pathlib import Path

from app.fixtures import ANNOUNCEMENTS, COMPANIES, EVIDENCE, FINANCIALS, PRICES


SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS companies (
    symbol TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    exchange TEXT NOT NULL,
    industry TEXT,
    currency TEXT NOT NULL,
    source TEXT NOT NULL,
    source_url TEXT,
    is_demo INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS prices (
    symbol TEXT NOT NULL,
    date TEXT NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    volume REAL,
    source TEXT NOT NULL,
    source_url TEXT,
    is_demo INTEGER NOT NULL DEFAULT 0,
    fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (symbol, date),
    FOREIGN KEY (symbol) REFERENCES companies(symbol)
);

CREATE TABLE IF NOT EXISTS financial_metrics (
    symbol TEXT NOT NULL,
    period TEXT NOT NULL,
    metric TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    value REAL,
    unit TEXT NOT NULL,
    source TEXT NOT NULL,
    source_url TEXT,
    published_at TEXT,
    is_demo INTEGER NOT NULL DEFAULT 0,
    fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (symbol, period, metric),
    FOREIGN KEY (symbol) REFERENCES companies(symbol)
);

CREATE TABLE IF NOT EXISTS announcements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    title TEXT NOT NULL,
    announcement_type TEXT,
    published_at TEXT NOT NULL,
    source TEXT NOT NULL,
    source_url TEXT,
    is_demo INTEGER NOT NULL DEFAULT 0,
    fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (symbol, title, published_at),
    FOREIGN KEY (symbol) REFERENCES companies(symbol)
);

CREATE TABLE IF NOT EXISTS evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    topic TEXT NOT NULL,
    quote TEXT NOT NULL,
    document_title TEXT NOT NULL,
    document_url TEXT,
    page_no INTEGER,
    published_at TEXT,
    source TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 0,
    fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (symbol) REFERENCES companies(symbol)
);

CREATE TABLE IF NOT EXISTS sync_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    requested_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    symbols TEXT NOT NULL,
    datasets TEXT NOT NULL,
    start_date TEXT,
    end_date TEXT,
    mode TEXT NOT NULL,
    status TEXT NOT NULL,
    affected_rows INTEGER NOT NULL DEFAULT 0,
    message TEXT
);

CREATE TABLE IF NOT EXISTS source_observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset TEXT NOT NULL,
    entity_key TEXT NOT NULL,
    field_name TEXT NOT NULL,
    observed_value TEXT,
    unit TEXT,
    source TEXT NOT NULL,
    original_source TEXT,
    source_url TEXT,
    period_date TEXT,
    published_at TEXT,
    available_at TEXT,
    fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    batch_id TEXT,
    is_demo INTEGER NOT NULL DEFAULT 0,
    UNIQUE(dataset, entity_key, field_name, source, period_date, observed_value)
);

CREATE TABLE IF NOT EXISTS macro_observations (
    series_id TEXT NOT NULL,
    observation_date TEXT NOT NULL,
    value REAL,
    unit TEXT NOT NULL,
    frequency TEXT NOT NULL,
    published_at TEXT,
    available_at TEXT,
    source TEXT NOT NULL,
    source_url TEXT,
    vintage_date TEXT,
    is_demo INTEGER NOT NULL DEFAULT 0,
    fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(series_id, observation_date, source, vintage_date)
);

CREATE TABLE IF NOT EXISTS documents (
    document_id TEXT PRIMARY KEY,
    symbol TEXT,
    title TEXT NOT NULL,
    document_type TEXT NOT NULL,
    report_period TEXT,
    published_at TEXT,
    available_at TEXT,
    source TEXT NOT NULL,
    source_url TEXT,
    local_path TEXT,
    file_hash TEXT,
    revision_of TEXT,
    parse_status TEXT NOT NULL DEFAULT 'registered',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(symbol) REFERENCES companies(symbol),
    FOREIGN KEY(revision_of) REFERENCES documents(document_id)
);

CREATE TABLE IF NOT EXISTS evidence_chunks (
    evidence_id TEXT PRIMARY KEY,
    document_id TEXT,
    symbol TEXT,
    topic TEXT NOT NULL,
    section_path TEXT,
    content TEXT NOT NULL,
    page_no INTEGER,
    evidence_type TEXT NOT NULL DEFAULT 'fact',
    published_at TEXT,
    available_at TEXT,
    source TEXT NOT NULL,
    source_url TEXT,
    quality_score REAL NOT NULL DEFAULT 0.8,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(document_id) REFERENCES documents(document_id),
    FOREIGN KEY(symbol) REFERENCES companies(symbol)
);

CREATE TABLE IF NOT EXISTS quality_issues (
    issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset TEXT NOT NULL,
    entity_key TEXT,
    check_name TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    details TEXT NOT NULL,
    detected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS data_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    scope_type TEXT NOT NULL,
    scope_key TEXT NOT NULL,
    as_of TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS snapshot_payloads (
    snapshot_id TEXT PRIMARY KEY,
    schema_version TEXT NOT NULL,
    service_version TEXT NOT NULL,
    query_json TEXT NOT NULL,
    provider_versions_json TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(snapshot_id) REFERENCES data_snapshots(snapshot_id)
);

CREATE TABLE IF NOT EXISTS access_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL,
    method TEXT NOT NULL,
    path TEXT NOT NULL,
    role TEXT,
    status_code INTEGER NOT NULL,
    duration_ms REAL NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS agent_runs (
    run_id TEXT PRIMARY KEY,
    agent_name TEXT NOT NULL,
    agent_version TEXT,
    model TEXT,
    prompt_version TEXT,
    snapshot_id TEXT NOT NULL,
    started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    metadata_json TEXT,
    FOREIGN KEY(snapshot_id) REFERENCES data_snapshots(snapshot_id)
);

CREATE TABLE IF NOT EXISTS agent_signals (
    signal_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    direction TEXT NOT NULL,
    score REAL,
    confidence REAL,
    horizon_days INTEGER NOT NULL,
    thesis TEXT,
    claims_json TEXT NOT NULL,
    signal_time TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(run_id) REFERENCES agent_runs(run_id)
);

CREATE TABLE IF NOT EXISTS realized_outcomes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    signal_id TEXT NOT NULL,
    horizon_days INTEGER NOT NULL,
    evaluation_date TEXT NOT NULL,
    stock_return REAL,
    benchmark_return REAL,
    industry_return REAL,
    excess_return REAL,
    max_drawdown REAL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(signal_id, horizon_days),
    FOREIGN KEY(signal_id) REFERENCES agent_signals(signal_id)
);

CREATE INDEX IF NOT EXISTS idx_prices_symbol_date ON prices(symbol, date);
CREATE INDEX IF NOT EXISTS idx_financials_symbol_period ON financial_metrics(symbol, period);
CREATE INDEX IF NOT EXISTS idx_announcements_symbol_date ON announcements(symbol, published_at);
CREATE INDEX IF NOT EXISTS idx_evidence_symbol_topic ON evidence(symbol, topic);
CREATE INDEX IF NOT EXISTS idx_observations_key ON source_observations(dataset, entity_key, field_name);
CREATE INDEX IF NOT EXISTS idx_macro_series_date ON macro_observations(series_id, observation_date);
CREATE INDEX IF NOT EXISTS idx_documents_symbol_date ON documents(symbol, published_at);
CREATE INDEX IF NOT EXISTS idx_evidence_chunks_symbol_topic ON evidence_chunks(symbol, topic);
CREATE INDEX IF NOT EXISTS idx_quality_open ON quality_issues(status, severity);
CREATE INDEX IF NOT EXISTS idx_signals_symbol_time ON agent_signals(symbol, signal_time);
CREATE INDEX IF NOT EXISTS idx_access_logs_time ON access_logs(created_at);
"""


class Database:
    def __init__(self, path: Path):
        self.path = Path(path)

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self, seed_demo: bool = True) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(SCHEMA)
            if seed_demo:
                self._seed(connection)
            self._migrate_legacy_evidence(connection)

    @staticmethod
    def _seed(connection: sqlite3.Connection) -> None:
        connection.executemany(
            """INSERT OR IGNORE INTO companies
               (symbol, name, exchange, industry, currency, source, source_url, is_demo)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            COMPANIES,
        )
        connection.executemany(
            """INSERT OR IGNORE INTO prices
               (symbol, date, open, high, low, close, volume, source, source_url, is_demo)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            PRICES,
        )
        connection.executemany(
            """INSERT OR IGNORE INTO financial_metrics
               (symbol, period, metric, metric_name, value, unit, source, source_url, published_at, is_demo)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            FINANCIALS,
        )
        connection.executemany(
            """INSERT OR IGNORE INTO announcements
               (symbol, title, announcement_type, published_at, source, source_url, is_demo)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            ANNOUNCEMENTS,
        )
        existing_evidence = connection.execute("SELECT COUNT(*) FROM evidence").fetchone()[0]
        if existing_evidence == 0:
            connection.executemany(
                """INSERT INTO evidence
                   (symbol, topic, quote, document_title, document_url, page_no,
                    published_at, source, is_demo)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                EVIDENCE,
            )

        macro_rows = [
            ("DR007", "2025-01-02", 1.72, "percent", "daily", "2025-01-02", "2025-01-02", "demo_fixture", None, "2025-01-02", 1),
            ("US10Y", "2025-01-02", 4.57, "percent", "daily", "2025-01-02", "2025-01-02", "demo_fixture", None, "2025-01-02", 1),
        ]
        connection.executemany(
            """INSERT OR IGNORE INTO macro_observations
               (series_id, observation_date, value, unit, frequency, published_at,
                available_at, source, source_url, vintage_date, is_demo)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            macro_rows,
        )

    @staticmethod
    def _migrate_legacy_evidence(connection: sqlite3.Connection) -> None:
        rows = connection.execute("SELECT * FROM evidence").fetchall()
        for row in rows:
            item = dict(row)
            evidence_id = f"legacy_ev_{item['id']}"
            connection.execute(
                """INSERT OR IGNORE INTO evidence_chunks
                   (evidence_id, symbol, topic, section_path, content, page_no,
                    evidence_type, published_at, available_at, source, source_url,
                    quality_score, is_demo)
                   VALUES (?, ?, ?, ?, ?, ?, 'fact', ?, ?, ?, ?, ?, ?)""",
                (
                    evidence_id,
                    item["symbol"],
                    item["topic"],
                    item["document_title"],
                    item["quote"],
                    item["page_no"],
                    item["published_at"],
                    item["published_at"],
                    item["source"],
                    item["document_url"],
                    0.4 if item["is_demo"] else 0.85,
                    item["is_demo"],
                ),
            )
