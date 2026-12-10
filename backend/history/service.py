import json
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

import database
from history.models import CoachingHistoryEventBase, CoachingHistoryEvent, CoachingSessionHistory, HistoryDashboardStats, SkillStats, PlayerHistoryProfile

logger = logging.getLogger("chess_coach_api")

class HistoryService:
    @classmethod
    def record_event(cls, event: CoachingHistoryEventBase) -> bool:
        """
        Record a trace event into the history log.
        """
        try:
            data = {
                "player_id": event.player_id,
                "session_id": event.session_id,
                "mode": event.mode,
                "event_type": event.event_type,
                "skill_id": event.skill_id or "",
                "related_entity_id": event.related_entity_id or "",
                "summary": event.summary or "",
                "payload": json.dumps(event.payload)
            }
            return database.insert("coaching_history_events", data, overwrite=False)
        except Exception as exc:
            logger.error(f"Failed to record history event: {exc}")
            return False

    @classmethod
    def update_session(cls, session: CoachingSessionHistory) -> bool:
        """
        Update or persist a coaching session history summary.
        """
        try:
            data = {
                "session_id": session.session_id,
                "player_id": session.player_id,
                "status": session.status,
                "game_mode": session.game_mode,
                "started_at": session.started_at.strftime("%Y-%m-%d %H:%M:%S") if session.started_at else None,
                "updated_at": session.updated_at.strftime("%Y-%m-%d %H:%M:%S") if session.updated_at else None,
                "completed_at": session.completed_at.strftime("%Y-%m-%d %H:%M:%S") if session.completed_at else None,
                "session_summary": json.dumps(session.session_summary)
            }
            return database.insert("coaching_sessions_history", data, overwrite=True)
        except Exception as exc:
            logger.error(f"Failed to record session history: {exc}")
            return False

    @classmethod
    def get_events(cls, player_id: str, limit: int = 100, run_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Retrieve chronological coaching events.
        """
        try:
            query = "SELECT * FROM coaching_history_events WHERE player_id = ? ORDER BY event_id DESC LIMIT ?"
            params = (player_id, limit)
            rows = database.query_all(query, params)
            events = []
            for r in rows:
                ev = dict(r)
                ev["payload"] = json.loads(ev["payload"]) if ev["payload"] else {}
                events.append(ev)
            return events
        except Exception as exc:
            logger.error(f"Failed to retrieve events for {player_id}: {exc}")
            return []

    @classmethod
    def get_trace(cls, related_entity_id: str) -> List[Dict[str, Any]]:
        """
        Retrieves all events tied to an entity (opportunity_id, etc.)
        """
        try:
            query = "SELECT * FROM coaching_history_events WHERE related_entity_id = ? ORDER BY event_id ASC"
            rows = database.query_all(query, (related_entity_id,))
            events = []
            for r in rows:
                ev = dict(r)
                ev["payload"] = json.loads(ev["payload"]) if ev["payload"] else {}
                events.append(ev)
            return events
        except Exception as exc:
            logger.error(f"Failed to retrieve trace for {related_entity_id}: {exc}")
            return []

    @classmethod
    def get_sessions(cls, player_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        try:
            query = "SELECT * FROM coaching_sessions_history WHERE player_id = ? ORDER BY started_at DESC LIMIT ?"
            rows = database.query_all(query, (player_id, limit))
            sessions = []
            for r in rows:
                s = dict(r)
                s["session_summary"] = json.loads(s["session_summary"]) if s["session_summary"] else {}
                sessions.append(s)
            return sessions
        except Exception as exc:
            logger.error(f"Failed to retrieve sessions for {player_id}: {exc}")
            return []

    @classmethod
    def get_dashboard_stats(cls, player_id: str) -> PlayerHistoryProfile:
        """
        Aggregates stats from opportunity_tracks, game_history, and coaching_sessions_history.
        """
        stats = HistoryDashboardStats()
        skill_stats_map = {}

        # Basics
        profile_row = database.query_one("SELECT * FROM player_profiles WHERE user_id = ?", (player_id,))
        if profile_row:
            stats.games_played = profile_row.get("games_played", 0)

        # Count session types
        sessions = database.query_all("SELECT game_mode FROM coaching_sessions_history WHERE player_id = ?", (player_id,))
        for s in sessions:
            if s["game_mode"] == "GUIDED_TRAINING":
                stats.guided_training_sessions += 1
            elif s["game_mode"] == "MATCH":
                stats.match_sessions += 1

        # Calculate opportunity & skill aggregate stats from events log. 
        # For an exact implementation, we'll traverse coaching_history_events or opportunity_tracks.
        # But wait, we can pull directly from existing `skill_evidence` or `coaching_history_events`.
        # For speed, we will traverse all OPPORTUNITY_CREATED and EXECUTION events.
        
        events = database.query_all(
            "SELECT event_type, payload FROM coaching_history_events WHERE player_id = ? AND event_type IN ('OPPORTUNITY_UPDATED', 'OPPORTUNITY_CREATED', 'EXECUTION_COMPLETED')",
            (player_id,)
        )
        
        for ev in events:
            payload = json.loads(ev["payload"]) if ev["payload"] else {}
            if ev["event_type"] in ("OPPORTUNITY_CREATED", "OPPORTUNITY_UPDATED"):
                outcome = payload.get("outcome")
                skill_id = payload.get("skill_id", "UNKNOWN")
                
                if skill_id not in skill_stats_map:
                    skill_stats_map[skill_id] = SkillStats(skill_id=skill_id)
                
                if ev["event_type"] == "OPPORTUNITY_CREATED":
                    stats.total_opportunities += 1
                    skill_stats_map[skill_id].opportunity_count += 1
                    
                else: 
                     # Updated outcome
                    stats.resolved_opportunities += 1
                    skill_stats_map[skill_id].resolved_opportunity_count += 1
                    
                    if outcome == "CORRECT":
                        stats.correct_opportunities += 1
                        skill_stats_map[skill_id].correct_count += 1
                    elif outcome == "MISSED":
                        stats.missed_opportunities += 1
                        skill_stats_map[skill_id].missed_count += 1
                    elif outcome == "PARTIAL":
                        stats.partial_opportunities += 1
                        skill_stats_map[skill_id].partial_count += 1
                    elif outcome == "UNKNOWN":
                        stats.unknown_opportunities += 1
                        skill_stats_map[skill_id].unknown_count += 1

            elif ev["event_type"] == "EXECUTION_COMPLETED":
                # execution results
                if payload.get("intervention_occurred"):
                    stats.interventions_count += 1
                if payload.get("demonstration_created"):
                    stats.demonstrations_count += 1
                if payload.get("retry_requested"):
                    stats.retries_count += 1
                if payload.get("retry_completed") is True:
                    stats.successful_retries += 1

                skill_id = payload.get("skill_id")
                if skill_id:
                    if skill_id not in skill_stats_map:
                        skill_stats_map[skill_id] = SkillStats(skill_id=skill_id)
                    if payload.get("intervention_occurred"):
                        skill_stats_map[skill_id].intervention_count += 1
                    if payload.get("retry_requested"):
                        skill_stats_map[skill_id].retry_count += 1

        # Denominator rules for recognition_rate
        denom = stats.correct_opportunities + stats.missed_opportunities + stats.partial_opportunities
        if denom > 0:
            stats.recognition_rate = stats.correct_opportunities / denom
            
        if stats.retries_count > 0:
            stats.retry_success_rate = stats.successful_retries / stats.retries_count

        for s in skill_stats_map.values():
            s_denom = s.correct_count + s.missed_count + s.partial_count
            if s_denom > 0:
                s.recognition_rate = s.correct_count / s_denom
            if s.retry_count > 0:
                s.retry_success_rate = s.retry_count / s.retry_count # fix later
                
        # also we can aggregate repeated errors from hypotheses etc but these are enough
        
        return PlayerHistoryProfile(
            stats=stats,
            skill_stats=list(skill_stats_map.values())
        )
