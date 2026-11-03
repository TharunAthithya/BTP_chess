"""
Concept Registry — structured chess concept hierarchy with prerequisite relationships.

Every concept that Aura teaches is registered here with its prerequisites, difficulty,
related skills, and metadata.  The registry is in-memory (no database migration needed)
and is the single source of truth for prerequisite queries.

Usage:
    from learning_intelligence.concept_registry import get_concept, prerequisites_for
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ChessConcept:
    """Immutable definition of a chess concept in the learning hierarchy."""
    id: str
    name: str
    description: str
    category: str                           # 'foundations', 'tactics', 'strategy', 'endgame'
    difficulty: int                         # 1 (beginner) – 5 (advanced)
    prerequisites: tuple[str, ...] = ()     # IDs of concepts that should be understood first
    related_skills: tuple[str, ...] = ()    # IDs of Learn/Improve skill families that exercise this concept
    common_mistakes: tuple[str, ...] = ()   # Typical beginner misconceptions
    board_habit: str = ''                   # One-sentence reusable habit


# ---------------------------------------------------------------------------
# Concept definitions
# ---------------------------------------------------------------------------

_CONCEPTS: Dict[str, ChessConcept] = {}


def _register(*concepts: ChessConcept) -> None:
    for c in concepts:
        _CONCEPTS[c.id] = c


# ── Foundations ────────────────────────────────────────────────────────────

_register(
    ChessConcept(
        id='piece_movement',
        name='How pieces move',
        description='Each chess piece moves in a specific pattern. Knights jump in an L-shape, '
                    'bishops slide diagonally, rooks slide along ranks and files, the queen combines '
                    'rook and bishop movement, the king moves one square in any direction, and '
                    'pawns advance forward but capture diagonally.',
        category='foundations',
        difficulty=1,
        common_mistakes=(
            'Thinking knights can be blocked by pieces in between.',
            'Forgetting that pawns capture diagonally, not straight ahead.',
            'Overlooking that the king can move in all eight directions.',
        ),
        board_habit='Before moving, trace each piece\'s possible destinations in your mind.',
    ),
    ChessConcept(
        id='piece_values',
        name='Piece values',
        description='Pieces have approximate relative values: pawn ≈ 1, knight ≈ 3, bishop ≈ 3, '
                    'rook ≈ 5, queen ≈ 9. The king cannot be assigned a value because losing it '
                    'ends the game. These values are guides, not absolute rules — position and '
                    'activity can make a piece worth more or less than its nominal value.',
        category='foundations',
        difficulty=1,
        prerequisites=('piece_movement',),
        common_mistakes=(
            'Trading a rook for a knight without compensation.',
            'Treating all pieces as equally important.',
            'Ignoring that a well-placed knight can be worth more than a passive rook.',
        ),
        board_habit='Before any exchange, compare the total material lost and gained.',
    ),
    ChessConcept(
        id='captures_and_exchanges',
        name='Captures and exchanges',
        description='A capture removes an opponent\'s piece from the board. An exchange is a '
                    'sequence of captures where both sides give up material. Before capturing, '
                    'count attackers and defenders on the target square to see whether the '
                    'exchange is favourable.',
        category='foundations',
        difficulty=1,
        prerequisites=('piece_movement', 'piece_values'),
        common_mistakes=(
            'Capturing a defended piece without checking the recapture.',
            'Counting only the first capture without following the full exchange.',
        ),
        board_habit='Before capturing, count: how many of my pieces attack this square, and how many defend it?',
    ),
    ChessConcept(
        id='check_and_checkmate',
        name='Check and checkmate',
        description='Check means the king is attacked. The player in check must escape: move the '
                    'king, block the attack, or capture the attacker. If none of these is possible, '
                    'it is checkmate and the game is over.',
        category='foundations',
        difficulty=1,
        prerequisites=('piece_movement',),
        common_mistakes=(
            'Forgetting that you must get out of check — no other move is legal.',
            'Not considering all three escape methods (move, block, capture).',
            'Confusing check with checkmate.',
        ),
        board_habit='When in check, always consider: can the king move, can I block, can I capture?',
    ),
    ChessConcept(
        id='piece_safety',
        name='Piece safety',
        description='Before committing a move, check whether your pieces are under attack and '
                    'whether your destination square is safe. A piece that can be captured without '
                    'adequate compensation is called "hanging".',
        category='foundations',
        difficulty=2,
        prerequisites=('captures_and_exchanges',),
        related_skills=('safety',),
        common_mistakes=(
            'Moving to a square that is attacked by the opponent.',
            'Leaving a piece undefended after moving another piece away.',
            'Focusing only on your plan without checking what the opponent can capture.',
        ),
        board_habit='After choosing a move, ask: "What can my opponent capture after this?"',
    ),
    ChessConcept(
        id='development',
        name='Opening development',
        description='Development means bringing knights and bishops from their starting squares '
                    'into active positions. Good development controls the centre, prepares '
                    'castling, and connects the rooks.',
        category='foundations',
        difficulty=2,
        prerequisites=('piece_movement', 'piece_safety'),
        related_skills=('development',),
        common_mistakes=(
            'Moving the same piece repeatedly in the opening.',
            'Developing the queen too early, exposing it to attack.',
            'Ignoring castling and leaving the king in the centre.',
        ),
        board_habit='In the opening, ask: which undeveloped piece can improve safely?',
    ),
)

# ── Tactical patterns ─────────────────────────────────────────────────────

_register(
    ChessConcept(
        id='tactical_awareness',
        name='Tactical awareness',
        description='Before every move, scan for forcing moves: checks, captures, and threats. '
                    'These are the most important candidate moves because they limit the opponent\'s '
                    'options and can win material or deliver checkmate.',
        category='tactics',
        difficulty=2,
        prerequisites=('check_and_checkmate', 'captures_and_exchanges'),
        common_mistakes=(
            'Choosing a quiet move without first checking forcing alternatives.',
            'Looking only at your own threats without seeing what the opponent threatens.',
        ),
        board_habit='Every turn: checks, captures, threats — for both sides. Then choose.',
    ),
    ChessConcept(
        id='knight_fork',
        name='Knight fork',
        description='A knight fork is a single knight move that attacks two or more valuable '
                    'pieces simultaneously. Because a knight\'s L-shaped movement is unique and '
                    'cannot be blocked, forks are especially powerful when one of the targets is '
                    'the king (a "royal fork"), since check must be answered first.',
        category='tactics',
        difficulty=2,
        prerequisites=('piece_movement', 'piece_values', 'tactical_awareness'),
        related_skills=('fork',),
        common_mistakes=(
            'Seeing the two targets but not checking whether the fork square is safe.',
            'Missing that the opponent can simply move one target to defend the other.',
            'Forgetting to verify that the fork wins material after the forced sequence.',
        ),
        board_habit='Before moving, ask: "Does either knight have a safe double attack?"',
    ),
    ChessConcept(
        id='absolute_pin',
        name='Absolute pin',
        description='An absolute pin occurs when a piece cannot legally move because doing so '
                    'would expose its own king to check. The pinning piece (a bishop, rook, or '
                    'queen) attacks along a line through the pinned piece to the king. Recognising '
                    'pins lets you add pressure to the immobilised piece.',
        category='tactics',
        difficulty=2,
        prerequisites=('piece_movement', 'check_and_checkmate', 'tactical_awareness'),
        related_skills=('pin',),
        common_mistakes=(
            'Confusing absolute pins (to the king) with relative pins (to a valuable piece).',
            'Assuming a pinned piece is immediately lost — it may still capture along the pin line.',
            'Not looking for ways to add more pressure to the pinned piece.',
        ),
        board_habit='Scan every open file, rank, and diagonal for a piece hidden behind another.',
    ),
    ChessConcept(
        id='mating_pattern',
        name='Mating patterns',
        description='Checkmate requires the king to have no escape: no safe squares, no way to '
                    'block, and no way to capture the attacker. Common patterns include back-rank '
                    'mate (rook or queen delivers check on the last rank while pawns block the '
                    'king), supported queen mate, and two-rook mating nets.',
        category='tactics',
        difficulty=3,
        prerequisites=('check_and_checkmate', 'piece_safety', 'tactical_awareness'),
        related_skills=('mate',),
        common_mistakes=(
            'Counting only the checking piece without verifying that all escape squares are covered.',
            'Overlooking that a defender can block or capture the checking piece.',
            'Seeing a check without confirming it is actually mate.',
        ),
        board_habit='Before every move, count both kings\' escape squares and look for forcing checks.',
    ),
)

# ── Strategy & Endgames (lighter coverage for now) ─────────────────────────

_register(
    ChessConcept(
        id='endgame_basics',
        name='Basic endgames',
        description='In endgames the king becomes an active piece. Accurate calculation of pawn '
                    'races, king opposition, and careful exchanges decides the outcome.',
        category='endgame',
        difficulty=3,
        prerequisites=('piece_values', 'check_and_checkmate', 'piece_safety'),
        related_skills=('endgame',),
        common_mistakes=(
            'Keeping the king passive on the back rank in the endgame.',
            'Trading into a lost pawn endgame without calculating the race.',
        ),
        board_habit='Before an endgame trade, visualise the position after the exchange.',
    ),
)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_concept(concept_id: str) -> Optional[ChessConcept]:
    """Return the concept definition, or None if unknown."""
    return _CONCEPTS.get(concept_id)


def all_concepts() -> List[ChessConcept]:
    """Return all registered concepts ordered by difficulty then name."""
    return sorted(_CONCEPTS.values(), key=lambda c: (c.difficulty, c.name))


def prerequisites_for(concept_id: str) -> List[ChessConcept]:
    """
    Return the transitive prerequisite chain for *concept_id*, ordered from
    most fundamental to most advanced.  Each prerequisite appears at most once.
    """
    visited: Set[str] = set()
    result: List[ChessConcept] = []

    def _walk(cid: str) -> None:
        if cid in visited:
            return
        visited.add(cid)
        concept = _CONCEPTS.get(cid)
        if concept is None:
            return
        for pre_id in concept.prerequisites:
            _walk(pre_id)
        result.append(concept)

    concept = _CONCEPTS.get(concept_id)
    if concept is None:
        return []
    for pre_id in concept.prerequisites:
        _walk(pre_id)
    return result


def direct_prerequisites(concept_id: str) -> List[ChessConcept]:
    """Return only the immediate (non-transitive) prerequisites."""
    concept = _CONCEPTS.get(concept_id)
    if concept is None:
        return []
    return [_CONCEPTS[pid] for pid in concept.prerequisites if pid in _CONCEPTS]


def concepts_for_skill(skill_key: str) -> List[ChessConcept]:
    """Return all concepts whose *related_skills* include *skill_key*."""
    return [c for c in _CONCEPTS.values() if skill_key in c.related_skills]


# Mapping from Learn/Improve skill keys to their primary concept ID
SKILL_TO_CONCEPT: Dict[str, str] = {
    'fork': 'knight_fork',
    'pin': 'absolute_pin',
    'mate': 'mating_pattern',
    'safety': 'piece_safety',
    'development': 'development',
    'endgame': 'endgame_basics',
    'fork_defense': 'knight_fork',         # shares knowledge base
    'tactics': 'tactical_awareness',
}
