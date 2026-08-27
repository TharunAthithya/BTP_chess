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
    game_mode: str = "GUIDED_TRAINING"
) -> Dict[str, Any]:
    """
    Phase 4 Integration layer.
    Acts as the gatekeeper before Gemini is called.
    """
    try:
        mode = GameMode(game_mode.upper())
    except ValueError:
        mode = GameMode.GUIDED_TRAINING

    if mode == GameMode.MATCH:
        decision = CoachDecision(
            action=CoachAction.OBSERVE,
            should_intervene=False,
            player_id=user_id,
            reason="MATCH_MODE_SILENT",
            priority=99
        )
        return {
            "decision": decision,
            "primary_skill": None,
            "supporting_habit": None,
            "events": []
        }

    eval_before_cp = analysis_result.get("evaluation_before_cp", 0)
    eval_after_cp = analysis_result.get("evaluation_after_cp", 0)

    # ChessInterpreter returns ranked primary & secondary events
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

    # No persistent history used here yet, relying on memory per-session if needed later.
    context = CoachContext(
        player_id=user_id,
        game_mode=mode,
        events=events,
        primary_skill=primary_skill,
        recent_history=[]
    )

    decision = CoachBrain.decide(context)

    logger.info(f"CoachBrain Decision: {decision.action} ({decision.reason}) - Intervene? {decision.should_intervene}")

    result = {
        "decision": decision,
        "primary_skill": primary_skill.dict() if primary_skill else None,
        "supporting_habit": supporting_habit.dict() if supporting_habit else None,
        "events": [e.model_dump() for e in events] if events else []
    }

    if decision.action == CoachAction.DEMONSTRATE:
        from coaching.demonstration_service import DemonstrationService
        trigger_event = None
        if events:
            trigger_event = events[0].event_type.value

        session = DemonstrationService.create_demonstration(
            player_id=user_id,
            original_fen=fen_before,
            trigger_event=trigger_event,
            trigger_skill=primary_skill.skill_id if primary_skill else None,
            explanation=decision.reason
        )
        result["demonstration_id"] = session.demonstration_id

    return result
