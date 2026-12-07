import logging
from typing import Dict, Any, List
from fastapi import APIRouter, HTTPException, Header, Depends, Request
from api.auth import resolve_token
from api.lab_endpoints import require_admin

import database
from training.weakness_repository import get_all_weaknesses, get_weakness, create_weakness
from training.session_service import start_training_session, get_active_session
from training.queue_manager import ensure_positions_for_objective
from training.adaptive_engine import evaluate_attempt

logger = logging.getLogger("training_endpoints")
router = APIRouter(prefix="/api/training", tags=["Adaptive Training"])


def get_current_user(request: Request, x_user_id: str = Header(default="", alias="X-User-Id"),
                     authorization: str = Header(default="")) -> str:
    """Resolve identity from a revocable session. The header is only a consistency check."""
    account = resolve_token(authorization[7:]) if authorization.startswith("Bearer ") else None
    if not account:
        raise HTTPException(401, "Please log in.")
    if x_user_id and x_user_id != account["id"]:
        raise HTTPException(403, "This is another player's account.")
    return account["id"]


@router.get("/weaknesses", response_model=List[Dict[str, Any]])
async def api_get_weaknesses(user_id: str = Depends(get_current_user)):
    """Gets all weaknesses for the user (cards for the dashboard)."""
    return get_all_weaknesses(user_id)


@router.post("/weaknesses/{weakness_id}/practice")
async def api_start_practice(weakness_id: int, user_id: str = Depends(get_current_user)):
    """Starts a new adaptive session for a given weakness."""
    try:
        session_info = start_training_session(user_id, weakness_id)
        return session_info
    except Exception as e:
        logger.error(f"Error starting practice: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/sessions/{session_id}/current")
async def api_get_current_position(session_id: str, user_id: str = Depends(get_current_user)):
    """
    Returns the current training position for this session.
    Idempotent: if a position is already SERVED for this session, returns it again.
    This prevents React StrictMode double-mount from consuming two positions.
    """
    session = get_active_session(session_id)
    if session["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Unauthorized")

    objective = database.query_one("SELECT * FROM training_objectives WHERE session_id = ?", (session_id,))
    if not objective:
        raise HTTPException(status_code=404, detail="Objective not found")

    # IDEMPOTENCY: If there's already a SERVED position for this session, return it again.
    # This handles React StrictMode double-effects and page refreshes gracefully.
    if session.get("current_position_id"):
        existing_pos = database.query_one(
            "SELECT * FROM training_positions WHERE id = ? AND status = 'SERVED'",
            (session["current_position_id"],)
        )
        if existing_pos:
            analysis = database.query_one("SELECT * FROM position_analysis WHERE position_id = ?", (existing_pos["id"],))
            return {
                "position": dict(existing_pos),
                "analysis": dict(analysis) if analysis else None
            }

    # No current position or it was completed — dequeue a new READY position
    pos = database.query_one(
        "SELECT * FROM training_positions WHERE objective_id = ? AND status = 'READY' LIMIT 1",
        (objective["id"],)
    )

    if pos:
        # Mark served and associate with session
        database.update("training_positions", {"status": "SERVED"}, "id = ?", (pos["id"],))
        database.update("adaptive_training_sessions", {"current_position_id": pos["id"]}, "id = ?", (session_id,))

        analysis = database.query_one("SELECT * FROM position_analysis WHERE position_id = ?", (pos["id"],))

        # Replenish the queue in background
        ensure_positions_for_objective(objective["id"])

        return {
            "position": dict(pos),
            "analysis": dict(analysis) if analysis else None
        }
    else:
        # Queue empty — trigger generation
        ensure_positions_for_objective(objective["id"])
        return {"status": "GENERATING", "message": "Positions are being analyzed by Stockfish. Please wait."}


@router.post("/sessions/{session_id}/attempts")
async def api_submit_attempt(
    session_id: str, 
    payload: Dict[str, Any], 
    user_id: str = Depends(get_current_user)
):
    """
    Player makes a move during a scenario.
    Expected payload: {"position_id": str, "player_move_san": str, "thinking_time": float, "hints_used": int}
    """
    session = get_active_session(session_id)
    if session["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Unauthorized")
        
    pos_id = payload.get("position_id")
    move_san = payload.get("player_move_san")
    time_spent = payload.get("thinking_time", 5.0)
    hints = payload.get("hints_used", 0)
    
    if not pos_id or not move_san:
        raise HTTPException(status_code=400, detail="Missing position_id or player_move_san")
        
    try:
        res = evaluate_attempt(user_id, session_id, pos_id, move_san, time_spent, hints)
        return res
    except Exception as e:
        logger.error(f"Error evaluating attempt: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sessions/{session_id}/hint")
async def api_get_hint(session_id: str, user_id: str = Depends(get_current_user)):
    """Provides a dynamic hint based on the best engine line."""
    session = get_active_session(session_id)
    if session["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Unauthorized")
        
    if not session.get("current_position_id"):
        return {"hint": "Look for forcing moves (checks, captures, threats)."}
        
    pos = database.query_one(
        "SELECT * FROM training_positions WHERE id = ?",
        (session["current_position_id"],)
    )
    if not pos:
        return {"hint": "Focus on finding a forcing move that wins material!"}
        
    from services.engine_cache import get_or_analyze_position
    eval_data = get_or_analyze_position(pos["fen"], depth=15)
    best_move_san = eval_data.get("best_move", "")
    
    if not best_move_san:
        return {"hint": "Look for forcing moves (checks, captures, threats)."}
        
    piece_map = {'N':'Knight', 'B':'Bishop', 'R':'Rook', 'Q':'Queen', 'K':'King'}
    piece = "Pawn"
    if best_move_san[0] in piece_map:
        piece = piece_map[best_move_san[0]]
        
    hint_text = f"Consider moving your {piece}. Look carefully at the squares it controls."
    return {"hint": hint_text}

@router.post("/test-inject-weakness", dependencies=[Depends(require_admin)])
async def api_test_inject_weakness(user_id: str = Depends(get_current_user)):
    """TEST ONLY: Injects a fake weakness to build the E2E without playing a whole bad game."""
    w_id = create_weakness(user_id, "Tactical Awareness", "Missed Knight Fork", "HIGH")
    return {"status": "success", "weakness_id": w_id}
