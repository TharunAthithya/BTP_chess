"""Read models for Mentor Lab. No generated percentages or synthetic player labels."""
import csv
import io
import json
import math
import os
import secrets
from datetime import datetime, timedelta, timezone
from services import mentor_telemetry
import database
from contextlib import closing

CACHES = ('engine_cache', 'general_cache', 'personalized_cache')
WINDOWS = {'24h': 1, '7d': 7, '30d': 30}


def cutoff(window, since=None):
    now = datetime.now(timezone.utc)
    if window == 'session':
        if not since:
            raise ValueError('Session start is required')
        start = datetime.fromisoformat(since.replace('Z', '+00:00'))
        if start.tzinfo is None or start > now or start < now - timedelta(days=30):
            raise ValueError('Session start must be within the last 30 days, with a timezone')
        return start.astimezone(timezone.utc).isoformat()
    if window == 'all':
        return '1970-01-01T00:00:00+00:00'
    if window not in WINDOWS:
        raise ValueError('Unknown time window')
    return (now - timedelta(days=WINDOWS[window])).isoformat()


def metric(key, name, value, unit, source, meaning, formula, sample=None, kind='measured', limitation=''):
    return dict(key=key, name=name, value=value, unit=unit, source=source, meaning=meaning,
                formula=formula, sample=sample, kind=kind if value is not None else 'unavailable', limitation=limitation)


def snapshot(user, window='7d', since=None):
    start = cutoff(window, since)
    now = datetime.now(timezone.utc).isoformat()
    with closing(database.get_connection()) as c, c:
        # Explicit read transaction makes related counts consistent.
        c.execute('BEGIN')
        rows = [dict(r) for r in c.execute('SELECT operation, COUNT(*) n, SUM(outcome=\'hit\') hits, SUM(outcome=\'error\') errors, AVG(duration_ms) mean_ms, MAX(at) last_at FROM mentor_measurements WHERE julianday(at)>=julianday(?) GROUP BY operation', (start,))]
        by_op = {r['operation']: r for r in rows}
        instrumentation = c.execute("SELECT value FROM mentor_metadata WHERE key='instrumented_at'").fetchone()[0]
        caches = []
        metrics = []
        for table in CACHES:
            count = dict(c.execute(f'SELECT COUNT(*) records, SUM(expires_at<=CURRENT_TIMESTAMP) expired FROM {table}').fetchone())
            obs = by_op.get(table, {})
            n, errors = obs.get('n', 0), obs.get('errors', 0)
            valid = n - errors
            rate = round(obs['hits'] * 100 / valid, 2) if valid else None
            label = table.replace('_', ' ').capitalize()
            caches.append(dict(name=label, records=count['records'], expired=count['expired'] or 0, requests=n, errors=errors, hits=obs.get('hits', 0)))
            metrics.append(metric(table, label+' reuse', rate, '%', 'mentor_measurements: '+table,
                'How often this cache returned saved data during a completed lookup.', '100 × hits / (hits + misses); errors excluded.', valid,
                limitation='Recorded since instrumentation was enabled; legacy cache hit counters are not used.'))
            metrics.append(metric(table+'_latency', label+' lookup', round(obs['mean_ms'], 2) if n else None, 'ms', 'mentor_measurements: '+table,
                'Average time spent reading and decoding cached data, including errors.', 'Sum of lookup durations / recorded lookups.', n))
        engine = by_op.get('stockfish', {})
        metrics.append(metric('engine_latency', 'Engine analysis time', round(engine['mean_ms'], 1) if engine else None, 'ms', 'mentor_measurements: stockfish',
            'Average recorded Stockfish analysis duration. Depth and position affect this.', 'Sum of analysis durations / recorded analyses; includes failures.', engine.get('n', 0),
            limitation='Only calls through the shared engine service are instrumented. Not a live engine availability probe.'))
        games = c.execute('SELECT COUNT(*) FROM game_history WHERE user_id=? AND julianday(played_at)>=julianday(?)', (user, start)).fetchone()[0]
        evidence = c.execute('SELECT COUNT(*) FROM skill_evidence WHERE player_id=? AND julianday(recorded_at)>=julianday(?)', (user, start)).fetchone()[0]
        event_count = c.execute('SELECT COUNT(*) FROM coaching_history_events WHERE player_id=? AND julianday(timestamp)>=julianday(?)', (user, start)).fetchone()[0]
        metrics.extend([
            metric('games', 'Saved games', games, '', 'game_history', 'Games saved for this player in the selected period.', 'Count of saved game records by played_at.'),
            metric('evidence', 'Skill observations', evidence, '', 'skill_evidence', 'Recorded positive or negative observations about chess skills.', 'Count of skill evidence records by recorded_at.'),
            metric('events', 'Coaching events', event_count, '', 'coaching_history_events', 'Recorded coaching activity; one decision can produce multiple events.', 'Count of recorded events, not unique decisions.')])
        practice = {'completed': 0, 'independent': 0, 'assisted': 0, 'reviewed': 0}
        if c.execute("SELECT 1 FROM sqlite_master WHERE name='improve_sessions'").fetchone():
            for r in c.execute("SELECT json_extract(j.value,'$.outcome') outcome, COUNT(*) n FROM improve_sessions s, json_each(CASE WHEN json_valid(s.state) THEN s.state ELSE '{}' END, '$.results') j WHERE s.user_id=? AND (?='all' OR julianday(json_extract(j.value,'$.completed_at'))>=julianday(?)) GROUP BY outcome", (user, window, start)):
                if r['outcome'] in ('independent', 'assisted', 'reviewed'):
                    practice[r['outcome']] = r['n']
                    practice['completed'] += r['n']
        metrics.append(metric('independent', 'Independent completions', practice['independent'], '', 'improve_sessions.results',
            'Completed exercises solved without hints, mistakes or a revealed solution under the practice rules.',
            'Count of saved independent outcomes by completed_at.', practice['completed'],
            limitation='Historical outcomes without timestamps appear only in all time. Completion does not prove transfer to real games.'))
        skills = [dict(r) for r in c.execute('SELECT skill_id, score, confidence, evidence_count, status, last_evidence_at FROM player_skills WHERE player_id=? ORDER BY evidence_count DESC, skill_id LIMIT 100', (user,))]
        model_method = {
            'source': 'skills/state.py · player_skills',
            'meaning': 'A weighted moving estimate of demonstrated skill. Each observation nudges the score toward its observed outcome.',
            'score': 'New score = old score + 0.15 × weight × (observation − old score). Positive observation = 100; negative observation = 40 × (1 − weight). First three observations are limited to a 10-point change. Scores are bounded to 0–100.',
            'weight': 'Weight combines severity, primary/secondary relevance, detector confidence and evaluation loss, bounded to 0.05–1.',
            'confidence': 'Positive evidence adds 0.15 × weight × (1 − confidence); negative evidence subtracts 0.15 × weight × confidence. This is a heuristic strength estimate, not statistical certainty.',
        }
        # Existing DNA counts include priors and lack provenance: never present as verified observations.
        traits = [dict(r) for r in c.execute('SELECT trait_name, value, confidence, last_updated FROM player_dna_traits WHERE user_id=? ORDER BY trait_name LIMIT 100', (user,))]
        events = [dict(r) for r in c.execute('SELECT event_id, timestamp, event_type, skill_id FROM coaching_history_events WHERE player_id=? AND julianday(timestamp)>=julianday(?) ORDER BY event_id DESC LIMIT 50', (user, start))]
        audits = [dict(r) for r in c.execute('SELECT at,action,affected FROM mentor_audit ORDER BY id DESC LIMIT 20')]
    warnings = []
    for r in rows:
        if r['errors']:
            warnings.append(f"{r['operation'].replace('_', ' ')}: {r['errors']} recorded errors in {r['n']} calls.")
    if not rows:
        warnings.append('No operational measurements in this period. Run analysis or play a game to collect data.')
    return dict(generated_at=now, window=window, from_at=start, instrumented_at=instrumentation,
        metrics=metrics, caches=caches, skills=skills, model_method=model_method, traits=traits, events=events, audits=audits, practice=practice,
        warnings=warnings, actions_enabled=actions_enabled(),
        limitations=['Operational samples are retained for 30 days; all time means retained measurements for operational metrics. Game and coaching counts use all stored history.',
            'Player skills and DNA are current model snapshots, independent of the time filter. Scores and confidence are heuristic model estimates, not measured mastery probabilities.',
            'Legacy DNA cannot distinguish seeded priors from observations. It remains experimental; no invented player archetype is assigned.',
            'Raw player text, game notation, event payloads and internal identifiers are excluded from these views and exports.',
            'Cost savings, practice fit, decision success and trends are omitted until validated measurements exist.'])


def trace(user, event_id):
    with closing(database.get_connection()) as c, c:
        selected = c.execute('SELECT session_id, related_entity_id FROM coaching_history_events WHERE event_id=? AND player_id=?', (event_id, user)).fetchone()
        if selected is None:
            return None
        entity = selected['related_entity_id']
        if entity:
            where, value = 'related_entity_id', entity
        elif selected['session_id']:
            where, value = 'session_id', selected['session_id']
        else:
            where, value = 'event_id', event_id
        result = []
        for row in c.execute(f'SELECT timestamp,event_type,skill_id,payload FROM coaching_history_events WHERE player_id=? AND {where}=? ORDER BY event_id LIMIT 200', (user, value)):
            event = dict(row)
            raw = event.pop('payload')
            try:
                payload = json.loads(raw)
            except (ValueError, TypeError):
                payload = {}
            if not isinstance(payload, dict):
                payload = {}
            facts = {}
            for key in ('intervention_occurred', 'demonstration_created', 'retry_requested', 'retry_completed'):
                if isinstance(payload.get(key), bool):
                    facts[key] = payload[key]
            for key in ('confidence', 'evaluation_loss', 'attempts', 'hints'):
                value_number = payload.get(key)
                if type(value_number) in (int, float) and math.isfinite(value_number):
                    facts[key] = value_number
            if payload.get('outcome') in ('CORRECT', 'MISSED', 'PARTIAL', 'UNKNOWN', 'independent', 'assisted', 'reviewed'):
                facts['outcome'] = payload['outcome']
            event['facts'] = facts
            result.append(event)
        return result


def actions_enabled():
    return os.getenv('MENTOR_ALLOW_MAINTENANCE') == '1' and len(os.getenv('MENTOR_ADMIN_TOKEN', '')) >= 32


def maintenance(action, confirmation, token):
    expected = os.getenv('MENTOR_ADMIN_TOKEN', '')
    if not actions_enabled() or not secrets.compare_digest(token or '', expected):
        raise PermissionError('Maintenance is disabled or the administrator token is invalid.')
    if action not in ('clear', 'cleanup') or confirmation != ('CLEAR ALL CACHES' if action == 'clear' else 'REMOVE EXPIRED CACHES'):
        raise ValueError('Exact scope confirmation is required.')
    with closing(database.get_connection()) as c, c:
        c.execute('BEGIN IMMEDIATE')
        total = 0
        for table in CACHES:
            total += c.execute(f'DELETE FROM {table}' + ('' if action == 'clear' else ' WHERE expires_at<=CURRENT_TIMESTAMP')).rowcount
        c.execute('INSERT INTO mentor_audit(at,action,affected) VALUES (?,?,?)', (datetime.now(timezone.utc).isoformat(), action, total))
    return {'affected': total}


def csv_export(data):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['metric', 'value', 'unit', 'kind', 'source', 'formula', 'sample', 'limitation', 'from', 'generated_at'])
    for m in data['metrics']:
        writer.writerow([m[k] for k in ('name', 'value', 'unit', 'kind', 'source', 'formula', 'sample', 'limitation')] + [data['from_at'], data['generated_at']])
    return output.getvalue()
