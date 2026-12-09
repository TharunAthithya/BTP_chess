"""Decision and engine traces for the Developer Lab.

Two append-only tables, both bounded (30 days, row caps) and written best-effort so tracing can
never break a lesson or a game:
  * lab_engine_requests: one row per real Stockfish analyse() call (caller, limits, duration,
    candidate moves with scores, outcome, error).
  * lab_decisions: one row per decision step (exercise selected, player move, board finished,
    tutor answer, recommendation), keyed by player, session and exercise so a single decision
    can be followed end to end.
"""
import json
import logging
import sys
import time
from contextlib import closing
from datetime import datetime, timezone

import database
from services.mentor_telemetry import current_player_id

log = logging.getLogger(__name__)
ENGINE_ROWS, DECISION_ROWS, RETENTION_DAYS = 5000, 20000, 30


def initialize():
    with closing(database.get_connection()) as c, c:
        c.execute('''CREATE TABLE IF NOT EXISTS lab_engine_requests (
            id INTEGER PRIMARY KEY, at TEXT NOT NULL, caller TEXT NOT NULL, fen TEXT NOT NULL, depth INTEGER, time_limit REAL,
            multipv INTEGER, duration_ms REAL NOT NULL, outcome TEXT NOT NULL, candidates TEXT, error TEXT, fallback TEXT)''')
        c.execute('CREATE INDEX IF NOT EXISTS lab_engine_at ON lab_engine_requests(at)')
        if 'kind' not in [r[1] for r in c.execute('PRAGMA table_info(lab_engine_requests)')]:
            c.execute("ALTER TABLE lab_engine_requests ADD COLUMN kind TEXT NOT NULL DEFAULT 'analyse'")
        if 'user_id' not in [r[1] for r in c.execute('PRAGMA table_info(lab_engine_requests)')]:
            c.execute('ALTER TABLE lab_engine_requests ADD COLUMN user_id TEXT')
        c.execute('CREATE INDEX IF NOT EXISTS lab_engine_user ON lab_engine_requests(user_id, at)')
        c.execute('''CREATE TABLE IF NOT EXISTS lab_decisions (
            id INTEGER PRIMARY KEY, at TEXT NOT NULL, user_id TEXT NOT NULL, session_id TEXT, exercise_id TEXT,
            step TEXT NOT NULL, data TEXT NOT NULL)''')
        c.execute('CREATE INDEX IF NOT EXISTS lab_decisions_lookup ON lab_decisions(user_id, exercise_id, at)')


def now():
    return datetime.now(timezone.utc).isoformat()


def _write(sql, params, table, cap, retry=True):
    try:
        with closing(database.get_connection()) as c, c:
            c.execute('PRAGMA busy_timeout=200')
            c.execute(sql, params)
            if (c.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0] or 0) > cap * 1.1:
                c.execute(f"DELETE FROM {table} WHERE id IN (SELECT id FROM {table} ORDER BY id LIMIT ?)", (int(cap * 0.1),))
                c.execute(f"DELETE FROM {table} WHERE julianday(at) < julianday('now', '-{RETENTION_DAYS} days')")
    except Exception as error:  # Tracing is observational only.
        if retry and 'no such table' in str(error):
            initialize()  # A fresh database (or a test database) without the trace tables yet.
            return _write(sql, params, table, cap, retry=False)
        log.warning('Lab trace write failed: %s', error)


def caller():
    """First frame outside the engine plumbing, as module.function."""
    frame = sys._getframe(2)
    while frame and frame.f_globals.get('__name__', '').startswith(('services.engine_cache', 'services.lab_trace', 'chess.', 'contextlib')):
        frame = frame.f_back
    return f"{frame.f_globals.get('__name__', '?')}.{frame.f_code.co_name}" if frame else 'unknown'


def _candidates(board, result):
    lines = result if isinstance(result, list) else [result]
    out = []
    for line in lines[:5]:
        pv = line.get('pv') or []
        score = line.get('score')
        entry = {}
        if pv and pv[0] in board.legal_moves:
            entry['move'] = board.san(pv[0])
            entry['line'] = [m.uci() for m in pv[:6]]
        if score is not None:
            pov = score.pov(board.turn)
            entry['mate' if pov.is_mate() else 'cp'] = pov.mate() if pov.is_mate() else pov.score()
        if 'depth' in line:
            entry['depth'] = line['depth']
        out.append(entry)
    return out


def record_engine(board, limit, multipv, started, result=None, error=None, who=None, kind='analyse'):
    duration = (time.perf_counter() - started) * 1000
    try:
        if kind == 'play':
            move = getattr(result, 'move', None)
            candidates = json.dumps([{'move': board.san(move), 'line': [move.uci()], 'chosen': True}] if move else [])
        else:
            candidates = json.dumps(_candidates(board, result)) if result is not None else None
    except Exception:
        candidates = None
    _write('INSERT INTO lab_engine_requests(at,caller,fen,depth,time_limit,multipv,duration_ms,outcome,candidates,error,fallback,kind,user_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
           (now(), who or 'unknown', board.fen(), getattr(limit, 'depth', None), getattr(limit, 'time', None), multipv or 1, round(duration, 2),
            'error' if error else 'success', candidates, (type(error).__name__ + ': ' + str(error))[:300] if error else None,
            'Exception raised to the caller; no engine result was used.' if error else None, kind, current_player_id.get()),
           'lab_engine_requests', ENGINE_ROWS)


class InstrumentedEngine:
    """Transparent proxy over chess.engine.SimpleEngine that records every analyse() call."""

    def __init__(self, engine):
        self._engine = engine

    def analyse(self, board, limit, *args, **kwargs):
        who, started = caller(), time.perf_counter()
        try:
            result = self._engine.analyse(board, limit, *args, **kwargs)
        except Exception as error:
            record_engine(board, limit, kwargs.get('multipv'), started, error=error, who=who)
            raise
        record_engine(board, limit, kwargs.get('multipv'), started, result=result, who=who)
        return result

    def play(self, board, limit, *args, **kwargs):
        who, started = caller(), time.perf_counter()
        try:
            result = self._engine.play(board, limit, *args, **kwargs)
        except Exception as error:
            record_engine(board, limit, 1, started, error=error, who=who, kind='play')
            raise
        record_engine(board, limit, 1, started, result=result, who=who, kind='play')
        return result

    def __getattr__(self, name):
        return getattr(self._engine, name)


def record_decision(user_id, step, data, session_id=None, exercise_id=None):
    try:
        payload = json.dumps(data, default=str)
    except (TypeError, ValueError):
        payload = json.dumps({'unserializable': True})
    _write('INSERT INTO lab_decisions(at,user_id,session_id,exercise_id,step,data) VALUES (?,?,?,?,?,?)',
           (now(), user_id or 'unknown', session_id, exercise_id, step, payload), 'lab_decisions', DECISION_ROWS)


initialize()
