import logging
import os
import uuid
import asyncio
import threading
import time
from collections import deque
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from api.auth import router as auth_router, resolve_token

from api.schemas import (
    AIMoveRequest, AIMoveResponse,
    AnalyzeMoveRequest, AnalyzeMoveResponse, GameReviewRequest, GameReviewResponse,
    TrainingChatRequest, TrainingChatResponseSchema, LearningExplainRequest, LearningExplainResponse
)
from analysis.move_analyzer import analyze_move
from analysis.ai_move import calculate_ai_move
from analysis.game_review import parse_pgn_or_moves, analyze_game_moves, compute_game_metrics
from analysis.turning_points import detect_turning_points
from analysis.training_coach import handle_training_chat, explain_all_candidate_moves
from coaching.gemini_coach import generate_coaching_explanation, generate_game_review_summaries
from services.engine_runtime import EngineUnavailable, EngineBusy
from services.mentor_telemetry import current_player_id

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("chess_coach_api")

app = FastAPI(
    title="AI Chess Coaching Prototype API",
    description="Backend API for interactive Stockfish analysis and Gemini coaching feedback.",
    version="1.0.0",
)

# CORS Configuration
origins = [origin.strip() for origin in os.environ.get(
    "AURA_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"
).split(",") if origin.strip()]



from api.history_endpoints import router as history_router
app.include_router(auth_router)
app.include_router(history_router)

from api.training_endpoints import router as training_router
app.include_router(training_router)
from api.improve_endpoints import router as improve_router
app.include_router(improve_router)
from api.learn_endpoints import router as learn_router
app.include_router(learn_router)
from api.mentor_endpoints import router as mentor_router
app.include_router(mentor_router)
from api.profile_endpoints import router as profile_router
app.include_router(profile_router)
from api.lab_endpoints import router as lab_router
app.include_router(lab_router)
from api.owner_endpoints import router as owner_router
app.include_router(owner_router)

from services import engine_runtime, game_import
app.router.add_event_handler("startup", game_import.resume)

import re
from fastapi import Request
from fastapi.responses import JSONResponse

analysis_slot = threading.BoundedSemaphore(1)
auth_slot = threading.BoundedSemaphore(1)
auth_attempts = deque()
auth_lock = threading.Lock()


ANALYSIS_QUEUE_SECONDS = 40   # a long game review can take over half a minute
MAX_WAITING = 20
analysis_waiting = 0


async def analysis_turn():
    """Wait for the analysis slot without blocking other requests. False when the queue is full or too slow."""
    global analysis_waiting
    if analysis_slot.acquire(blocking=False):
        return True
    if analysis_waiting >= MAX_WAITING:
        return False
    analysis_waiting += 1
    try:
        deadline = time.monotonic() + ANALYSIS_QUEUE_SECONDS
        while time.monotonic() < deadline:
            await asyncio.sleep(.1)
            if analysis_slot.acquire(blocking=False):
                return True
        return False
    finally:
        analysis_waiting -= 1


async def request_body_budget(request: Request, call_next):
    if request.method in ("POST", "PUT", "PATCH"):
        chunks = []
        size = 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > 256 * 1024:
                return JSONResponse(status_code=413, content={"detail": "Request exceeds the beta's 256 KiB limit."})
            chunks.append(chunk)
        request._body = b"".join(chunks)
    return await call_next(request)


@app.middleware("http")
async def authentication_budget(request: Request, call_next):
    if request.method != "POST" or request.url.path not in ('/api/auth/login', '/api/auth/signup', '/api/auth/reset', '/api/auth/recovery-code'):
        return await call_next(request)
    with auth_lock:
        now = time.monotonic()
        while auth_attempts and auth_attempts[0] < now - 60:
            auth_attempts.popleft()
        if len(auth_attempts) >= 30:
            return JSONResponse(status_code=429, content={"detail": "Too many sign-in attempts. Please wait a minute."},
                                headers={"Retry-After": "60"})
        auth_attempts.append(now)
    if not auth_slot.acquire(blocking=False):
        return JSONResponse(status_code=503, content={"detail": "Sign-in is busy. Please retry shortly."},
                            headers={"Retry-After": "2"})
    try:
        return await call_next(request)
    finally:
        auth_slot.release()


@app.exception_handler(EngineUnavailable)
async def engine_unavailable(request, error):
    return JSONResponse(status_code=503, content={"detail": str(error)}, headers={"Retry-After": "2"})

@app.middleware("http")
async def security_boundary_middleware(request: Request, call_next):
    path = request.url.path
    player_id = None
    if request.method == "OPTIONS":
         return await call_next(request)
    if path.startswith('/api/') and path not in ('/api/health', '/api/lab/status') and not path.startswith('/api/auth/'):
        # Legacy research endpoints use opaque IDs without owner checks. Keep them unavailable
        # to beta accounts until they have explicit per-resource authorization.
        allowed = ('/api/ai/move', '/api/analyze-move', '/api/review-game',
                   '/api/learning/explain-all-moves', '/api/player/', '/api/players/',
                   '/api/learn/', '/api/improve/', '/api/profile', '/api/training/')
        if path.startswith(('/api/lab/', '/api/mentor/', '/api/owner/')):
            return await call_next(request)  # Each Lab/Owner router enforces its own access gate.
        if not path.startswith(allowed):
            return JSONResponse(status_code=404, content={'detail': 'This API is unavailable in the beta.'})
        auth = request.headers.get('Authorization', '')
        account = resolve_token(auth[7:]) if auth.startswith('Bearer ') else None
        if not account:
            return JSONResponse(status_code=401, content={'detail': 'Please log in.'})
        player_id = account['id']
        request.state.user_id = player_id
        header_id = request.headers.get('X-User-Id')
        match = re.search(r'/api/players?/([^/]+)', path)
        if (header_id and header_id != player_id) or (match and match.group(1) != player_id):
            return JSONResponse(status_code=403, content={'detail': 'This is another player’s account.'})
        if request.method in ('POST', 'PUT', 'PATCH'):
            try:
                body = await request.json()
            except ValueError:
                body = None
            # The supported gameplay routes accept a player id in their JSON body.
            if isinstance(body, dict) and any(body.get(key) not in (None, player_id)
                                                for key in ('user_id', 'player_id')):
                return JSONResponse(status_code=403, content={'detail': 'This is another player’s account.'})
            if isinstance(body, dict):
                # Legacy handlers have shared default IDs. Bind omitted IDs to this session.
                body.update(user_id=player_id, player_id=player_id)
                import json
                request._body = json.dumps(body).encode()
    uses_engine = request.method == "POST" and path.startswith((
        '/api/ai/', '/api/analyze-move', '/api/review-game',
        '/api/learning/', '/api/learn/', '/api/improve/', '/api/training/', '/api/profile/check-move'))
    needs_slot = uses_engine and path != '/api/ai/move'   # replies queue in their own engine lane
    if needs_slot and not await analysis_turn():
        return JSONResponse(status_code=503, content={"detail": "Analysis is busy. Please retry shortly."},
                            headers={"Retry-After": "2"})
    identity_context = current_player_id.set(player_id)
    if uses_engine:
        engine_runtime.live_use(True)
    try:
        return await call_next(request)
    finally:
        current_player_id.reset(identity_context)
        if uses_engine:
            engine_runtime.live_use(False)
        if needs_slot:
            analysis_slot.release()



@app.get("/api/health", status_code=status.HTTP_200_OK)
def health_check():
    """
    Minimal health check endpoint.
    Does not run chess engine or LLM calls.
    """
    return {"status": "ok"}


@app.post(
    "/api/ai/move",
    response_model=AIMoveResponse,
    status_code=status.HTTP_200_OK,
)
def get_ai_move_endpoint(request: AIMoveRequest):
    """
    Fast AI move generation endpoint.
    Executes Stockfish candidate move selection in ~50-200ms without blocking on LLM coaching.
    """
    try:
        result = calculate_ai_move(
            fen=request.fen,
            user_id=request.user_id or "default_user",
            evaluate=request.evaluate,
        )
        return result
    except EngineUnavailable as error:
        raise HTTPException(503, str(error), headers={"Retry-After": "2"}) from error
    except Exception as exc:
        logger.exception("Unexpected error in AI move endpoint")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate AI move."
        )


@app.get("/api/player/{user_id}/adaptive-strength", status_code=status.HTTP_200_OK)
def get_adaptive_strength(user_id: str):
    """Returns the persisted estimate used for the player's next AI game."""
    from services.adaptive_strength import get_strength_profile
    return get_strength_profile(user_id)


@app.post(
    "/api/analyze-move",
    response_model=AnalyzeMoveResponse,
    status_code=status.HTTP_200_OK,
)
def analyze_and_coach(request: AnalyzeMoveRequest):
    """
    Processes FEN and a played move in SAN, performs engine analysis using Stockfish,
    and returns an AI coach explanation powered by Gemini.
    """
    # 1. Run Stockfish Analysis
    try:
        analysis_result = analyze_move(request.fen, request.move)
    except ValueError as val_err:
        # Matches FEN, SAN, and illegal moves
        err_msg = str(val_err)
        logger.warning(f"Validation failure for FEN/move: {err_msg}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=err_msg
        )
    except FileNotFoundError as fnf_err:
        logger.error(f"Missing Stockfish executable: {fnf_err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Chess engine service is temporarily misconfigured (missing executable)."
        )
    except EngineUnavailable as error:
        raise HTTPException(503, str(error), headers={"Retry-After": "2"}) from error
    except RuntimeError as run_err:
        logger.error(f"Stockfish execution failure: {run_err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Chess engine analysis failed to start or execute."
        )
    except Exception as exc:
        logger.exception("Unexpected error in chess engine analysis phase")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during move analysis."
        )

    # 2. Phase 4 & 6 Intervention Gating & Match Observation
    try:
        user_id = getattr(request, "user_id", "default_user") or "default_user"
        game_mode = getattr(request, "game_mode", "GUIDED_TRAINING") or "GUIDED_TRAINING"
        match_id = getattr(request, "match_id", None)

        from coaching.intervention_service import decide_intervention
        intervention = decide_intervention(
            user_id=user_id,
            fen_before=request.fen,
            move_san=request.move,
            analysis_result=analysis_result,
            game_mode=game_mode,
            match_id=match_id
        )

        decision = intervention["decision"]
        
        # Phase 14 History Tap: Log Coach Decision and Pipeline Events
        try:
            from history.service import HistoryService
            from history.models import CoachingHistoryEventBase
            import json

            # Map the event over
            try:
                events = intervention.get("events", [])
                skill_data = intervention.get("primary_skill", {})
                skill_id_val = skill_data.get("skill_id") if skill_data else ""
                
                if not skill_id_val and events and len(events) > 0:
                     skill_id_val = events[0].get("event_type", "UNKNOWN")
                     
                safe_decision = {}
                if hasattr(decision, 'model_dump'):
                    safe_decision = decision.model_dump()
                
                HistoryService.record_event(CoachingHistoryEventBase(
                    player_id=user_id,
                    session_id=match_id or "default_session",
                    mode=game_mode,
                    event_type="COACHBRAIN_DECISION",
                    skill_id=skill_id_val,
                    related_entity_id="",
                    summary=f"Action: {decision.action.value if hasattr(decision.action, 'value') else str(decision.action)}",
                    payload={"decision": safe_decision, "intervention_occurred": intervention.get("intervention_occurred", False)}
                ))
                
                # Also log EXECUTION_COMPLETED immediately for simple observability (so the trace has an execution node)
                HistoryService.record_event(CoachingHistoryEventBase(
                    player_id=user_id,
                    session_id=match_id or "default_session",
                    mode=game_mode,
                    event_type="EXECUTION_COMPLETED",
                    skill_id=skill_id_val,
                    related_entity_id="",
                    summary="Completed Execution",
                    payload={"intervention_occurred": intervention.get("intervention_occurred", False), "coach_action": decision.action.value if hasattr(decision.action, 'value') else str(decision.action)}
                ))
                
            except Exception as e:
                logger.warning(f"History Tap failed: {e}")
        except Exception:
            pass

        if decision.action.value == "OBSERVE":
            # OBSERVE path - do not call Gemini, return Stockfish fallback immediately
            from coaching.gemini_coach import build_stockfish_fallback_explanation
            coaching_result = build_stockfish_fallback_explanation(analysis_result, difficulty=request.difficulty, note="Coach observes")
        else:
            # INTERVENE path - Pass context to Gemini
            analysis_result["intervention_context"] = {
                "action": decision.action.value,
                "reason": decision.reason,
                "primary_skill": intervention["primary_skill"],
                "supporting_habit": intervention["supporting_habit"]
            }

            from coaching.gemini_coach import get_personalized_coaching_explanation
            coaching_result = get_personalized_coaching_explanation(
                user_id=user_id,
                analysis=analysis_result,
                difficulty=request.difficulty
            )
    except ValueError as val_err:

        # Schema validation or empty response failures
        err_msg = str(val_err)
        logger.error(f"Gemini response validation failure: {err_msg}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI coach returned an invalid response structure."
        )
    except EngineUnavailable as error:
        raise HTTPException(503, str(error), headers={"Retry-After": "2"}) from error
    except RuntimeError as run_err:
        err_msg = str(run_err)
        logger.error(f"Gemini API failure: {err_msg}")
        if "authentication failed" in err_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="AI coaching service configuration error (authentication failed)."
            )
        elif "quota/rate-limit" in err_msg.lower() or "resource_exhausted" in err_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="AI coaching service is currently busy. Please try again in a few seconds."
            )
        elif "not found" in err_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="AI coaching service model could not be located."
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to generate AI coaching feedback."
            )
    except Exception as exc:
        logger.exception("Unexpected error in coaching generation phase")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during explanation generation."
        )

    # 3. Auto-update player profile dynamically on every move analyzed
    try:
        user_id = getattr(request, "user_id", "default_user") or "default_user"
        move_number = analysis_result.get("move_number", 0)
        from services.player_profile import update_player_profile_from_move
        update_player_profile_from_move(user_id, analysis_result, move_number=move_number)
    except Exception as prof_err:
        logger.error(f"Failed to auto-update player profile from move: {prof_err}")

    # 4. Assemble and Return Joint Response
    try:
        from analysis.ai_move import calculate_ai_move
        fen_after = analysis_result.get("fen_after", "")
        # Get AI move only if game isn't over yet
        ai_resp = calculate_ai_move(fen=fen_after, difficulty=request.difficulty, user_id=user_id) if fen_after else {}
        coach_move_val = ai_resp.get("coach_move")
    except Exception as ai_err:
        logger.error(f"Failed to calculate AI move within analyze_move: {ai_err}")
        coach_move_val = None

    return {
        "analysis": analysis_result,
        "coaching": coaching_result,
        "coach_move": coach_move_val
    }


@app.post(
    "/api/review-game",
    response_model=GameReviewResponse,
    status_code=status.HTTP_200_OK,
)
def review_game(request: GameReviewRequest):
    """
    Accepts PGN or list of moves, runs Stockfish analysis on the full game
    in a single engine session, calculates stats, and uses Gemini to generate summaries.
    """
    # 1. Parse inputs
    try:
        moves = parse_pgn_or_moves(request.pgn, request.moves)
    except Exception as parse_err:
        logger.warning(f"Failed to parse moves/PGN: {parse_err}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse game: {parse_err}"
        )

    if not moves:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No moves found in the request."
        )

    # 1.5. Idempotency Check
    user_id = getattr(request, "user_id", "default_user") or "default_user"
    import database
    import json
    from analysis.game_review import review_hash
    game_hash = review_hash(user_id, request.player_color, moves)
    
    existing_game = database.query_one("SELECT id, review_response FROM game_history WHERE user_id = ? AND game_hash = ?", (user_id, game_hash))
    if existing_game and existing_game.get("review_response"):
        try:
            cached_resp = json.loads(existing_game["review_response"])
            cached_resp["already_processed"] = True
            cached_resp["game_id"] = existing_game["id"]
            logger.info(f"Idempotency hit! Game {game_hash[:8]} already processed for {user_id}")
            return cached_resp
        except Exception as e:
            logger.warning(f"Failed to parse cached review response for {game_hash}: {e}")

    # 2. Analyze game moves
    try:
        analysis_results = analyze_game_moves(moves, player_color=request.player_color)
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err)
        )
    except EngineUnavailable as error:
        raise HTTPException(503, str(error), headers={"Retry-After": "2"}) from error
    except Exception as exc:
        logger.exception("Unexpected error in chess game analysis phase")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to analyze game moves."
        )

    # 3. Compute metrics
    metrics = compute_game_metrics(analysis_results, player_color=request.player_color)

    # 4. Generate summaries using LLM
    try:
        summaries = generate_game_review_summaries(analysis_results, metrics)
    except Exception as exc:
        logger.exception("Unexpected error in game review summary generation phase")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate game review summaries."
        )

    # 5. Build joint response
    joint_response = {
        "player_color": request.player_color,
        "opening_summary": summaries["opening_summary"],
        "middlegame_summary": summaries["middlegame_summary"],
        "endgame_summary": summaries["endgame_summary"],
        "overall_accuracy": metrics["overall_accuracy"],
        "average_centipawn_loss": metrics["average_centipawn_loss"],
        "best_move": metrics["best_move"],
        "worst_move": metrics["worst_move"],
        "overall_advice": summaries["overall_advice"],
        "moves_analysis": analysis_results,
        "turning_points": detect_turning_points(analysis_results, difficulty=request.difficulty),
        "already_processed": False
    }

    # 6. Automatically update persistent player profile & save game history
    try:
        from services.player_profile import update_player_profile_from_game
        update_player_profile_from_game(user_id, analysis_results, metrics, player_color=request.player_color)
        from services.adaptive_strength import update_strength_from_game
        strength_profile = update_strength_from_game(
            user_id, analysis_results=analysis_results, metrics=metrics,
            player_color=request.player_color, outcome=request.outcome,
            bot_rating=request.bot_rating,
        )
        joint_response["adaptive_strength"] = strength_profile
        
        # Monitor for resurfaced weaknesses
        from training.transfer_engine import monitor_mastered_weaknesses
        monitor_mastered_weaknesses(user_id, analysis_results)
        
        # Save to game_history table
        try:
            conn = database.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO game_history (user_id, game_hash, pgn, accuracy, average_acpl, move_count, white_time_left, black_time_left, review_response)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(game_hash) DO NOTHING
                """,
                (
                    user_id, game_hash, request.pgn or "Custom Move Sequence", 
                    metrics.get("overall_accuracy", 0.0), float(metrics.get("average_centipawn_loss", 0.0)), 
                    len(analysis_results), 
                    request.white_time_left, request.black_time_left,
                    json.dumps(joint_response)
                )
            )
            conn.commit()
            saved = conn.execute("SELECT id FROM game_history WHERE user_id=? AND game_hash=?", (user_id, game_hash)).fetchone()
            if saved:
                joint_response["game_id"] = saved[0]
            conn.close()
        except Exception as db_e:
            logger.error(f"Failed to save game_history with unique hash {game_hash}: {db_e}")
            
    except Exception as profile_err:
        logger.error(f"Failed to auto-update player profile or save history: {profile_err}")

    return joint_response


@app.post(
    "/api/training/chat",
    response_model=TrainingChatResponseSchema,
    status_code=status.HTTP_200_OK,
)
def training_chat(request: TrainingChatRequest):
    """
    Handles conversational interactions in Training Mode.
    Accepts current FEN, user query, conversation history, difficulty, and user_id.
    Supports what-if move analysis, Stockfish integration, and grounded validation.
    """
    try:
        # Convert request history items to dicts
        history_dicts = [{"role": msg.role, "content": msg.content} for msg in request.history]
        result = handle_training_chat(
            fen=request.fen,
            message=request.message,
            history=history_dicts,
            difficulty=request.difficulty,
            user_id=request.user_id or "default_user"
        )
        return result
    except ValueError as val_err:
        logger.warning(f"Validation failure in training chat: {val_err}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err)
        )
    except Exception as exc:
        logger.exception("Unexpected error in training chat endpoint")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during training session chat."
        )


@app.post(
    "/api/learning/explain-all-moves",
    response_model=LearningExplainResponse,
    status_code=status.HTTP_200_OK,
)
def explain_learning_moves(request: LearningExplainRequest):
    """
    Evaluates and generates deep educational explanations for all top legal candidate moves
    in the provided position for Learning Mode.
    """
    try:
        result = explain_all_candidate_moves(
            fen=request.fen,
            difficulty=request.difficulty,
            user_id=request.user_id or "default_user"
        )
        return result
    except ValueError as val_err:
        logger.warning(f"Validation failure in learning mode move explanation: {val_err}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err)
        )
    except Exception as exc:
        logger.exception("Unexpected error in learning mode move explanation endpoint")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while analyzing candidate moves for Learning Mode."
        )


# --- Player Profile Endpoints ---

@app.get("/api/player/{user_id}", status_code=status.HTTP_200_OK)
def get_player(user_id: str):
    """
    Retrieves full persistent profile data for the specified player.
    """
    try:
        from services.player_profile import get_player_profile
        return get_player_profile(user_id)
    except Exception as exc:
        logger.exception(f"Error retrieving profile for user {user_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve profile for user {user_id}"
        )


@app.get("/api/player/{user_id}/stats", status_code=status.HTTP_200_OK)
def get_player_statistics(user_id: str):
    """
    Retrieves concise statistical metrics for the specified player.
    """
    try:
        from services.player_profile import get_player_stats
        return get_player_stats(user_id)
    except Exception as exc:
        logger.exception(f"Error retrieving stats for user {user_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve stats for user {user_id}"
        )


@app.post("/api/player/{user_id}/reset", status_code=status.HTTP_200_OK)
def reset_player(user_id: str):
    """
    Resets the player profile to default statistics.
    """
    try:
        from services.player_profile import reset_player_profile
        return reset_player_profile(user_id)
    except Exception as exc:
        logger.exception(f"Error resetting profile for user {user_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reset profile for user {user_id}"
        )


@app.get("/api/player/{user_id}/memories", status_code=status.HTTP_200_OK)
def get_player_memories_endpoint(user_id: str, limit: int = 10):
    """
    Retrieves persistent coach memories for the specified player.
    """
    try:
        from services.coach_memory import get_relevant_memories
        return get_relevant_memories(user_id, limit=limit)
    except Exception as exc:
        logger.exception(f"Error retrieving memories for user {user_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve memories for user {user_id}"
        )


# --- Cache Dashboard Endpoints ---

@app.get("/api/cache/stats", status_code=status.HTTP_200_OK)
def get_cache_stats_endpoint():
    """
    Retrieves operational metrics for Level 1, Level 2, and Level 3 caches.
    """
    try:
        from services.cache_metrics import get_cache_statistics
        return get_cache_statistics()
    except Exception as exc:
        logger.exception("Error calculating cache metrics")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve cache statistics."
        )


@app.post("/api/cache/clear", status_code=status.HTTP_200_OK)
def clear_cache_endpoint():
    raise HTTPException(status_code=403, detail="Use the protected Mentor Lab maintenance endpoint.")


@app.post("/api/cache/cleanup", status_code=status.HTTP_200_OK)
def cleanup_cache_endpoint():
    raise HTTPException(status_code=403, detail="Use the protected Mentor Lab maintenance endpoint.")


@app.get("/api/player/{user_id}/dna", status_code=status.HTTP_200_OK)
def get_player_dna_endpoint(user_id: str):
    """
    Retrieves all DNA trait data for the specified player.
    Returns trait name, value, confidence, trend, and evidence count.
    """
    try:
        from skills.service import get_player_skill_states
        states = get_player_skill_states(user_id)
        traits = []
        for s in states:
            traits.append({
                "trait_name": s.skill_id,
                "value": s.score,
                "confidence": s.confidence * 100,
                "trend": "stable",
                "evidence_count": s.evidence_count,
            })
        return {"user_id": user_id, "traits": traits}
    except Exception as exc:
        logger.exception(f"Error retrieving DNA traits for user {user_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve DNA traits for user {user_id}"
        )


@app.get("/api/player/{user_id}/games", status_code=status.HTTP_200_OK)
def get_player_games(user_id: str, limit: int = 20):
    """
    Retrieves reviewed game history and accuracy trends for the specified player.
    """
    try:
        import database
        games = database.query_all(
            "SELECT * FROM game_history WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit)
        )
        return {"user_id": user_id, "games": games}
    except Exception as exc:
        logger.exception(f"Error retrieving game history for user {user_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve game history for user {user_id}"
        )


@app.get("/api/player/{user_id}/srs", status_code=status.HTTP_200_OK)
def get_player_srs(user_id: str):
    """
    Retrieves Spaced Repetition Scheduling (SRS) recommended concept drills for the user.
    """
    try:
        from srs.srs_service import get_srs_plan
        srs_schedule = get_srs_plan(user_id)
        return {"user_id": user_id, "srs_schedule": srs_schedule}
    except Exception as exc:
        logger.exception(f"Error calculating SRS schedule for user {user_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to calculate SRS schedule for user {user_id}"
        )


# --- Phase 2 Skill Engine & Coaching Journey Endpoints ---

@app.get("/api/skills", status_code=status.HTTP_200_OK)
@app.get("/skills", status_code=status.HTTP_200_OK)
def get_skills_taxonomy():
    """
    Retrieves the initial five foundation skill definitions.
    """
    try:
        from skills import get_foundation_skills
        return [skill.dict() for skill in get_foundation_skills()]
    except Exception as exc:
        logger.exception("Error retrieving foundation skills taxonomy")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve skills taxonomy."
        )


@app.get("/api/players/{player_id}/skills", status_code=status.HTTP_200_OK)
@app.get("/api/player/{player_id}/skills", status_code=status.HTTP_200_OK)
def get_player_skills(player_id: str):
    """
    Retrieves current persistent skill states for the specified player.
    """
    try:
        from skills import get_player_skill_states
        states = get_player_skill_states(player_id)
        return {"player_id": player_id, "skills": [s.dict() for s in states]}
    except Exception as exc:
        logger.exception(f"Error retrieving skills for player {player_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve skills for player {player_id}"
        )


@app.get("/api/players/{player_id}/skills/primary", status_code=status.HTTP_200_OK)
@app.get("/api/player/{player_id}/skills/primary", status_code=status.HTTP_200_OK)
def get_player_primary_skill(player_id: str):
    """
    Retrieves the primary skill selection result for the specified player.
    """
    try:
        from skills import get_primary_skill
        res = get_primary_skill(player_id)
        primary_skill = res.get("primary_skill")
        supporting_habit = res.get("supporting_habit")
        return {
            "player_id": player_id,
            "primary_skill": primary_skill.dict() if primary_skill else None,
            "reason": res.get("reason"),
            "supporting_habit": supporting_habit.dict() if supporting_habit else None
        }
    except Exception as exc:
        logger.exception(f"Error retrieving primary skill for player {player_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve primary skill for player {player_id}"
        )


@app.get("/api/players/{player_id}/coaching-journey", status_code=status.HTTP_200_OK)
@app.get("/api/player/{player_id}/coaching-journey", status_code=status.HTTP_200_OK)
def get_player_coaching_journey(player_id: str):
    """
    Retrieves the complete Coaching Journey view for the specified player.
    """
    try:
        from skills import get_coaching_journey
        journey = get_coaching_journey(player_id)
        return journey
    except Exception as exc:
        logger.exception(f"Error retrieving coaching journey for player {player_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve coaching journey for player {player_id}"
        )


# --- Phase 5 Demonstration Endpoints ---

from api.schemas import (
    DemonstrationResponse, DemonstrationMoveRequest,
    DemonstrationRewindRequest, DemonstrationRetryRequest,
    StartMatchObservationRequest, RecordMatchEventRequest,
    CreateOpportunityRequest, ResolveOpportunityRequest
)

@app.post("/api/demonstrations", response_model=DemonstrationResponse, status_code=status.HTTP_201_CREATED)
def create_demonstration(request: dict):
    # For now this is just a stub endpoint if the frontend wants to manually create one
    # Real creation happens via /api/analyze-move CoachBrain INTERVENE
    try:
        from coaching.demonstration_service import DemonstrationService
        session = DemonstrationService.create_demonstration(
            player_id=request.get("user_id", "default_user"),
            original_fen=request["original_fen"],
            explanation=request.get("explanation")
        )
        return session.model_dump()
    except KeyError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing original_fen")
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))
    except Exception as exc:
        logger.exception("Error creating demonstration via API")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create demonstration.")

@app.get("/api/demonstrations/{demonstration_id}", response_model=DemonstrationResponse, status_code=status.HTTP_200_OK)
def get_demonstration(demonstration_id: str):
    try:
        from coaching.demonstration_service import DemonstrationService
        session = DemonstrationService.get_demonstration(demonstration_id)
        return session.model_dump()
    except KeyError as key_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(key_err))

@app.post("/api/demonstrations/{demonstration_id}/move", response_model=DemonstrationResponse, status_code=status.HTTP_200_OK)
def apply_demonstration_move(demonstration_id: str, request: DemonstrationMoveRequest):
    try:
        from coaching.demonstration_service import DemonstrationService
        session = DemonstrationService.apply_move(demonstration_id, request.move)
        return session.model_dump()
    except KeyError as key_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(key_err))
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))

@app.post("/api/demonstrations/{demonstration_id}/rewind", response_model=DemonstrationResponse, status_code=status.HTTP_200_OK)
def rewind_demonstration(demonstration_id: str, request: DemonstrationRewindRequest):
    try:
        from coaching.demonstration_service import DemonstrationService
        session = DemonstrationService.rewind(demonstration_id, request.rewind_to_beginning)
        return session.model_dump()
    except KeyError as key_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(key_err))
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))

@app.post("/api/demonstrations/{demonstration_id}/pause", response_model=DemonstrationResponse, status_code=status.HTTP_200_OK)
def pause_demonstration(demonstration_id: str):
    try:
        from coaching.demonstration_service import DemonstrationService
        session = DemonstrationService.pause_demonstration(demonstration_id)
        return session.model_dump()
    except KeyError as key_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(key_err))
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))

@app.post("/api/demonstrations/{demonstration_id}/resume", response_model=DemonstrationResponse, status_code=status.HTTP_200_OK)
def resume_demonstration(demonstration_id: str):
    try:
        from coaching.demonstration_service import DemonstrationService
        session = DemonstrationService.resume_demonstration(demonstration_id)
        return session.model_dump()
    except KeyError as key_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(key_err))
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))

@app.post("/api/demonstrations/{demonstration_id}/restore", response_model=DemonstrationResponse, status_code=status.HTTP_200_OK)
def restore_demonstration(demonstration_id: str):
    try:
        from coaching.demonstration_service import DemonstrationService
        session = DemonstrationService.restore_original(demonstration_id)
        return session.model_dump()
    except KeyError as key_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(key_err))
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))

@app.post("/api/demonstrations/{demonstration_id}/retry", response_model=DemonstrationResponse, status_code=status.HTTP_200_OK)
def demonstration_retry(demonstration_id: str, request: DemonstrationRetryRequest):
    try:
        from coaching.demonstration_service import DemonstrationService
        session = DemonstrationService.record_retry_move(demonstration_id, request.move, request.original_bad_move)
        return session.model_dump()
    except KeyError as key_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(key_err))
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))


# --- Phase 6 Match Observation Endpoints ---

@app.post("/api/match-observations/start", status_code=status.HTTP_201_CREATED)
def start_match_observation(request: StartMatchObservationRequest):
    try:
        from coaching.match_service import MatchObservationService
        session = MatchObservationService.start_match_session(
            player_id=request.player_id,
            match_id=request.match_id
        )
        return session.model_dump()
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))
    except Exception as exc:
        logger.exception("Error starting match observation session")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to start match observation.")


@app.post("/api/match-observations/{match_id}/event", status_code=status.HTTP_201_CREATED)
def record_match_event(match_id: str, request: RecordMatchEventRequest):
    try:
        from coaching.match_service import MatchObservationService
        record = MatchObservationService.record_match_event(
            match_id=match_id,
            player_id=request.player_id,
            event_type=request.event_type,
            severity=request.severity,
            move=request.move,
            skill_id=request.skill_id,
            fen_before=request.fen_before
        )
        return record.model_dump()
    except KeyError as key_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(key_err))
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))


@app.get("/api/match-observations/{match_id}", status_code=status.HTTP_200_OK)
def get_match_observation(match_id: str):
    try:
        from coaching.match_service import MatchObservationService
        session = MatchObservationService.get_match_session(match_id)
        return session.model_dump()
    except KeyError as key_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(key_err))


@app.post("/api/match-observations/{match_id}/complete", status_code=status.HTTP_200_OK)
def complete_match_observation(match_id: str):
    try:
        from coaching.match_service import MatchObservationService
        summary = MatchObservationService.complete_match_session(match_id)
        return summary.model_dump()
    except KeyError as key_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(key_err))
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))


# --- Phase 7 Opportunity-Based Learning Endpoints ---

@app.post("/api/opportunities", status_code=status.HTTP_201_CREATED)
def create_opportunity(request: CreateOpportunityRequest):
    try:
        from opportunities.service import OpportunityService
        record = OpportunityService.create_opportunity(
            player_id=request.player_id,
            event_type=request.event_type,
            severity=request.severity,
            move=request.move,
            fen_before=request.fen_before,
            skill_id=request.skill_id,
            match_id=request.match_id,
            game_id=request.game_id,
            expected_behavior=request.expected_behavior,
            outcome=request.outcome,
            metadata=request.metadata
        )
        return record.model_dump()
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))
    except Exception as exc:
        logger.exception("Error creating opportunity")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create opportunity.")


@app.get("/api/opportunities/{opportunity_id}", status_code=status.HTTP_200_OK)
def get_opportunity(opportunity_id: str):
    try:
        from opportunities.service import OpportunityService
        record = OpportunityService.get_opportunity(opportunity_id)
        return record.model_dump()
    except KeyError as key_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(key_err))


@app.post("/api/opportunities/{opportunity_id}/resolve", status_code=status.HTTP_200_OK)
def resolve_opportunity(opportunity_id: str, request: ResolveOpportunityRequest):
    try:
        from opportunities.service import OpportunityService
        record = OpportunityService.resolve_opportunity(
            opportunity_id=opportunity_id,
            outcome=request.outcome,
            player_move=request.player_move,
            expected_behavior=request.expected_behavior
        )
        return record.model_dump()
    except KeyError as key_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(key_err))
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))


@app.get("/api/players/{player_id}/opportunities", status_code=status.HTTP_200_OK)
def get_player_opportunities(player_id: str, skill_id: Optional[str] = None):
    try:
        from opportunities.service import OpportunityService
        records = OpportunityService.get_player_opportunities(player_id, skill_id=skill_id)
        return [r.model_dump() for r in records]
    except Exception as exc:
        logger.exception("Error fetching player opportunities")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch player opportunities.")


@app.get("/api/players/{player_id}/skill-performance", status_code=status.HTTP_200_OK)
def get_player_skill_performance(player_id: str):
    try:
        from opportunities.service import OpportunityService
        summary = OpportunityService.get_player_performance(player_id)
        return summary.model_dump()
    except Exception as exc:
        logger.exception("Error fetching player skill performance")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch skill performance.")


# ==========================================
# Phase 8 — Learning & Coaching Effectiveness Endpoints
# ==========================================

@app.post("/api/effectiveness/interventions", status_code=status.HTTP_201_CREATED)
def record_intervention_evidence(req: dict):
    try:
        from effectiveness.service import EffectivenessService
        record = EffectivenessService.record_intervention_evidence(
            player_id=req.get("player_id"),
            event_type=req.get("event_type", "UNKNOWN"),
            severity=req.get("severity", "INFO"),
            coach_action=req.get("coach_action", "OBSERVE"),
            intervention_reason=req.get("intervention_reason"),
            intervention_occurred=req.get("intervention_occurred", False),
            gemini_called=req.get("gemini_called", False),
            demonstration_created=req.get("demonstration_created", False),
            opportunity_id=req.get("opportunity_id"),
            skill_id=req.get("skill_id"),
            match_id=req.get("match_id"),
            game_id=req.get("game_id"),
            player_response=req.get("player_response", "NO_RESPONSE"),
            retry_attempted=req.get("retry_attempted", False),
            retry_successful=req.get("retry_successful"),
            original_error_avoided=req.get("original_error_avoided"),
            metadata=req.get("metadata")
        )
        return record.model_dump()
    except Exception as exc:
        logger.exception("Error recording intervention evidence")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to record intervention evidence.")


@app.get("/api/players/{player_id}/effectiveness", status_code=status.HTTP_200_OK)
def get_player_effectiveness(player_id: str):
    try:
        from effectiveness.service import EffectivenessService
        summary = EffectivenessService.get_player_effectiveness(player_id)
        return summary.model_dump()
    except Exception as exc:
        logger.exception("Error fetching player effectiveness")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch player effectiveness.")


@app.get("/api/players/{player_id}/effectiveness/{skill_id}", status_code=status.HTTP_200_OK)
def get_player_skill_effectiveness(player_id: str, skill_id: str):
    try:
        from effectiveness.service import EffectivenessService
        summary = EffectivenessService.get_skill_effectiveness(player_id, skill_id)
        return summary.model_dump()
    except Exception as exc:
        logger.exception("Error fetching skill effectiveness")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch skill effectiveness.")


@app.get("/api/players/{player_id}/interventions", status_code=status.HTTP_200_OK)
def get_player_interventions(player_id: str, skill_id: Optional[str] = None, opportunity_id: Optional[str] = None):
    try:
        from effectiveness.service import EffectivenessService
        records = EffectivenessService.get_player_interventions(player_id, skill_id=skill_id, opportunity_id=opportunity_id)
        return [r.model_dump() for r in records]
    except Exception as exc:
        logger.exception("Error fetching player interventions")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch player interventions.")


@app.get("/api/opportunities/{opportunity_id}/effectiveness", status_code=status.HTTP_200_OK)
def get_opportunity_effectiveness(opportunity_id: str):
    try:
        from effectiveness.service import EffectivenessService
        records = EffectivenessService.get_opportunity_effectiveness(opportunity_id)
        return [r.model_dump() for r in records]
    except Exception as exc:
        logger.exception("Error fetching opportunity effectiveness")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch opportunity effectiveness.")


# ==========================================
# Phase 9 — Causal Hypothesis Engine Endpoints
# ==========================================

@app.post("/api/hypotheses/analyze", status_code=status.HTTP_200_OK)
def analyze_player_hypotheses(req: dict):
    try:
        from hypotheses.service import HypothesisService
        player_id = req.get("player_id", "default_user")
        hypotheses = HypothesisService.analyze_player_hypotheses(player_id)
        return [h.model_dump() for h in hypotheses]
    except Exception as exc:
        logger.exception("Error analyzing player hypotheses")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to analyze player hypotheses.")


@app.get("/api/players/{player_id}/hypotheses", status_code=status.HTTP_200_OK)
def get_player_hypotheses(player_id: str, status_filter: Optional[str] = None, skill_id: Optional[str] = None):
    try:
        from hypotheses.service import HypothesisService
        from hypotheses.models import HypothesisStatus
        st_enum = None
        if status_filter:
            try:
                st_enum = HypothesisStatus(status_filter.upper())
            except ValueError:
                pass
        records = HypothesisService.get_player_hypotheses(player_id, status=st_enum, skill_id=skill_id)
        return [r.model_dump() for r in records]
    except Exception as exc:
        logger.exception("Error fetching player hypotheses")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch player hypotheses.")


@app.get("/api/players/{player_id}/hypotheses/{hypothesis_id}", status_code=status.HTTP_200_OK)
def get_player_hypothesis_detail(player_id: str, hypothesis_id: str):
    try:
        from hypotheses.service import HypothesisService
        hyp = HypothesisService.get_hypothesis(player_id, hypothesis_id)
        return hyp.model_dump()
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except Exception as exc:
        logger.exception("Error fetching hypothesis detail")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch hypothesis detail.")


@app.get("/api/players/{player_id}/hypotheses/{hypothesis_id}/evidence", status_code=status.HTTP_200_OK)
def get_hypothesis_evidence(player_id: str, hypothesis_id: str):
    try:
        from hypotheses.service import HypothesisService
        return HypothesisService.get_hypothesis_evidence(player_id, hypothesis_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except Exception as exc:
        logger.exception("Error fetching hypothesis evidence")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch hypothesis evidence.")


@app.post("/api/players/{player_id}/hypotheses/{hypothesis_id}/evaluate", status_code=status.HTTP_200_OK)
def evaluate_hypothesis(player_id: str, hypothesis_id: str):
    try:
        from hypotheses.service import HypothesisService
        hyp = HypothesisService.evaluate_hypothesis(player_id, hypothesis_id)
        return hyp.model_dump()
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except Exception as exc:
        logger.exception("Error evaluating hypothesis")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to evaluate hypothesis.")


# ==========================================
# Phase 10 — Adaptive Strategy Engine Endpoints
# ==========================================

@app.post("/api/adaptation/recommend", status_code=status.HTTP_200_OK)
def get_adaptation_recommendation(req: dict):
    try:
        from adaptation.service import AdaptiveCoachingService
        from adaptation.models import AdaptiveContext
        ctx = AdaptiveContext(
            player_id=req.get("player_id", "default_user"),
            skill_id=req.get("skill_id"),
            game_mode=req.get("game_mode", "GUIDED_TRAINING"),
            coach_decision=req.get("current_coach_decision")
        )
        rec = AdaptiveCoachingService.recommend(ctx)
        return rec.model_dump()
    except Exception as exc:
        logger.exception("Error generating adaptation recommendation")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to generate adaptation recommendation.")


@app.get("/api/players/{player_id}/adaptation", status_code=status.HTTP_200_OK)
def get_player_adaptation(player_id: str, game_mode: str = "GUIDED_TRAINING"):
    try:
        from adaptation.service import AdaptiveCoachingService
        from adaptation.models import AdaptiveContext
        ctx = AdaptiveContext(player_id=player_id, game_mode=game_mode)
        rec = AdaptiveCoachingService.recommend(ctx)
        return rec.model_dump()
    except Exception as exc:
        logger.exception("Error fetching player adaptation")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch player adaptation.")


@app.get("/api/players/{player_id}/adaptation/{skill_id}", status_code=status.HTTP_200_OK)
def get_player_skill_adaptation(player_id: str, skill_id: str, game_mode: str = "GUIDED_TRAINING"):
    try:
        from adaptation.service import AdaptiveCoachingService
        from adaptation.models import AdaptiveContext
        ctx = AdaptiveContext(player_id=player_id, skill_id=skill_id, game_mode=game_mode)
        rec = AdaptiveCoachingService.recommend(ctx)
        return rec.model_dump()
    except Exception as exc:
        logger.exception("Error fetching player skill adaptation")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch player skill adaptation.")


# ==========================================
# Phase 11 — Orchestration Engine Endpoints
# ==========================================

@app.post("/api/coaching/plan", status_code=status.HTTP_200_OK)
def create_coaching_plan(req: dict):
    try:
        from orchestration.service import CoachingOrchestrationService
        plan = CoachingOrchestrationService.orchestrate_event(
            player_id=req.get("player_id", "default_user"),
            session_id=req.get("session_id"),
            game_mode=req.get("game_mode", "GUIDED_TRAINING"),
            fen=req.get("current_fen"),
            move_san=req.get("move_san"),
            event_type=req.get("event_type"),
            severity=req.get("severity"),
            coach_decision=req.get("coach_decision")
        )
        return plan.model_dump()
    except Exception as exc:
        logger.exception("Error creating coaching plan")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create coaching plan.")


@app.get("/api/players/{player_id}/coaching/session/{session_id}", status_code=status.HTTP_200_OK)
def get_coaching_session_history(player_id: str, session_id: str):
    try:
        from orchestration.session_manager import SessionManager
        session = SessionManager.get_session(session_id)
        if not session or session.player_id != player_id:
            return {"session_id": session_id, "player_id": player_id, "history": []}
        return {
            "session_id": session.session_id,
            "player_id": session.player_id,
            "game_mode": session.game_mode,
            "history": session.get_recent_history(20)
        }
    except Exception as exc:
        logger.exception("Error fetching session history")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch session history.")


# ==========================================
# Phase 12 — Execution & Delivery Endpoints
# ==========================================

@app.post("/api/coaching/execute", status_code=status.HTTP_200_OK)
def execute_coaching_plan(req: dict):
    try:
        from execution.service import ExecutionService
        from execution.models import CoachingExecutionRequest
        exec_req = CoachingExecutionRequest(
            execution_id=req.get("execution_id") or str(uuid.uuid4()),
            player_id=req.get("player_id", "default_user"),
            session_id=req.get("session_id", "default_session"),
            plan=req.get("plan", {}),
            current_fen=req.get("current_fen"),
            move_san=req.get("move_san")
        )
        res = ExecutionService.execute_plan(exec_req)
        return res.model_dump()
    except Exception as exc:
        logger.exception("Error executing coaching plan")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to execute coaching plan.")


@app.get("/api/coaching/executions/{execution_id}", status_code=status.HTTP_200_OK)
def get_coaching_execution(execution_id: str):
    try:
        from execution.service import ExecutionService
        res = ExecutionService.get_execution(execution_id)
        if not res:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")
        return res.model_dump()
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Error fetching coaching execution")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch execution.")


@app.post("/api/coaching/executions/{execution_id}/complete", status_code=status.HTTP_200_OK)
def complete_coaching_execution(execution_id: str, retry_successful: Optional[bool] = None):
    try:
        from execution.service import ExecutionService
        res = ExecutionService.complete_execution(execution_id, retry_successful=retry_successful)
        if not res:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")
        return res.model_dump()
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Error completing coaching execution")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to complete execution.")


@app.post("/api/coaching/executions/{execution_id}/cancel", status_code=status.HTTP_200_OK)
def cancel_coaching_execution(execution_id: str):
    try:
        from execution.service import ExecutionService
        res = ExecutionService.cancel_execution(execution_id)
        if not res:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")
        return res.model_dump()
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Error cancelling coaching execution")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to cancel execution.")


# ==========================================
# Phase 13 — Session Intelligence Endpoints
# ==========================================

@app.post("/api/coaching/sessions", status_code=status.HTTP_200_OK)
def create_session(req: dict):
    try:
        from session.service import CoachingSessionService
        state = CoachingSessionService.create_session(
            player_id=req.get("player_id", "default_user"),
            session_id=req.get("session_id"),
            game_mode=req.get("game_mode", "GUIDED_TRAINING"),
            initial_objective_skill=req.get("initial_objective_skill")
        )
        return state.model_dump()
    except Exception as exc:
        logger.exception("Error creating coaching session")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create session.")


@app.post("/api/coaching/sessions/{session_id}/start", status_code=status.HTTP_200_OK)
def start_session(session_id: str):
    try:
        from session.service import CoachingSessionService
        state = CoachingSessionService.start_session(session_id)
        return state.model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except Exception as exc:
        logger.exception("Error starting session")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to start session.")


@app.get("/api/coaching/sessions/{session_id}", status_code=status.HTTP_200_OK)
def get_session_state(session_id: str):
    try:
        from session.service import CoachingSessionService
        state = CoachingSessionService.get_session(session_id)
        if not state:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
        return state.model_dump()
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Error fetching session state")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch session.")


@app.post("/api/coaching/sessions/{session_id}/pause", status_code=status.HTTP_200_OK)
def pause_session(session_id: str):
    try:
        from session.service import CoachingSessionService
        state = CoachingSessionService.pause_session(session_id)
        return state.model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except Exception as exc:
        logger.exception("Error pausing session")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to pause session.")


@app.post("/api/coaching/sessions/{session_id}/resume", status_code=status.HTTP_200_OK)
def resume_session(session_id: str):
    try:
        from session.service import CoachingSessionService
        state = CoachingSessionService.resume_session(session_id)
        return state.model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except Exception as exc:
        logger.exception("Error resuming session")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to resume session.")


@app.post("/api/coaching/sessions/{session_id}/interaction", status_code=status.HTTP_200_OK)
def record_session_interaction(session_id: str, execution_result: dict):
    try:
        from session.service import CoachingSessionService
        state = CoachingSessionService.record_execution_result(session_id, execution_result)
        return state.model_dump()
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except Exception as exc:
        logger.exception("Error recording session interaction")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to record interaction.")


@app.post("/api/coaching/sessions/{session_id}/review", status_code=status.HTTP_200_OK)
def review_session(session_id: str):
    try:
        from session.service import CoachingSessionService
        summary = CoachingSessionService.review_session(session_id)
        return summary.model_dump()
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except Exception as exc:
        logger.exception("Error reviewing session")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to review session.")


@app.post("/api/coaching/sessions/{session_id}/complete", status_code=status.HTTP_200_OK)
def complete_session(session_id: str):
    try:
        from session.service import CoachingSessionService
        state = CoachingSessionService.complete_session(session_id)
        return state.model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except Exception as exc:
        logger.exception("Error completing session")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to complete session.")


@app.post("/api/coaching/sessions/{session_id}/cancel", status_code=status.HTTP_200_OK)
def cancel_session(session_id: str):
    try:
        from session.service import CoachingSessionService
        state = CoachingSessionService.cancel_session(session_id)
        return state.model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except Exception as exc:
        logger.exception("Error cancelling session")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to cancel session.")


@app.get("/api/coaching/sessions/{session_id}/focus", status_code=status.HTTP_200_OK)
def get_session_focus(session_id: str):
    try:
        from session.service import CoachingSessionService
        focus = CoachingSessionService.get_current_focus(session_id)
        return {"session_id": session_id, "learning_focus": focus}
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except Exception as exc:
        logger.exception("Error fetching session focus")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch focus.")

# Bound bodies before the identity middleware parses JSON.
app.middleware("http")(request_body_budget)

# Install CORS last so authentication/busy errors also carry the allowed origin.
app.add_middleware(
    CORSMiddleware, allow_origins=origins, allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-User-Id", "X-Admin-Token", "X-Owner-Code"],
)

# Hash-based client routes share the packaged origin with the API.
from fastapi.staticfiles import StaticFiles
from pathlib import Path
frontend_dir = Path(os.environ.get("AURA_FRONTEND_DIR", str(Path(__file__).resolve().parents[2] / "chess-frontend" / "dist")))
if frontend_dir.is_dir():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")
