"""
Intervention Service for Phase 4 & Phase 6.

Acts as the backend gatekeeper between analysis, CoachBrain decisions,
Gemini coaching generation, and match observation evidence collection.

Enforces strict separation:
- GUIDED_TRAINING: Active coaching allowed when appropriate.
- MATCH: Silent observation only, zero Gemini calls, zero demonstrations, zero board mutations.
"""

import logging
from typing import Dict, Any, Optional

from analysis.chess_interpreter import ChessInterpreter
from coaching.models import GameMode, CoachContext, CoachDecision, CoachAction
from coaching.coach_brain import CoachBrain

logger = logging.getLogger("chess_coach_api")


def decide_intervention(
    user_id: str,
    fen_before: str,
    move_san: str,
    analysis_result: Dict[str, Any],
    game_mode: str = "GUIDED_TRAINING",
    match_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Phase 4 & 6 Integration layer.
    Determines whether a move warrants coaching intervention or silent match observation.
    """
    try:
        mode = GameMode(game_mode.upper())
    except ValueError:
        mode = GameMode.GUIDED_TRAINING

    eval_before_cp = analysis_result.get("evaluation_before_cp", 0)
    eval_after_cp = analysis_result.get("evaluation_after_cp", 0)

    # 1. Interpret move into objective ChessEvents
    event_dict = ChessInterpreter.interpret_move_ranked(
        board_before=fen_before,
        move=move_san,
        engine_before={"best_move": analysis_result.get("best_move"), "evaluation_cp": eval_before_cp},
        engine_after={"evaluation_cp": -eval_after_cp}
    )

    events = []
    if event_dict.get("primary_event"):
        events.append(event_dict["primary_event"])
    events.extend(event_dict.get("secondary_events", []))

    # 2. Retrieve primary skill for player context
    primary_skill = None
    supporting_habit = None
    try:
        from skills import get_primary_skill
        skill_data = get_primary_skill(user_id)
        if skill_data:
            primary_skill = skill_data.get("primary_skill")
            supporting_habit = skill_data.get("supporting_habit")
    except Exception as e:
        logger.warning(f"Could not retrieve primary skill for intervention gating: {e}")

    # 3. Formulate CoachContext
    context = CoachContext(
        player_id=user_id,
        game_mode=mode,
        events=events,
        primary_skill=primary_skill,
        recent_history=[]
    )

    # 4. Deterministic CoachBrain Decision
    decision = CoachBrain.decide(context)

    # 5. Strict MATCH Mode Handling
    if mode == GameMode.MATCH:
        # Enforce MATCH mode invariant guarantees
        decision = CoachDecision(
            action=CoachAction.OBSERVE,
            should_intervene=False,
            player_id=user_id,
            skill_id=primary_skill.skill_id if primary_skill else None,
            reason="MATCH_MODE_SILENT",
            priority=99
        )

        effective_match_id = match_id or analysis_result.get("match_id")
        if events and effective_match_id:
            try:
                from coaching.match_service import MatchObservationService
                for evt in events:
                    MatchObservationService.record_match_event(
                        match_id=effective_match_id,
                        player_id=user_id,
                        event_type=evt.event_type.value if hasattr(evt.event_type, "value") else str(evt.event_type),
                        severity=evt.severity.value if hasattr(evt.severity, "value") else str(evt.severity),
                        move=move_san,
                        skill_id=primary_skill.skill_id if primary_skill else None,
                        fen_before=fen_before
                    )
            except Exception as ex:
                logger.warning(f"Failed to record match observation event: {ex}")

        logger.info(f"Match Mode Silent Observation recorded for player {user_id}. Intervene? False")

        # Phase 8 Effectiveness Evidence Recording for MATCH mode
        try:
            from effectiveness.service import EffectivenessService
            if events and len(events) > 0:
                first_evt = events[0]
                evt_str = first_evt.event_type.value if hasattr(first_evt.event_type, "value") else str(first_evt.event_type)
                sev_str = first_evt.severity.value if hasattr(first_evt.severity, "value") else str(first_evt.severity)
            else:
                evt_str = "MATCH_OBSERVATION"
                sev_str = "INFO"

            EffectivenessService.record_intervention_evidence(
                player_id=user_id,
                event_type=evt_str,
                severity=sev_str,
                coach_action="OBSERVE",
                intervention_reason="MATCH_MODE_SILENT",
                intervention_occurred=False,
                gemini_called=False,
                demonstration_created=False,
                match_id=effective_match_id,
                skill_id=primary_skill.skill_id if primary_skill else None
            )
        except Exception as ex:
            logger.warning(f"Could not record effectiveness evidence for MATCH mode: {ex}")

        return {
            "decision": decision,
            "primary_skill": primary_skill.model_dump() if primary_skill else None,
            "supporting_habit": supporting_habit.model_dump() if supporting_habit else None,
            "events": [e.model_dump() for e in events] if events else [],
            "game_mode": "MATCH",
            "intervention_occurred": False
        }

    # 6. GUIDED TRAINING Mode Handling
    logger.info(f"CoachBrain Decision ({mode.value}): {decision.action} ({decision.reason}) - Intervene? {decision.should_intervene}")

    result = {
        "decision": decision,
        "primary_skill": primary_skill.model_dump() if primary_skill else None,
        "supporting_habit": supporting_habit.model_dump() if supporting_habit else None,
        "events": [e.model_dump() for e in events] if events else [],
        "game_mode": "GUIDED_TRAINING",
        "intervention_occurred": decision.should_intervene
    }

    demo_created = False
    # DEMONSTRATE action creates isolated demonstration session
    if decision.action == CoachAction.DEMONSTRATE:
        from coaching.demonstration_service import DemonstrationService
        trigger_event = None
        if events:
            trigger_event = events[0].event_type.value if hasattr(events[0].event_type, "value") else str(events[0].event_type)

        session = DemonstrationService.create_demonstration(
            player_id=user_id,
            original_fen=fen_before,
            trigger_event=trigger_event,
            trigger_skill=primary_skill.skill_id if primary_skill else None,
            explanation=decision.reason
        )
        result["demonstration_id"] = session.demonstration_id
        demo_created = True

    # Phase 8 Effectiveness Evidence Recording for GUIDED_TRAINING mode
    try:
        from effectiveness.service import EffectivenessService
        if events and len(events) > 0:
            first_evt = events[0]
            evt_str = first_evt.event_type.value if hasattr(first_evt.event_type, "value") else str(first_evt.event_type)
            sev_str = first_evt.severity.value if hasattr(first_evt.severity, "value") else str(first_evt.severity)
        else:
            evt_str = "GENERAL_OBSERVATION"
            sev_str = "INFO"
        
        # Gemini is only called for interventions if an explanation/LLM query occurs
        gemini_was_called = decision.should_intervene and (decision.action in (CoachAction.EXPLAIN, CoachAction.HINT, CoachAction.QUESTION))

        evidence_rec = EffectivenessService.record_intervention_evidence(
            player_id=user_id,
            event_type=evt_str,
            severity=sev_str,
            coach_action=decision.action.value if hasattr(decision.action, "value") else str(decision.action),
            intervention_reason=decision.reason,
            intervention_occurred=decision.should_intervene,
            gemini_called=gemini_was_called,
            demonstration_created=demo_created,
            match_id=match_id,
            skill_id=primary_skill.skill_id if primary_skill else None
        )
        result["evidence_id"] = evidence_rec.evidence_id
    except Exception as ex:
        logger.warning(f"Could not record effectiveness evidence for GUIDED_TRAINING mode: {ex}")

    return result
