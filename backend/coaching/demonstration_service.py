import logging
from typing import Dict, Optional, Tuple, List
from datetime import datetime
import chess

from coaching.demonstration_models import DemonstrationSession, DemonstrationStatus

logger = logging.getLogger("chess_coach_api")

class DemonstrationService:
    # In-memory session tracking for the prototype
    ACTIVE_DEMONSTRATIONS: Dict[str, DemonstrationSession] = {}

    @classmethod
    def create_demonstration(
        cls,
        player_id: str,
        original_fen: str,
        trigger_event: Optional[str] = None,
        trigger_skill: Optional[str] = None,
        explanation: Optional[str] = None,
        original_move_number: Optional[int] = None,
        demonstration_moves: Optional[List[str]] = None
    ) -> DemonstrationSession:
        
        # Verify valid FEN by parsing it
        try:
            chess.Board(original_fen)
        except ValueError as e:
            raise ValueError(f"Invalid original_fen: {e}")

        demo_moves = demonstration_moves or []
        current_fen = original_fen
        current_index = 0

        # If initial demonstration moves are provided, validate and apply them
        if demo_moves:
            board = chess.Board(original_fen)
            for m in demo_moves:
                try:
                    board.push_san(m)
                except ValueError:
                    raise ValueError(f"Invalid demonstration move {m} in initial sequence.")
            current_fen = board.fen()
            current_index = len(demo_moves)

        session = DemonstrationSession(
            player_id=player_id,
            original_fen=original_fen,
            current_fen=current_fen,
            original_move_number=original_move_number,
            demonstration_moves=demo_moves,
            current_move_index=current_index,
            trigger_event=trigger_event,
            trigger_skill=trigger_skill,
            explanation=explanation,
            status=DemonstrationStatus.ACTIVE
        )
        cls.ACTIVE_DEMONSTRATIONS[session.demonstration_id] = session
        logger.info(f"Created demonstration session {session.demonstration_id} for player {player_id}")
        return session

    @classmethod
    def get_demonstration(cls, demonstration_id: str) -> DemonstrationSession:
        session = cls.ACTIVE_DEMONSTRATIONS.get(demonstration_id)
        if not session:
            raise KeyError(f"Demonstration session {demonstration_id} not found.")
        return session

    @classmethod
    def _recalculate_fen(cls, original_fen: str, moves: List[str], target_index: int) -> str:
        board = chess.Board(original_fen)
        for i in range(target_index):
            try:
                board.push_san(moves[i])
            except ValueError:
                # Should not happen as moves are validated when applied, but safeguard
                logger.error(f"Failed to rebuild FEN with move {moves[i]}")
                raise ValueError(f"Corrupted move history: {moves[i]} is illegal in the sequence.")
        return board.fen()

    @classmethod
    def apply_move(cls, demonstration_id: str, move_san: str) -> DemonstrationSession:
        session = cls.get_demonstration(demonstration_id)
        if session.status not in (DemonstrationStatus.ACTIVE, DemonstrationStatus.REWOUND):
            raise ValueError(f"Cannot apply move in status: {session.status}")

        board = chess.Board(session.current_fen)
        try:
            board.push_san(move_san)
        except ValueError:
            raise ValueError(f"Illegal move {move_san} for the current demonstration position.")

        # If a move is made that differs from history ahead, truncate the history
        if session.current_move_index < len(session.demonstration_moves):
            # Check if it matches existing move
            if session.demonstration_moves[session.current_move_index] != move_san:
                # Truncate and replace
                session.demonstration_moves = session.demonstration_moves[:session.current_move_index]
                session.demonstration_moves.append(move_san)
            else:
                # Moving forward along existing line, nothing else needed
                pass
        else:
            session.demonstration_moves.append(move_san)

        session.current_move_index += 1
        session.current_fen = board.fen()
        session.status = DemonstrationStatus.ACTIVE
        session.updated_at = datetime.utcnow()
        return session

    @classmethod
    def apply_line(cls, demonstration_id: str, moves_san: List[str]) -> DemonstrationSession:
        """
        Applies a sequence of legal demonstration moves atomically.
        Validates all moves first to prevent partial state mutation on illegal line.
        """
        session = cls.get_demonstration(demonstration_id)
        if session.status not in (DemonstrationStatus.ACTIVE, DemonstrationStatus.REWOUND):
            raise ValueError(f"Cannot apply move line in status: {session.status}")

        board = chess.Board(session.current_fen)
        for m in moves_san:
            try:
                board.push_san(m)
            except ValueError:
                raise ValueError(f"Illegal move '{m}' in demonstration line.")

        for m in moves_san:
            cls.apply_move(demonstration_id, m)

        return cls.get_demonstration(demonstration_id)

    @classmethod
    def rewind(cls, demonstration_id: str, rewind_to_beginning: bool = False) -> DemonstrationSession:
        session = cls.get_demonstration(demonstration_id)
        if session.status in (DemonstrationStatus.RETRY_PENDING, DemonstrationStatus.RETRY_COMPLETED, DemonstrationStatus.RESTORED, DemonstrationStatus.CANCELLED, DemonstrationStatus.COMPLETED):
            raise ValueError(f"Cannot rewind demonstration in status: {session.status}")

        if session.current_move_index == 0:
            return session # Already at beginning

        if rewind_to_beginning:
            session.current_move_index = 0
            session.current_fen = session.original_fen
        else:
            session.current_move_index -= 1
            session.current_fen = cls._recalculate_fen(session.original_fen, session.demonstration_moves, session.current_move_index)

        session.status = DemonstrationStatus.REWOUND
        session.updated_at = datetime.utcnow()
        return session

    @classmethod
    def pause_demonstration(cls, demonstration_id: str) -> DemonstrationSession:
        session = cls.get_demonstration(demonstration_id)
        if session.status not in (DemonstrationStatus.ACTIVE, DemonstrationStatus.REWOUND):
            raise ValueError("Can only pause an ACTIVE or REWOUND demonstration.")
        session.status = DemonstrationStatus.PAUSED
        session.updated_at = datetime.utcnow()
        return session

    @classmethod
    def resume_demonstration(cls, demonstration_id: str) -> DemonstrationSession:
        session = cls.get_demonstration(demonstration_id)
        if session.status != DemonstrationStatus.PAUSED:
            raise ValueError("Can only resume a PAUSED demonstration.")
        session.status = DemonstrationStatus.ACTIVE
        session.updated_at = datetime.utcnow()
        return session
    
    @classmethod
    def restore_original(cls, demonstration_id: str) -> DemonstrationSession:
        """
        Explicit restoration operation. The demonstration ends and original FEN is returned.
        Does not mutate the caller's real game board, just provides an explicit end point.
        """
        session = cls.get_demonstration(demonstration_id)
        session.status = DemonstrationStatus.RESTORED
        session.current_fen = session.original_fen
        session.current_move_index = 0
        session.updated_at = datetime.utcnow()
        return session

    @classmethod
    def complete_and_prepare_retry(cls, demonstration_id: str) -> DemonstrationSession:
        """
        Transitions the demonstration to a RETRY_PENDING state 
        where the player faces the original position again.
        """
        session = cls.get_demonstration(demonstration_id)
        if session.status in (DemonstrationStatus.RESTORED, DemonstrationStatus.CANCELLED, DemonstrationStatus.RETRY_COMPLETED):
            raise ValueError(f"Cannot retry from status: {session.status}")
        
        session.status = DemonstrationStatus.RETRY_PENDING
        session.current_fen = session.original_fen
        session.current_move_index = 0
        session.updated_at = datetime.utcnow()
        return session

    @classmethod
    def record_retry_move(cls, demonstration_id: str, retry_move_san: str, original_bad_move: Optional[str] = None) -> DemonstrationSession:
        session = cls.get_demonstration(demonstration_id)
        if session.status != DemonstrationStatus.RETRY_PENDING:
            raise ValueError("Retry is only allowed when status is RETRY_PENDING")
            
        board = chess.Board(session.original_fen)
        try:
            board.push_san(retry_move_san)
        except ValueError:
            raise ValueError(f"Illegal retry move {retry_move_san} for the original position.")

        session.retry_move = retry_move_san
        if original_bad_move:
            session.retry_avoided_original_error = (retry_move_san != original_bad_move)
            
        session.current_fen = board.fen()
        session.status = DemonstrationStatus.RETRY_COMPLETED
        session.updated_at = datetime.utcnow()
        return session

    @classmethod
    def _clear_all_for_testing(cls) -> None:
        """Helper for test isolation."""
        cls.ACTIVE_DEMONSTRATIONS.clear()
