import sqlite3
from typing import Dict, List, Optional
from src.exceptions import TransientStoreError


class AuditStore:
    """SQL-backed audit repository enforcing idempotency via UNIQUE(event_id)."""

    def __init__(self, db_path: str = ":memory:"):
        self.db_path = db_path
        self._fail_next_writes = 0
        self.init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    account_id TEXT NOT NULL,
                    amount REAL NOT NULL,
                    currency TEXT NOT NULL,
                    status TEXT NOT NULL,
                    attempts INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS failed_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT,
                    reason TEXT NOT NULL,
                    attempts INTEGER NOT NULL
                )
                """
            )
            conn.commit()

    def inject_transient_failures(self, count: int) -> None:
        """Test helper to simulate N consecutive transient DB failures."""
        self._fail_next_writes = count

    def record_processed_event(self, event: Dict, attempts: int) -> bool:
        """
        Inserts an audit row atomically.
        Returns True if inserted, False if duplicate (blocked by UNIQUE constraint).
        """
        if self._fail_next_writes > 0:
            self._fail_next_writes -= 1
            raise TransientStoreError("Simulated transient database timeout")

        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO audit_logs (event_id, account_id, amount, currency, status, attempts)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    event["event_id"],
                    event["account_id"],
                    float(event["amount"]),
                    event["currency"],
                    "PROCESSED",
                    attempts,
                ),
            )
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            conn.rollback()
            return False
        finally:
            conn.close()

    def record_failure(self, event_id: Optional[str], reason: str, attempts: int) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO failed_events (event_id, reason, attempts) VALUES (?, ?, ?)",
                (event_id, reason, attempts),
            )
            conn.commit()

    def count_audit_records(self, event_id: str) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM audit_logs WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            return int(row["cnt"])

    def get_failed_events(self) -> List[Dict]:
        with self._connect() as conn:
            rows = conn.execute("SELECT event_id, reason, attempts FROM failed_events").fetchall()
            return [dict(r) for r in rows]
