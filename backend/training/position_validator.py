import json
import logging
import chess
from typing import Dict, Any

import database
from services.engine_cache import get_or_analyze_position

logger = logging.getLogger("position_validator")


def validate_and_save_candidate(candidate: Dict[str, Any]) -> bool:
    """
    Validates a generated candidate position using Stockfish.
    If valid, transitions the candidate to READY and saves analysis.
    If invalid (e.g. illegal, or no valid moves), transitions to REJECTED.
    """
    # 1. Fast Validation: Check Legality
    try:
        board = chess.Board(candidate["fen"])
        if not board.is_valid():
            logger.warning(f"Candidate {candidate['id']} rejected: Invalid FEN structure/legality.")
            candidate["status"] = "REJECTED"
            _persist_candidate(candidate)
            return False
    except ValueError:
        logger.warning(f"Candidate {candidate['id']} rejected: FEN parse error.")
        candidate["status"] = "REJECTED"
        _persist_candidate(candidate)
        return False

    # 2. Deep Validation: Run Stockfish
    try:
        # Check if this is from a player's historical game or a synthetic fallback
        gen_meta = json.loads(candidate.get("generation_metadata", "{}") or "{}")
        is_historical = gen_meta.get("source") == "historical_mistake"
        training_stage = candidate.get("training_stage", "LEARN")
        
        # Original evaluation to get the PV
        eval_data_orig = get_or_analyze_position(candidate["fen"], depth=15, multipv=2)
        pv_moves_orig = [m.get("best_move") for m in eval_data_orig.get("candidate_moves", []) if m.get("best_move")]
        if eval_data_orig.get("candidate_moves") and "principal_variations" in eval_data_orig.get("candidate_moves")[0]:
            pv_moves_orig = eval_data_orig["candidate_moves"][0]["principal_variations"]

        fen_to_use = candidate["fen"]
        if is_historical and training_stage in ["LEARN", "RECOGNIZE"]:
            from training.simplifier import generate_simplified_fen
            simplified_fen = generate_simplified_fen(candidate["fen"], pv_moves_orig)
            
            # Now verify if the simplified fen still has a tactical gap!
            eval_data_simp = get_or_analyze_position(simplified_fen, depth=15, multipv=2)
            cands_simp = eval_data_simp.get("candidate_moves", [])
            
            is_valid_simp = False
            # Ensure it's still legal and tactical (or historical meaning we accept it if it's got at least one move)
            if len(cands_simp) == 1:
                is_valid_simp = True
            elif len(cands_simp) >= 2:
                best_cp = cands_simp[0].get("evaluation_cp", 0)
                second_cp = cands_simp[1].get("evaluation_cp", 0)
                if abs(best_cp - second_cp) >= 80:
                    is_valid_simp = True
            
            # Verify kings exist (the fen parser would have caught it but just in case)
            if is_valid_simp and 'k' in simplified_fen and 'K' in simplified_fen:
                fen_to_use = simplified_fen
                eval_data = eval_data_simp
            else:
                eval_data = eval_data_orig # Fallback to original
        else:
            eval_data = eval_data_orig

        # Update candidate with final fen
        candidate["fen"] = fen_to_use
        
        tactical_motifs = []
        is_mate = bool(any(
            c.get("evaluation", {}).get("type") == "mate" 
            for c in eval_data.get("candidate_moves", [])
        ))
        if is_mate:
            tactical_motifs.append("forced_mate")
            
        cands = eval_data.get("candidate_moves", [])
        is_tactical = is_historical or is_mate  # historical always qualifies
        
        if not is_tactical and len(cands) >= 2:
            best_cp = cands[0].get("evaluation_cp", 0)
            second_cp = cands[1].get("evaluation_cp", 0)
            if abs(best_cp - second_cp) >= 100:
                is_tactical = True
        elif not is_tactical and len(cands) == 1:
            is_tactical = True  # Only one legal move
            
        if not is_tactical:
            logger.warning(f"Candidate {candidate['id']} rejected: Not decisively tactical. FEN: {candidate['fen']}")
            candidate["status"] = "REJECTED"
            _persist_candidate(candidate)
            return False
            
        # Save Stockfish analysis
        database.insert("position_analysis", {
            "position_id": candidate["id"],
            "depth": 15,
            "evaluation_cp": eval_data.get("evaluation_cp", 0),
            "best_moves_san": json.dumps([eval_data.get("best_move", "")]),
            "principal_variations": json.dumps(eval_data.get("principal_variations", [])),
            "tactical_motifs": json.dumps(tactical_motifs)
        })
        
        candidate["status"] = "READY"
        _persist_candidate(candidate)
        return True
        
    except Exception as e:
        logger.error(f"Candidate {candidate['id']} rejected: Stockfish evaluation failed: {e}")
        candidate["status"] = "REJECTED"
        _persist_candidate(candidate)
        return False


def _persist_candidate(candidate: Dict[str, Any]):
    """Insert or update the candidate in the database."""
    database.insert("training_positions", candidate, overwrite=True)
