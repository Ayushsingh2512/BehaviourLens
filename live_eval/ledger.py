"""Keep a shared, conservative per-provider ledger of dispatched attempts."""

import sqlite3
import time
from contextlib import closing
from pathlib import Path

from live_eval.catalog import Blocked


class Ledger:
    def __init__(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(self.connect()) as connection:
            connection.executescript("""
            CREATE TABLE IF NOT EXISTS attempts(
              id INTEGER PRIMARY KEY, provider TEXT NOT NULL, phase TEXT NOT NULL,
              at REAL NOT NULL, tokens INTEGER NOT NULL, outcome TEXT,
              observed_tokens INTEGER);
            CREATE INDEX IF NOT EXISTS calls_by_provider ON attempts(provider,at);
            CREATE TABLE IF NOT EXISTS state(
              provider TEXT PRIMARY KEY, until REAL NOT NULL, failures INTEGER NOT NULL);
            """)

    def connect(self):
        return sqlite3.connect(self.path, timeout=10, isolation_level=None)

    def daily_room(self, provider, limits, sizes, now=None):
        now = time.time() if now is None else now
        with closing(self.connect()) as c:
            calls, tokens = c.execute(
                "SELECT count(*),coalesce(sum(tokens),0) FROM attempts WHERE provider=? AND at>=?",
                (provider, int(now // 86400) * 86400),
            ).fetchone()
        return (
            calls + len(sizes) <= limits["rpd"] and tokens + sum(sizes) <= limits["tpd"]
        )

    def reserve(self, provider, phase, tokens, limits, now=None):
        now = time.time() if now is None else now
        with closing(self.connect()) as c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute(
                "SELECT until FROM state WHERE provider=?", (provider,)
            ).fetchone()
            if row and row[0] > now:
                raise Blocked("Provider cooldown is active")
            for since, requests, bound in (
                (now - 60, limits["rpm"], limits["tpm"]),
                (int(now // 86400) * 86400, limits["rpd"], limits["tpd"]),
            ):
                count, reserved = c.execute(
                    "SELECT count(*),coalesce(sum(tokens),0) FROM attempts WHERE provider=? AND at>?",
                    (provider, since),
                ).fetchone()
                if count >= requests or reserved + tokens > bound:
                    raise Blocked("Provider request or token budget reached")
            cursor = c.execute(
                "INSERT INTO attempts(provider,phase,at,tokens) VALUES (?,?,?,?)",
                (provider, phase, now, tokens),
            )
            c.commit()
            return cursor.lastrowid

    def outcome(self, attempt, provider, status, tokens=None, retry_after=0):
        with closing(self.connect()) as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute(
                "UPDATE attempts SET outcome=?, observed_tokens=?, tokens=max(tokens,coalesce(?,0)) WHERE id=?",
                (status, tokens, tokens, attempt),
            )
            last = c.execute(
                "SELECT failures,until FROM state WHERE provider=?", (provider,)
            ).fetchone() or (0, 0)
            failures = 0 if status == "200" else last[0] + 1
            delay = max(retry_after, 120 if failures >= 5 else 0)
            c.execute(
                """INSERT INTO state VALUES(?,?,?) ON CONFLICT(provider)
                         DO UPDATE SET until=excluded.until,failures=excluded.failures""",
                (
                    provider,
                    max(last[1], time.time() + delay) if delay else last[1],
                    failures,
                ),
            )
            c.commit()

    def summary(self, provider):
        with closing(self.connect()) as c:
            rows = c.execute(
                "SELECT coalesce(outcome,'uncertain'),count(*),sum(tokens),sum(observed_tokens) FROM attempts WHERE provider=? GROUP BY outcome",
                (provider,),
            ).fetchall()
            blocked = c.execute(
                "SELECT until FROM state WHERE provider=?", (provider,)
            ).fetchone()
        return {
            "provider": provider,
            "cooldown_until": blocked[0] if blocked else None,
            "attempts": [
                dict(
                    outcome=r[0], count=r[1], reserved_tokens=r[2], observed_tokens=r[3]
                )
                for r in rows
            ],
        }
