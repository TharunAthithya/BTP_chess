"""
Skill Taxonomy Registry for Phase 2.

Manages the initial five foundation skills and their supporting habits.
Designed to be extensible for future skill additions without system redesign.
"""

from typing import Dict, List, Optional
from skills.models import SkillDefinition, SkillCategory, SupportingHabit


# -----------------------------------------------------------------------------
# Foundation Skill Definitions (Exactly 5)
# -----------------------------------------------------------------------------

FOUNDATION_SKILLS: Dict[str, SkillDefinition] = {
    "threat_awareness": SkillDefinition(
        id="threat_awareness",
        name="Threat Awareness",
        description="Ability to detect, evaluate, and proactively address opponent checks, captures, and tactical threats.",
        category=SkillCategory.TACTICS,
        priority=1,
        active=True
    ),
    "piece_safety": SkillDefinition(
        id="piece_safety",
        name="Piece Safety",
        description="Ability to keep all pieces defended and prevent hanging material or undefended targets.",
        category=SkillCategory.PIECE_SAFETY,
        priority=2,
        active=True
    ),
    "move_verification": SkillDefinition(
        id="move_verification",
        name="Move Verification",
        description="Discipline of performing a pre-move sanity check to ensure target square is safe before playing.",
        category=SkillCategory.CALCULATION,
        priority=3,
        active=True
    ),
    "checks_captures_threats": SkillDefinition(
        id="checks_captures_threats",
        name="Checks/Captures/Threats",
        description="Habit of systematically scanning forcing candidate moves (Checks, Captures, Threats) every turn.",
        category=SkillCategory.TACTICS,
        priority=4,
        active=True
    ),
    "basic_calculation": SkillDefinition(
        id="basic_calculation",
        name="Basic Calculation",
        description="Ability to calculate short forcing variations (1-3 plies) and visualize board states accurately.",
        category=SkillCategory.CALCULATION,
        priority=5,
        active=True
    ),
}

# Machine-readable IDs in stable priority order
FOUNDATION_SKILL_IDS: List[str] = [
    "threat_awareness",
    "piece_safety",
    "move_verification",
    "checks_captures_threats",
    "basic_calculation"
]


# -----------------------------------------------------------------------------
# Supporting Habit Registry
# -----------------------------------------------------------------------------

SUPPORTING_HABITS: Dict[str, SupportingHabit] = {
    "threat_awareness": SupportingHabit(
        id="habit_threat_awareness",
        skill_id="threat_awareness",
        name="Checks, Captures & Threats Scan",
        description="Before every move, identify opponent's checks, captures and threats."
    ),
    "piece_safety": SupportingHabit(
        id="habit_piece_safety",
        skill_id="piece_safety",
        name="Pre-Move Piece Safety Verification",
        description="Before moving, verify whether your destination piece can be captured."
    ),
    "move_verification": SupportingHabit(
        id="habit_move_verification",
        skill_id="move_verification",
        name="Final Blunder Check",
        description="Perform a final blunder-check before committing the move."
    ),
    "checks_captures_threats": SupportingHabit(
        id="habit_checks_captures_threats",
        skill_id="checks_captures_threats",
        name="Forcing Move Candidate Search",
        description="Scan forcing moves before choosing a move."
    ),
    "basic_calculation": SupportingHabit(
        id="habit_basic_calculation",
        skill_id="basic_calculation",
        name="2-3 Ply Calculation Routine",
        description="Calculate forcing responses for 2–3 plies before committing."
    ),
}


# -----------------------------------------------------------------------------
# Helper Functions
# -----------------------------------------------------------------------------

def get_foundation_skills() -> List[SkillDefinition]:
    """Returns list of the 5 foundation skill definitions ordered by priority."""
    return [FOUNDATION_SKILLS[sid] for sid in FOUNDATION_SKILL_IDS]


def get_skill_definition(skill_id: str) -> Optional[SkillDefinition]:
    """Returns SkillDefinition for a given skill_id, or None if unknown."""
    return FOUNDATION_SKILLS.get(skill_id)


def get_supporting_habit(skill_id: str) -> Optional[SupportingHabit]:
    """Returns SupportingHabit associated with a skill_id, or None if unavailable."""
    return SUPPORTING_HABITS.get(skill_id)
