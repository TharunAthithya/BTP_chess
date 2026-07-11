import re
import chess

class GroundingValidator:
    """
    Validates chess facts inside Gemini explanations against Stockfish analysis.
    """
    @staticmethod
    def validate(analysis: dict, coaching: dict) -> dict:
        issues = []

        # 1. Validate Move Assessment Classification
        class_pass, class_err = GroundingValidator.validate_move_assessment(analysis, coaching)
        if not class_pass:
            issues.append(class_err)

        # 2. Validate Checks and Mates
        checkmate_pass, checkmate_err = GroundingValidator.validate_checks_and_mates(analysis, coaching)
        if not checkmate_pass:
            issues.append(checkmate_err)

        # 3. Validate Material Loss Claims
        material_pass, material_err = GroundingValidator.validate_material_claims(analysis, coaching)
        if not material_pass:
            issues.append(material_err)

        # 4. Validate Evaluation Direction
        eval_pass, eval_err = GroundingValidator.validate_evaluation_direction(analysis, coaching)
        if not eval_pass:
            issues.append(eval_err)

        return {
            "is_valid": len(issues) == 0,
            "issues": issues
        }

    @staticmethod
    def validate_move_assessment(analysis: dict, coaching: dict) -> tuple[bool, str]:
        expected = analysis.get("classification", "").lower()
        actual = coaching.get("move_assessment", "").lower()
        if not expected or not actual:
            return True, ""
        
        # Check if actual contains the expected classification word
        if expected not in actual:
            return False, f"Move assessment '{actual}' is inconsistent with engine classification '{expected}'."
        return True, ""

    @staticmethod
    def validate_checks_and_mates(analysis: dict, coaching: dict) -> tuple[bool, str]:
        # Gather all text to inspect
        all_text = " ".join([
            coaching.get("summary", ""),
            coaching.get("why_played_move_is_weaker", ""),
            coaching.get("why_best_move_is_better", ""),
            coaching.get("key_concept", "")
        ]).lower()

        # Simple pattern checks
        has_mate_claim = bool(re.search(r"\b(checkmate|mate|mating)\b", all_text))
        has_check_claim = bool(re.search(r"\b(check|checks|checking)\b", all_text)) and not has_mate_claim

        if not has_mate_claim and not has_check_claim:
            return True, ""

        # Let's inspect the game lines for checks/mates
        fen_before = analysis.get("fen_before", "")
        if not fen_before:
            return True, ""

        # Check if any move in the lines contains check or checkmate symbols
        best_line = analysis.get("best_line", [])
        played_move_line = analysis.get("played_move_line", [])
        
        san_contains_mate = any("#" in move for move in best_line + played_move_line)
        san_contains_check = any("+" in move for move in best_line + played_move_line) or san_contains_mate

        # Let's also simulate on a board to be absolutely sure
        board = chess.Board(fen_before)
        board_mate = False
        board_check = board.is_check()

        # Run played move line simulation
        temp_board = board.copy()
        for move_san in played_move_line:
            try:
                move = temp_board.parse_san(move_san)
                temp_board.push(move)
                if temp_board.is_checkmate():
                    board_mate = True
                if temp_board.is_check():
                    board_check = True
            except Exception:
                break

        # Run best line simulation
        temp_board = board.copy()
        for move_san in best_line:
            try:
                move = temp_board.parse_san(move_san)
                temp_board.push(move)
                if temp_board.is_checkmate():
                    board_mate = True
                if temp_board.is_check():
                    board_check = True
            except Exception:
                break

        if has_mate_claim and not (san_contains_mate or board_mate):
            return False, "Explanation claims a checkmate or mating threat, but no checkmate was detected in analyzed lines."

        if has_check_claim and not (san_contains_check or board_check):
            return False, "Explanation claims a check, but no check was detected in analyzed lines."

        return True, ""

    @staticmethod
    def validate_material_claims(analysis: dict, coaching: dict) -> tuple[bool, str]:
        all_text = " ".join([
            coaching.get("summary", ""),
            coaching.get("why_played_move_is_weaker", ""),
            coaching.get("why_best_move_is_better", "")
        ]).lower()

        # Detect capture or loss claims
        has_material_claim = bool(re.search(r"\b(loses|lost|hang|hanging|dropped|drops|capture|capturing|takes|take)\b", all_text))
        if not has_material_claim:
            return True, ""

        # Check if PV lines contain any captures
        best_line = analysis.get("best_line", [])
        played_move_line = analysis.get("played_move_line", [])
        has_pv_capture = any("x" in move for move in best_line + played_move_line)

        if has_pv_capture:
            return True, ""

        # Verify piece counts before/after played move
        fen_before = analysis.get("fen_before", "")
        if fen_before:
            try:
                board = chess.Board(fen_before)
                before_count = len(board.piece_map())
                
                player_move_san = analysis.get("player_move", "")
                if player_move_san:
                    board.push_san(player_move_san)
                    after_count = len(board.piece_map())
                    if after_count < before_count:
                        return True, ""
            except Exception:
                pass

        return False, "Explanation claims material is lost or captured, but no captures were found in engine analysis or state changes."

    @staticmethod
    def validate_evaluation_direction(analysis: dict, coaching: dict) -> tuple[bool, str]:
        # If the move was a blunder or mistake, but the explanation claims it is a good/winning move
        classification = analysis.get("classification", "").lower()
        if classification in ["blunder", "mistake"]:
            why_weaker = coaching.get("why_played_move_is_weaker", "").lower()
            # If the explanation is empty or contradicts the valuation
            if "better" in why_weaker and "weaker" not in why_weaker:
                return False, f"Evaluation direction error: Explanation describes the played move as positive/better, contradicting its engine classification of '{classification}'."
        return True, ""

    @staticmethod
    def degrade_explanation(analysis: dict, coaching: dict, issues: list[str]) -> dict:
        """
        Safely degrades coaching content by replacing hallucinated claims with template explanations.
        """
        degraded = coaching.copy()
        
        # Enforce correct classification
        degraded["move_assessment"] = analysis.get("classification", "inaccuracy")

        # Create a safe fallback explanation
        player_move = analysis.get("player_move", "")
        best_move = analysis.get("best_move", "")
        classification = analysis.get("classification", "inaccuracy")
        cp_loss = analysis.get("centipawn_loss", 0)

        fallback_summary = f"The played move {player_move} is classified as a {classification} by the engine."
        fallback_weaker = f"The engine reports a centipawn loss of {cp_loss} for {player_move}. The best continuation suggested is {best_move}."
        fallback_better = f"The recommended move {best_move} keeps the position optimal according to engine calculations."

        # Replace fields if validation failed on claims
        for issue in issues:
            if "assessment" in issue:
                pass # Already handled above
            if "check" in issue or "mate" in issue or "material" in issue or "direction" in issue:
                degraded["summary"] = fallback_summary
                degraded["why_played_move_is_weaker"] = fallback_weaker
                degraded["why_best_move_is_better"] = fallback_better
                degraded["confidence_note"] = "Explanation degraded to fallback due to grounding validator failure: " + issue

        return degraded

