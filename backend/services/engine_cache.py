import json
import hashlib
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from contextlib import contextmanager, suppress
import chess
import chess.engine

import database
from services.mentor_telemetry import measured
from analysis.evaluation import PositionEvaluation, compute_win_probability
from services.engine_runtime import (
    STOCKFISH_PATH, CACHE_VERSION, ENGINE_SLOTS, PLAY_QUEUE_SECONDS, PLAY_SLOTS, QUEUE_SECONDS,
    BoundedEngine, EngineBusy, LONG_SEARCH_SECONDS, LongLimit, engine_digest, start_engine,
)

# Setup logging
logger = logging.getLogger("chess_coach_engine_cache")

# Constants
ENGINE_CACHE_TTL_DAYS = 180
DEFAULT_DEPTH = 15
DEFAULT_MULTIPV = 5
ENGINE_VERSION = CACHE_VERSION

def generate_engine_hash_key(
    fen: str, 
    depth: int = DEFAULT_DEPTH, 
    multipv: int = DEFAULT_MULTIPV, 
    engine_version: str = ENGINE_VERSION
) -> str:
    """
    Generates a SHA256 key using FEN + Depth + MultiPV + Engine Version.
    """
    raw = f"{fen.strip()}_{depth}_{multipv}_{engine_version}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@contextmanager
def managed_engine(playing=False):
    """
    Context manager to safely create and clean up a Stockfish engine instance. 
    Can be used across a sequence of moves to avoid per-ply process spawning.
    """
    slots, patience = (PLAY_SLOTS, PLAY_QUEUE_SECONDS) if playing else (ENGINE_SLOTS, QUEUE_SECONDS)
    if not slots.acquire(timeout=patience):
        raise EngineBusy("Stockfish is busy. Please retry shortly.")
    engine = None
    try:
        engine = start_engine()
        # Every analyse() call is recorded for the Developer Lab's engine view.
        from services.lab_trace import InstrumentedEngine
        yield InstrumentedEngine(BoundedEngine(engine))
    finally:
        try:
            if engine:
                try:
                    with suppress(chess.engine.EngineError, TimeoutError, OSError):
                        engine.quit()
                finally:
                    engine.close()
        finally:
            slots.release()


@measured("engine_cache", cache=True)
def get_cached_engine_analysis(
    fen: str, 
    depth: int = DEFAULT_DEPTH, 
    multipv: int = DEFAULT_MULTIPV, 
    engine_version: str = ENGINE_VERSION
) -> Optional[Dict[str, Any]]:
    """
    Checks Level 1 Engine Cache for an unexpired analysis entry.
    If found: updates hit_count/last_used, logs ENGINE CACHE HIT, and returns eval_data.
    If miss/expired: logs ENGINE CACHE MISS and returns None.
    """
    hash_key = generate_engine_hash_key(fen, depth, multipv, engine_version)
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    query = """
        SELECT hash_key, eval_data, hit_count 
        FROM engine_cache 
        WHERE hash_key = ? AND expires_at > ?
    """
    row = database.query_one(query, (hash_key, now_str))

    if row:
        logger.info(f"ENGINE CACHE HIT - Hash: {hash_key[:8]}")
        new_hits = (row.get("hit_count") or 0) + 1
        database.update(
            "engine_cache",
            {"hit_count": new_hits, "last_used": now_str},
            "hash_key = ?",
            (hash_key,)
        )
        try:
            return json.loads(row["eval_data"])
        except Exception as e:
            logger.error(f"Failed to parse cached eval_data for hash {hash_key[:8]}: {e}")
            return None

    logger.info(f"ENGINE CACHE MISS - Hash: {hash_key[:8]}")
    return None


def store_engine_analysis(
    fen: str, 
    eval_data: Dict[str, Any], 
    depth: int = DEFAULT_DEPTH, 
    multipv: int = DEFAULT_MULTIPV, 
    engine_version: str = ENGINE_VERSION
) -> str:
    """
    Stores calculated Stockfish MultiPV evaluation data into engine_cache table
    with 180 days TTL. Logs ENGINE CACHE STORE.
    """
    hash_key = generate_engine_hash_key(fen, depth, multipv, engine_version)
    expires_at = database.compute_ttl(ENGINE_CACHE_TTL_DAYS)
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    record = {
        "hash_key": hash_key,
        "fen": fen,
        "depth": depth,
        "multipv": multipv,
        "engine_version": engine_version,
        "eval_data": json.dumps(eval_data),
        "created_at": now_str,
        "expires_at": expires_at,
        "last_used": now_str,
        "hit_count": 0
    }

    database.insert("engine_cache", record, overwrite=True)
    logger.info(f"ENGINE CACHE STORE - Hash: {hash_key[:8]}")
    return hash_key


def run_stockfish_multipv_analysis(
    board: chess.Board, 
    depth: int = DEFAULT_DEPTH, 
    multipv: int = DEFAULT_MULTIPV,
    engine: Optional[chess.engine.SimpleEngine] = None
) -> Dict[str, Any]:
    """
    Executes Stockfish MultiPV analysis using the provided engine or a new temporary one.
    Returns evaluation, win probability, top candidate moves, and principal variations.
    """
    if engine is None:
        with managed_engine() as temp_engine:
            return __run_stockfish_internal(temp_engine, board, depth, multipv)
    else:
        return __run_stockfish_internal(engine, board, depth, multipv)

@measured("stockfish")
def __run_stockfish_internal(
    engine: chess.engine.SimpleEngine,
    board: chess.Board,
    depth: int,
    multipv: int
) -> Dict[str, Any]:
    results = engine.analyse(board, chess.engine.Limit(depth=depth), multipv=multipv)
    if isinstance(results, dict):
        results = [results]


    turn = board.turn
    candidate_moves = []
    principal_variations = []

    for idx, line_info in enumerate(results):
        score = line_info.get("score")
        if score:
            pos_eval = PositionEvaluation.from_score(score.pov(turn))
            pseudo_cp = pos_eval.as_pseudo_cp()
            raw_eval_dict = pos_eval.as_dict()
        else:
            pseudo_cp = 0
            raw_eval_dict = {"type": "cp", "value": 0}
            
        win_prob = compute_win_probability(pseudo_cp)

        pv_moves = line_info.get("pv", [])
        pv_uci = [m.uci() for m in pv_moves]

        # Convert top moves in PV line to SAN notation
        pv_san = []
        temp_b = board.copy()
        for m in pv_moves[:5]:
            pv_san.append(temp_b.san(m))
            temp_b.push(m)

        principal_variations.append(pv_san)

        first_move_san = pv_san[0] if pv_san else ""
        first_move_uci = pv_uci[0] if pv_uci else ""

        candidate_moves.append({
            "rank": idx + 1,
            "move_san": first_move_san,
            "move_uci": first_move_uci,
            "evaluation": raw_eval_dict,
            "evaluation_cp": pseudo_cp, # Preserved for backward API compatibility (as a pseudo CP value)

            "win_probability": win_prob,
            "pv_san": pv_san,
            "pv_uci": pv_uci
        })

    best_cand = candidate_moves[0] if candidate_moves else {}

    eval_data = {
        "evaluation_cp": best_cand.get("evaluation_cp", 0),
        "evaluation": best_cand.get("evaluation", {"type": "cp", "value": 0}),
        "win_probability": best_cand.get("win_probability", 0.5),
        "search_depth": depth,
        "multipv": multipv,
        "best_move": best_cand.get("move_san", ""),
        "best_move_uci": best_cand.get("move_uci", ""),
        "candidate_moves": candidate_moves,
        "principal_variations": principal_variations
    }
    return eval_data


def is_usable_engine_analysis(board: chess.Board, data: Any) -> bool:
    """Reject incomplete/illegal cached move data before it can stall gameplay."""
    if not isinstance(data, dict):
        return False
    if board.is_game_over():
        return "evaluation" in data or "evaluation_cp" in data
    candidates = data.get("candidate_moves")
    if not isinstance(candidates, list) or not candidates:
        return False
    try:
        best = board.parse_san(data.get("best_move", ""))
        if best not in board.legal_moves:
            return False
        for candidate in candidates:
            if not isinstance(candidate, dict):
                return False
            move = board.parse_san(candidate.get("move_san", ""))
            if move not in board.legal_moves:
                return False
            if not isinstance(candidate.get("evaluation_cp"), (int, float)):
                return False
    except (ValueError, TypeError, AttributeError):
        return False
    return True


def get_or_analyze_position(
    fen: str, 
    depth: int = DEFAULT_DEPTH, 
    multipv: int = DEFAULT_MULTIPV, 
    engine_version: str = ENGINE_VERSION,
    engine: Optional[chess.engine.SimpleEngine] = None
) -> Dict[str, Any]:
    """
    Main entry point for Level 1 Engine Cache:
    1. Checks Engine Cache.
    2. If hit, returns cached evaluation instantly.
    3. If miss, runs Stockfish (using provided engine or new one), stores result, and returns it.
    """
    board = chess.Board(fen)
    if not board.is_valid():
        raise ValueError("Invalid chess position")
    cached = get_cached_engine_analysis(fen, depth, multipv, engine_version)
    if is_usable_engine_analysis(board, cached):
        return cached
    if cached is not None:
        logger.warning("Ignoring incomplete or illegal cached engine analysis")
    eval_data = run_stockfish_multipv_analysis(board, depth=depth, multipv=multipv, engine=engine)
    if not is_usable_engine_analysis(board, eval_data):
        raise RuntimeError("Engine returned incomplete or illegal analysis")
    store_engine_analysis(fen, eval_data, depth=depth, multipv=multipv, engine_version=engine_version)
    return eval_data


def second_look(fen: str, uci: str, seconds: float, engine=None) -> Dict[str, Any]:
    """
    Compare a played move with the best move using two equally long searches of the same position.

    The normal review searches the positions before and after a move briefly and spreads the first search over five
    lines, so a loss can come from the search and not from the move. Scores are for the player who moved.
    """
    seconds = min(seconds, LONG_SEARCH_SECONDS)
    version = f"second-look-v2:{seconds}:{uci}:{engine_digest}"
    cached = get_cached_engine_analysis(fen, 0, 1, version)
    if isinstance(cached, dict) and "played" in cached:
        return cached
    if engine is None:
        with managed_engine() as temporary:
            return second_look(fen, uci, seconds, temporary)
    board = chess.Board(fen)
    move = board.parse_uci(uci)

    def search(**only):
        info = engine.analyse(board, LongLimit(time=seconds), **only)
        line, view = [], board.copy()
        for step in info["pv"][:8]:
            line.append(view.san(step))
            view.push(step)
        return info, {"evaluation": PositionEvaluation.from_score(info["score"].pov(board.turn)).as_dict(), "line": line}
    info, best = search()
    played = best if info["pv"][0] == move else search(root_moves=[move])[1]
    data = {"best": best, "played": played, "depth": info.get("depth", 0)}
    store_engine_analysis(fen, data, 0, 1, version)
    return data
