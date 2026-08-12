import json
import hashlib
import uuid
from collections.abc import Iterable
from datetime import datetime, timezone

from app.database import Database
from app.config import APP_VERSION


def _rows(rows) -> list[dict]:
    result = []
    for row in rows:
        item = dict(row)
        if "is_demo" in item:
            item["is_demo"] = bool(item["is_demo"])
        result.append(item)
    return result


class Repository:
    def __init__(self, database: Database):
        self.database = database

    def list_companies(self) -> list[dict]:
        with self.database.connect() as connection:
            rows = connection.execute("SELECT * FROM companies ORDER BY symbol").fetchall()
        return _rows(rows)

    def get_company(self, symbol: str) -> dict | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM companies WHERE symbol = ?", (symbol.upper(),)
            ).fetchone()
        return _rows([row])[0] if row else None

    def upsert_company(self, company: dict) -> None:
        with self.database.connect() as connection:
            connection.execute(
                """INSERT INTO companies
                   (symbol, name, exchange, industry, currency, source, source_url, is_demo)
                   VALUES (:symbol, :name, :exchange, :industry, :currency, :source,
                           :source_url, :is_demo)
                   ON CONFLICT(symbol) DO UPDATE SET
                     name=excluded.name, exchange=excluded.exchange, industry=excluded.industry,
                     currency=excluded.currency, source=excluded.source,
                     source_url=excluded.source_url, is_demo=excluded.is_demo,
                     updated_at=CURRENT_TIMESTAMP""",
                company,
            )

    def get_prices(
        self,
        symbol: str,
        start_date: str | None = None,
        end_date: str | None = None,
        limit: int = 60,
    ) -> list[dict]:
        clauses = ["symbol = ?"]
        params: list[object] = [symbol.upper()]
        if start_date:
            clauses.append("date >= ?")
            params.append(start_date)
        if end_date:
            clauses.append("date <= ?")
            params.append(end_date)
        params.append(limit)
        sql = f"""SELECT * FROM prices WHERE {' AND '.join(clauses)}
                  ORDER BY date DESC LIMIT ?"""
        with self.database.connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        return list(reversed(_rows(rows)))

    def get_financials(
        self,
        symbol: str,
        start_year: int | None = None,
        end_year: int | None = None,
        metrics: Iterable[str] | None = None,
    ) -> list[dict]:
        clauses = ["symbol = ?"]
        params: list[object] = [symbol.upper()]
        if start_year:
            clauses.append("CAST(substr(period, 1, 4) AS INTEGER) >= ?")
            params.append(start_year)
        if end_year:
            clauses.append("CAST(substr(period, 1, 4) AS INTEGER) <= ?")
            params.append(end_year)
        metric_list = [item for item in (metrics or []) if item]
        if metric_list:
            clauses.append(f"metric IN ({','.join('?' for _ in metric_list)})")
            params.extend(metric_list)
        sql = f"""SELECT * FROM financial_metrics WHERE {' AND '.join(clauses)}
                  ORDER BY period, metric"""
        with self.database.connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        return _rows(rows)

    def get_announcements(
        self,
        symbol: str,
        start_date: str | None = None,
        end_date: str | None = None,
        limit: int = 20,
    ) -> list[dict]:
        clauses = ["symbol = ?"]
        params: list[object] = [symbol.upper()]
        if start_date:
            clauses.append("published_at >= ?")
            params.append(start_date)
        if end_date:
            clauses.append("published_at <= ?")
            params.append(end_date)
        params.append(limit)
        sql = f"""SELECT * FROM announcements WHERE {' AND '.join(clauses)}
                  ORDER BY published_at DESC LIMIT ?"""
        with self.database.connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        return _rows(rows)

    def get_evidence(self, symbol: str, topic: str | None = None, limit: int = 20) -> list[dict]:
        clauses = ["symbol = ?"]
        params: list[object] = [symbol.upper()]
        if topic:
            clauses.append("topic LIKE ?")
            params.append(f"%{topic}%")
        params.append(limit)
        sql = f"""SELECT * FROM evidence WHERE {' AND '.join(clauses)}
                  ORDER BY published_at DESC, id DESC LIMIT ?"""
        with self.database.connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        return _rows(rows)

    def source_status(self) -> list[dict]:
        queries = {
            "companies": "SELECT COUNT(*) count, SUM(CASE WHEN is_demo = 0 THEN 1 ELSE 0 END) real_count, SUM(CASE WHEN is_demo = 1 THEN 1 ELSE 0 END) demo_count, MAX(updated_at) latest FROM companies",
            "prices": "SELECT COUNT(*) count, SUM(CASE WHEN is_demo = 0 THEN 1 ELSE 0 END) real_count, SUM(CASE WHEN is_demo = 1 THEN 1 ELSE 0 END) demo_count, MAX(fetched_at) latest FROM prices",
            "financials": "SELECT COUNT(*) count, SUM(CASE WHEN is_demo = 0 THEN 1 ELSE 0 END) real_count, SUM(CASE WHEN is_demo = 1 THEN 1 ELSE 0 END) demo_count, MAX(fetched_at) latest FROM financial_metrics",
            "announcements": "SELECT COUNT(*) count, SUM(CASE WHEN is_demo = 0 THEN 1 ELSE 0 END) real_count, SUM(CASE WHEN is_demo = 1 THEN 1 ELSE 0 END) demo_count, MAX(fetched_at) latest FROM announcements",
            "evidence": "SELECT COUNT(*) count, SUM(CASE WHEN is_demo = 0 THEN 1 ELSE 0 END) real_count, SUM(CASE WHEN is_demo = 1 THEN 1 ELSE 0 END) demo_count, MAX(fetched_at) latest FROM evidence",
        }
        with self.database.connect() as connection:
            return [
                {
                    "dataset": dataset,
                    **{
                        key: (value or 0 if key in {"count", "real_count", "demo_count"} else value)
                        for key, value in dict(connection.execute(sql).fetchone()).items()
                    },
                }
                for dataset, sql in queries.items()
            ]

    def replace_demo_prices(self, symbol: str, rows: list[dict]) -> int:
        if not rows:
            return 0
        with self.database.connect() as connection:
            connection.execute("DELETE FROM prices WHERE symbol = ? AND is_demo = 1", (symbol.upper(),))
            connection.executemany(
                """INSERT INTO prices
                   (symbol, date, open, high, low, close, volume, source, source_url, is_demo)
                   VALUES (:symbol, :date, :open, :high, :low, :close, :volume, :source, :source_url, :is_demo)
                   ON CONFLICT(symbol, date) DO UPDATE SET
                     open=excluded.open, high=excluded.high, low=excluded.low, close=excluded.close,
                     volume=excluded.volume, source=excluded.source, source_url=excluded.source_url,
                     is_demo=0, fetched_at=CURRENT_TIMESTAMP""",
                rows,
            )
        return len(rows)

    def replace_demo_financials(self, symbol: str, rows: list[dict]) -> int:
        if not rows:
            return 0
        with self.database.connect() as connection:
            connection.execute(
                "DELETE FROM financial_metrics WHERE symbol = ? AND is_demo = 1", (symbol.upper(),)
            )
            connection.executemany(
                """INSERT INTO financial_metrics
                   (symbol, period, metric, metric_name, value, unit, source, source_url,
                    published_at, is_demo)
                   VALUES (:symbol, :period, :metric, :metric_name, :value, :unit, :source,
                           :source_url, :published_at, :is_demo)
                   ON CONFLICT(symbol, period, metric) DO UPDATE SET
                     metric_name=excluded.metric_name, value=excluded.value, unit=excluded.unit,
                     source=excluded.source, source_url=excluded.source_url,
                     published_at=excluded.published_at, is_demo=0, fetched_at=CURRENT_TIMESTAMP""",
                rows,
            )
        return len(rows)

    def replace_demo_announcements(self, symbol: str, rows: list[dict]) -> int:
        if not rows:
            return 0
        with self.database.connect() as connection:
            connection.execute(
                "DELETE FROM announcements WHERE symbol = ? AND is_demo = 1", (symbol.upper(),)
            )
            connection.executemany(
                """INSERT INTO announcements
                   (symbol, title, announcement_type, published_at, source, source_url, is_demo)
                   VALUES (:symbol, :title, :announcement_type, :published_at, :source,
                           :source_url, :is_demo)
                   ON CONFLICT(symbol, title, published_at) DO UPDATE SET
                     announcement_type=excluded.announcement_type, source=excluded.source,
                     source_url=excluded.source_url, is_demo=0, fetched_at=CURRENT_TIMESTAMP""",
                rows,
            )
        return len(rows)

    def record_sync(
        self,
        *,
        symbols: list[str],
        datasets: list[str],
        start_date: str | None,
        end_date: str | None,
        mode: str,
        status: str,
        message: str,
    ) -> int:
        with self.database.connect() as connection:
            cursor = connection.execute(
                """INSERT INTO sync_records
                   (symbols, datasets, start_date, end_date, mode, status, message)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    json.dumps(symbols, ensure_ascii=False),
                    json.dumps(datasets, ensure_ascii=False),
                    start_date,
                    end_date,
                    mode,
                    status,
                    message,
                ),
            )
            return int(cursor.lastrowid)

    def get_macro_series(
        self, series_id: str, start_date: str | None = None,
        end_date: str | None = None, as_of: str | None = None,
    ) -> list[dict]:
        clauses = ["series_id = ?"]
        params: list[object] = [series_id.upper()]
        if start_date:
            clauses.append("observation_date >= ?")
            params.append(start_date)
        if end_date:
            clauses.append("observation_date <= ?")
            params.append(end_date)
        if as_of:
            clauses.append("COALESCE(available_at, published_at, observation_date) <= ?")
            params.append(as_of)
        sql = f"""SELECT * FROM macro_observations WHERE {' AND '.join(clauses)}
                  ORDER BY observation_date, fetched_at"""
        with self.database.connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        return _rows(rows)

    def upsert_macro_observations(self, rows: list[dict]) -> int:
        if not rows:
            return 0
        with self.database.connect() as connection:
            connection.executemany(
                """INSERT INTO macro_observations
                   (series_id, observation_date, value, unit, frequency, published_at,
                    available_at, source, source_url, vintage_date, is_demo)
                   VALUES (:series_id, :observation_date, :value, :unit, :frequency,
                           :published_at, :available_at, :source, :source_url,
                           :vintage_date, :is_demo)
                   ON CONFLICT(series_id, observation_date, source, vintage_date) DO UPDATE SET
                     value=excluded.value, unit=excluded.unit, frequency=excluded.frequency,
                     published_at=excluded.published_at, available_at=excluded.available_at,
                     source_url=excluded.source_url, is_demo=excluded.is_demo,
                     fetched_at=CURRENT_TIMESTAMP""",
                rows,
            )
        return len(rows)

    def add_source_observations(self, rows: list[dict]) -> int:
        if not rows:
            return 0
        before = 0
        with self.database.connect() as connection:
            before = connection.total_changes
            connection.executemany(
                """INSERT OR IGNORE INTO source_observations
                   (dataset, entity_key, field_name, observed_value, unit, source,
                    original_source, source_url, period_date, published_at,
                    available_at, batch_id, is_demo)
                   VALUES (:dataset, :entity_key, :field_name, :observed_value, :unit,
                           :source, :original_source, :source_url, :period_date,
                           :published_at, :available_at, :batch_id, :is_demo)""",
                rows,
            )
            return connection.total_changes - before

    def get_source_observations(
        self, dataset: str, entity_key: str, field_name: str | None = None,
    ) -> list[dict]:
        clauses = ["dataset = ?", "entity_key = ?"]
        params: list[object] = [dataset, entity_key]
        if field_name:
            clauses.append("field_name = ?")
            params.append(field_name)
        with self.database.connect() as connection:
            rows = connection.execute(
                f"""SELECT * FROM source_observations WHERE {' AND '.join(clauses)}
                    ORDER BY period_date DESC, fetched_at DESC""",
                params,
            ).fetchall()
        return _rows(rows)

    def register_document(self, item: dict) -> dict:
        with self.database.connect() as connection:
            connection.execute(
                """INSERT INTO documents
                   (document_id, symbol, title, document_type, report_period,
                    published_at, available_at, source, source_url, local_path,
                    file_hash, revision_of, parse_status, is_demo)
                   VALUES (:document_id, :symbol, :title, :document_type, :report_period,
                           :published_at, :available_at, :source, :source_url, :local_path,
                           :file_hash, :revision_of, :parse_status, :is_demo)
                   ON CONFLICT(document_id) DO UPDATE SET
                     title=excluded.title, document_type=excluded.document_type,
                     report_period=excluded.report_period, published_at=excluded.published_at,
                     available_at=excluded.available_at, source=excluded.source,
                     source_url=excluded.source_url, local_path=excluded.local_path,
                     file_hash=excluded.file_hash, revision_of=excluded.revision_of,
                     parse_status=excluded.parse_status, is_demo=excluded.is_demo,
                     updated_at=CURRENT_TIMESTAMP""",
                item,
            )
            row = connection.execute(
                "SELECT * FROM documents WHERE document_id = ?", (item["document_id"],)
            ).fetchone()
        return _rows([row])[0]

    def list_documents(
        self, symbol: str | None = None, document_type: str | None = None,
        available_before: str | None = None,
    ) -> list[dict]:
        clauses = ["1=1"]
        params: list[object] = []
        if symbol:
            clauses.append("symbol = ?")
            params.append(symbol.upper())
        if document_type:
            clauses.append("document_type = ?")
            params.append(document_type)
        if available_before:
            clauses.append("COALESCE(available_at, published_at, created_at) <= ?")
            params.append(available_before)
        with self.database.connect() as connection:
            rows = connection.execute(
                f"""SELECT * FROM documents WHERE {' AND '.join(clauses)}
                    ORDER BY COALESCE(published_at, created_at) DESC""",
                params,
            ).fetchall()
        return _rows(rows)

    def add_evidence_chunk(self, item: dict) -> dict:
        with self.database.connect() as connection:
            connection.execute(
                """INSERT INTO evidence_chunks
                   (evidence_id, document_id, symbol, topic, section_path, content,
                    page_no, evidence_type, published_at, available_at, source,
                    source_url, quality_score, is_demo)
                   VALUES (:evidence_id, :document_id, :symbol, :topic, :section_path,
                           :content, :page_no, :evidence_type, :published_at,
                           :available_at, :source, :source_url, :quality_score, :is_demo)
                   ON CONFLICT(evidence_id) DO UPDATE SET
                     topic=excluded.topic, section_path=excluded.section_path,
                     content=excluded.content, page_no=excluded.page_no,
                     evidence_type=excluded.evidence_type,
                     quality_score=excluded.quality_score""",
                item,
            )
            row = connection.execute(
                "SELECT * FROM evidence_chunks WHERE evidence_id = ?", (item["evidence_id"],)
            ).fetchone()
        return _rows([row])[0]

    def search_evidence_chunks(
        self, query: str, symbol: str | None = None,
        document_types: list[str] | None = None,
        available_before: str | None = None, top_k: int = 8,
    ) -> list[dict]:
        clauses = ["(e.topic LIKE ? OR e.content LIKE ? OR e.section_path LIKE ?)"]
        pattern = f"%{query}%"
        params: list[object] = [pattern, pattern, pattern]
        if symbol:
            clauses.append("e.symbol = ?")
            params.append(symbol.upper())
        if available_before:
            clauses.append("COALESCE(e.available_at, e.published_at, e.created_at) <= ?")
            params.append(available_before)
        if document_types:
            clauses.append(f"d.document_type IN ({','.join('?' for _ in document_types)})")
            params.extend(document_types)
        params.append(top_k)
        sql = f"""SELECT e.*, d.title AS document_title, d.document_type
                  FROM evidence_chunks e
                  LEFT JOIN documents d ON d.document_id = e.document_id
                  WHERE {' AND '.join(clauses)}
                  ORDER BY e.quality_score DESC, e.published_at DESC
                  LIMIT ?"""
        with self.database.connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        results = _rows(rows)
        query_terms = {term.lower() for term in query.split() if term}
        for item in results:
            text = f"{item.get('topic', '')} {item.get('section_path', '')} {item.get('content', '')}".lower()
            term_hits = sum(1 for term in query_terms if term in text)
            item["retrieval_score"] = round(
                min(1.0, float(item["quality_score"]) * 0.7 + min(term_hits, 3) * 0.1), 4
            )
        return results

    def add_quality_issue(
        self, dataset: str, entity_key: str | None, check_name: str,
        severity: str, details: dict,
    ) -> int:
        with self.database.connect() as connection:
            cursor = connection.execute(
                """INSERT INTO quality_issues
                   (dataset, entity_key, check_name, severity, details)
                   VALUES (?, ?, ?, ?, ?)""",
                (dataset, entity_key, check_name, severity, json.dumps(details, ensure_ascii=False)),
            )
            return int(cursor.lastrowid)

    def list_quality_issues(self, status: str = "open", limit: int = 100) -> list[dict]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """SELECT * FROM quality_issues WHERE status = ?
                   ORDER BY CASE severity WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,
                            detected_at DESC LIMIT ?""",
                (status, limit),
            ).fetchall()
        result = _rows(rows)
        for item in result:
            item["details"] = json.loads(item["details"])
        return result

    def create_snapshot(
        self,
        scope_type: str,
        scope_key: str,
        as_of: str,
        metadata: dict,
        *,
        payload: dict | None = None,
        query: dict | None = None,
        provider_versions: dict | None = None,
        schema_version: str = "1.0",
    ) -> str:
        """Persist an immutable, content-addressed research snapshot.

        `metadata` remains the compact manifest used by older callers.  The
        complete payload is stored separately so an Agent run can later reload
        the exact bytes of evidence it originally received.
        """
        full_payload = payload if payload is not None else metadata
        canonical_payload = json.dumps(
            full_payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
        )
        payload_digest = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()
        query_data = query or {}
        provider_data = provider_versions or {}
        envelope = json.dumps(
            {
                "payload_hash": payload_digest,
                "query": query_data,
                "provider_versions": provider_data,
                "schema_version": schema_version,
                "service_version": APP_VERSION,
            },
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
        snapshot_digest = hashlib.sha256(envelope.encode("utf-8")).hexdigest()
        snapshot_id = f"snap_{scope_type}_{scope_key.replace('.', '_')}_{snapshot_digest[:12]}"
        metadata_json = json.dumps(metadata, ensure_ascii=False, sort_keys=True, default=str)
        with self.database.connect() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO data_snapshots
                   (snapshot_id, scope_type, scope_key, as_of, payload_hash, metadata_json)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (snapshot_id, scope_type, scope_key, as_of, payload_digest, metadata_json),
            )
            connection.execute(
                """INSERT OR IGNORE INTO snapshot_payloads
                   (snapshot_id, schema_version, service_version, query_json,
                    provider_versions_json, payload_json)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    snapshot_id,
                    schema_version,
                    APP_VERSION,
                    json.dumps(query_data, ensure_ascii=False, sort_keys=True, default=str),
                    json.dumps(
                        provider_data, ensure_ascii=False, sort_keys=True, default=str
                    ),
                    canonical_payload,
                ),
            )
        return snapshot_id

    def get_snapshot(self, snapshot_id: str) -> dict | None:
        with self.database.connect() as connection:
            row = connection.execute(
                """SELECT s.snapshot_id, s.scope_type, s.scope_key, s.as_of,
                          s.payload_hash, s.created_at, p.schema_version,
                          p.service_version, p.query_json, p.provider_versions_json,
                          p.payload_json
                   FROM data_snapshots s
                   LEFT JOIN snapshot_payloads p ON p.snapshot_id = s.snapshot_id
                   WHERE s.snapshot_id = ?""",
                (snapshot_id,),
            ).fetchone()
        if not row:
            return None
        item = dict(row)
        if item.get("payload_json") is None:
            return None
        payload = json.loads(item.pop("payload_json"))
        item["query"] = json.loads(item.pop("query_json") or "{}")
        item["provider_versions"] = json.loads(item.pop("provider_versions_json") or "{}")
        item["payload"] = payload
        return item

    def record_access(
        self, request_id: str, method: str, path: str, role: str | None,
        status_code: int, duration_ms: float,
    ) -> None:
        with self.database.connect() as connection:
            connection.execute(
                """INSERT INTO access_logs
                   (request_id, method, path, role, status_code, duration_ms)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (request_id, method, path, role, status_code, duration_ms),
            )

    def create_agent_run(self, item: dict) -> dict:
        run_id = item.get("run_id") or f"run_{uuid.uuid4().hex[:16]}"
        with self.database.connect() as connection:
            snapshot = connection.execute(
                "SELECT 1 FROM data_snapshots WHERE snapshot_id = ?", (item["snapshot_id"],)
            ).fetchone()
            if not snapshot:
                raise ValueError("snapshot_id 不存在，请先获取研究快照")
            connection.execute(
                """INSERT INTO agent_runs
                   (run_id, agent_name, agent_version, model, prompt_version,
                    snapshot_id, metadata_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    run_id, item["agent_name"], item.get("agent_version"), item.get("model"),
                    item.get("prompt_version"), item["snapshot_id"],
                    json.dumps(item.get("metadata") or {}, ensure_ascii=False),
                ),
            )
            row = connection.execute("SELECT * FROM agent_runs WHERE run_id = ?", (run_id,)).fetchone()
        result = _rows([row])[0]
        result["metadata"] = json.loads(result.pop("metadata_json") or "{}")
        return result

    def create_agent_signal(self, item: dict) -> dict:
        signal_id = item.get("signal_id") or f"sig_{uuid.uuid4().hex[:16]}"
        with self.database.connect() as connection:
            run = connection.execute(
                "SELECT 1 FROM agent_runs WHERE run_id = ?", (item["run_id"],)
            ).fetchone()
            if not run:
                raise ValueError("run_id 不存在")
            connection.execute(
                """INSERT INTO agent_signals
                   (signal_id, run_id, symbol, direction, score, confidence,
                    horizon_days, thesis, claims_json, signal_time)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    signal_id, item["run_id"], item["symbol"].upper(), item["direction"],
                    item.get("score"), item.get("confidence"), item["horizon_days"],
                    item.get("thesis"), json.dumps(item.get("claims") or [], ensure_ascii=False),
                    item.get("signal_time") or datetime.now(timezone.utc).isoformat(),
                ),
            )
            row = connection.execute(
                "SELECT * FROM agent_signals WHERE signal_id = ?", (signal_id,)
            ).fetchone()
        result = _rows([row])[0]
        result["claims"] = json.loads(result.pop("claims_json"))
        return result

    def upsert_outcome(self, item: dict) -> dict:
        with self.database.connect() as connection:
            connection.execute(
                """INSERT INTO realized_outcomes
                   (signal_id, horizon_days, evaluation_date, stock_return,
                    benchmark_return, industry_return, excess_return, max_drawdown)
                   VALUES (:signal_id, :horizon_days, :evaluation_date, :stock_return,
                           :benchmark_return, :industry_return, :excess_return, :max_drawdown)
                   ON CONFLICT(signal_id, horizon_days) DO UPDATE SET
                     evaluation_date=excluded.evaluation_date,
                     stock_return=excluded.stock_return,
                     benchmark_return=excluded.benchmark_return,
                     industry_return=excluded.industry_return,
                     excess_return=excluded.excess_return,
                     max_drawdown=excluded.max_drawdown""",
                item,
            )
            row = connection.execute(
                """SELECT * FROM realized_outcomes
                   WHERE signal_id = ? AND horizon_days = ?""",
                (item["signal_id"], item["horizon_days"]),
            ).fetchone()
        return _rows([row])[0]

    def experiment_evaluation(self) -> list[dict]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """SELECT s.direction, o.horizon_days, COUNT(*) sample_count,
                          AVG(o.excess_return) avg_excess_return,
                          AVG(CASE
                                WHEN s.direction='positive' AND o.excess_return > 0 THEN 1.0
                                WHEN s.direction='negative' AND o.excess_return < 0 THEN 1.0
                                ELSE 0.0 END) hit_rate
                   FROM agent_signals s
                   JOIN realized_outcomes o ON o.signal_id = s.signal_id
                   GROUP BY s.direction, o.horizon_days
                   ORDER BY o.horizon_days, s.direction"""
            ).fetchall()
        return _rows(rows)
