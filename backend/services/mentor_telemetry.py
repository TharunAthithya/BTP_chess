"""Persistent, payload-free measurements. Observability must not break gameplay."""
import functools
import logging
import time
from contextvars import ContextVar
from datetime import datetime, timezone
import database
from contextlib import closing


# Set only after the bearer token has been resolved by the API boundary.
current_player_id = ContextVar('current_player_id', default=None)


def initialize():
    with closing(database.get_connection()) as c, c:
        c.execute('CREATE TABLE IF NOT EXISTS mentor_measurements (id INTEGER PRIMARY KEY, at TEXT NOT NULL, operation TEXT NOT NULL, outcome TEXT NOT NULL, duration_ms REAL NOT NULL, user_id TEXT)')
        if 'user_id' not in [column[1] for column in c.execute('PRAGMA table_info(mentor_measurements)')]:
            c.execute('ALTER TABLE mentor_measurements ADD COLUMN user_id TEXT')
        c.execute('CREATE INDEX IF NOT EXISTS mentor_measurement_time ON mentor_measurements(at, operation)')
        c.execute('CREATE INDEX IF NOT EXISTS mentor_measurement_user ON mentor_measurements(user_id, operation, at)')
        c.execute('CREATE TABLE IF NOT EXISTS mentor_audit (id INTEGER PRIMARY KEY, at TEXT NOT NULL, action TEXT NOT NULL, affected INTEGER NOT NULL)')
        c.execute('CREATE TABLE IF NOT EXISTS mentor_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
        c.execute("INSERT OR IGNORE INTO mentor_metadata VALUES ('instrumented_at', ?)", (datetime.now(timezone.utc).isoformat(),))
        c.execute("INSERT OR IGNORE INTO mentor_metadata VALUES ('player_cache_attribution_started_at', ?)",
                  (datetime.now(timezone.utc).isoformat(),))


def record(operation, outcome, duration):
    try:
        with closing(database.get_connection()) as c, c:
            c.execute('PRAGMA busy_timeout=100')
            c.execute("DELETE FROM mentor_measurements WHERE at < strftime('%Y-%m-%dT%H:%M:%S', 'now', '-30 days')")
            c.execute('INSERT INTO mentor_measurements(at,operation,outcome,duration_ms,user_id) VALUES (?,?,?,?,?)',
                      (datetime.now(timezone.utc).isoformat(), operation, outcome, duration, current_player_id.get()))
    except Exception:
        logging.getLogger(__name__).exception('Telemetry write failed')


def measured(operation, cache=False):
    def decorate(fn):
        @functools.wraps(fn)
        def wrapped(*args, **kwargs):
            start = time.perf_counter()
            outcome = 'error'
            try:
                result = fn(*args, **kwargs)
                outcome = ('hit' if result is not None else 'miss') if cache else 'success'
                return result
            finally:
                record(operation, outcome, (time.perf_counter() - start) * 1000)
        return wrapped
    return decorate


initialize()
