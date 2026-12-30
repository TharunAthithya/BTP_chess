"""
Comprehensive unit, integration, and edge-case tests for the Phase 2 Skill Engine.

Ensures deterministic behavior, test database isolation, backward compatibility,
and full coverage of acceptance criteria.
"""

import pytest
import sqlite3
from analysis.chess_interpreter import ChessEvent, EventType, Severity, EventTheme
from skills.models import (
    SkillStatus, SkillCategory, SkillDefinition, PlayerSkillState,
    SkillEvidence, SupportingHabit, CoachingJourney
)
from skills.taxonomy import (
    FOUNDATION_SKILL_IDS, FOUNDATION_SKILLS, SUPPORTING_HABITS,
    get_foundation_skills, get_skill_definition, get_supporting_habit
)
from skills.mapper import map_event_to_evidence, map_events_to_evidence
from skills.state import (
    calculate_evidence_weight, calculate_updated_confidence,
    calculate_mastery, determine_status
)
from skills.service import (
    init_player_skills, get_player_skill_states, get_skill_state,
    update_skill_state, process_chess_event, get_primary_skill, get_coaching_journey
)



# =============================================================================
# 1. TAXONOMY TESTS
# =============================================================================

def test_foundation_skills_taxonomy_count():
    skills = get_foundation_skills()
    assert len(skills) == 5
    assert len(FOUNDATION_SKILL_IDS) == 5
    assert len(FOUNDATION_SKILLS) == 5


def test_foundation_skill_identifiers():
    expected_ids = {
        "threat_awareness",
        "piece_safety",
        "move_verification",
        "checks_captures_threats",
        "basic_calculation"
    }
    assert set(FOUNDATION_SKILL_IDS) == expected_ids


def test_foundation_skill_fields():
    for skill in get_foundation_skills():
        assert isinstance(skill.id, str) and len(skill.id) > 0
        assert isinstance(skill.name, str) and len(skill.name) > 0
        assert isinstance(skill.description, str) and len(skill.description) > 0
        assert isinstance(skill.category, SkillCategory)
        assert isinstance(skill.priority, int) and skill.priority > 0
        assert skill.active is True


def test_taxonomy_is_deterministic():
    skills1 = [s.dict() for s in get_foundation_skills()]
    skills2 = [s.dict() for s in get_foundation_skills()]
    assert skills1 == skills2


# =============================================================================
# 2. DATABASE PERSISTENCE & ISOLATION TESTS
# =============================================================================

def test_database_table_exists(isolated_db):
    import database
    with database.get_connection() as conn:
        cursor = conn.cursor()
        tables = [row[0] for row in cursor.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        assert "player_skills" in tables
        assert "skill_evidence" in tables


def test_idempotent_skill_initialization(isolated_db):
    player_id = "test_user_init"
    states1 = init_player_skills(player_id)
    assert len(states1) == 5

    # Second initialization must not duplicate records
    states2 = init_player_skills(player_id)
    assert len(states2) == 5
    assert [s.skill_id for s in states1] == [s.skill_id for s in states2]


def test_player_skill_unique_constraint(isolated_db):
    player_id = "test_unique_user"
    init_player_skills(player_id)

    import database
    with pytest.raises(sqlite3.IntegrityError):
        with database.get_connection() as conn:
            conn.execute(
                "INSERT INTO player_skills (player_id, skill_id, confidence) VALUES (?, ?, ?)",
                (player_id, "piece_safety", 0.9)
            )


def test_player_isolation(isolated_db):
    player_a = "player_alpha"
    player_b = "player_beta"

    init_player_skills(player_a)
    init_player_skills(player_b)

    # Give Player A piece safety evidence
    ev = SkillEvidence(
        player_id=player_a,
        skill_id="piece_safety",
        event_type="HANGING_PIECE",
        severity="HIGH",
        evaluation_loss=2.0,
        is_positive=False
    )
    update_skill_state(player_a, ev)

    state_a = get_skill_state(player_a, "piece_safety")
    state_b = get_skill_state(player_b, "piece_safety")

    assert state_a.evidence_count == 1
    assert state_b.evidence_count == 0
    assert state_a.confidence < state_b.confidence


# =============================================================================
# 3. EVENT MAPPER TESTS
# =============================================================================

def test_map_hanging_piece_event():
    evt = ChessEvent(
        event_type=EventType.HANGING_PIECE,
        severity=Severity.HIGH,
        theme=EventTheme.PIECE_SAFETY,
        move="Nf3",
        evaluation_before=0.0,
        evaluation_after=-2.5,
        evaluation_loss=2.5,
        side="white",
        piece="knight",
        square="f3"
    )
    evidence = map_event_to_evidence(evt, player_id="p1")
    assert len(evidence) == 2
    assert evidence[0].skill_id == "piece_safety"
    assert evidence[0].relevance == "primary"
    assert evidence[1].skill_id == "move_verification"
    assert evidence[1].relevance == "secondary"


def test_map_all_event_types():
    event_mappings = [
        (EventType.HANGING_PIECE, "piece_safety"),
        (EventType.MISSED_THREAT, "threat_awareness"),
        (EventType.FORK, "threat_awareness"),
        (EventType.PIN, "threat_awareness"),
        (EventType.SKEWER, "threat_awareness"),
        (EventType.KING_SAFETY_FAILURE, "threat_awareness"),
        (EventType.CALCULATION_FAILURE, "basic_calculation"),
    ]

    for evt_type, expected_primary in event_mappings:
        evt = ChessEvent(
            event_type=evt_type,
            severity=Severity.MEDIUM,
            theme=EventTheme.TACTICS,
            move="e4",
            evaluation_before=0.0,
            evaluation_after=-1.0,
            evaluation_loss=1.0,
            side="white"
        )
        evidence = map_event_to_evidence(evt, player_id="p1")
        assert len(evidence) >= 1
        assert evidence[0].skill_id == expected_primary


def test_map_unknown_event_type_gracefully():
    # Construct an event with unmapped or unexpected event_type
    class UnknownEvent:
        event_type = "UNKNOWN_CUSTOM_EVENT"
        severity = Severity.LOW
        move = "e4"
        confidence = 1.0
        evaluation_loss = 0.0

    evidence = map_event_to_evidence(UnknownEvent(), player_id="p1")
    assert evidence == []


# =============================================================================
# 4. MATHEMATICAL ENGINE & WEIGHTING TESTS
# =============================================================================

def test_evidence_weight_calculation():
    critical_ev = SkillEvidence(
        player_id="p1", skill_id="piece_safety", event_type="HANGING_PIECE",
        severity="CRITICAL", confidence=1.0, evaluation_loss=4.0, relevance="primary"
    )
    low_ev = SkillEvidence(
        player_id="p1", skill_id="piece_safety", event_type="HANGING_PIECE",
        severity="LOW", confidence=0.8, evaluation_loss=0.2, relevance="secondary"
    )

    w_crit = calculate_evidence_weight(critical_ev)
    w_low = calculate_evidence_weight(low_ev)

    assert w_crit > w_low
    assert 0.05 <= w_crit <= 1.0
    assert 0.05 <= w_low <= 1.0


def test_confidence_update_boundaries():
    conf = 0.5
    # Negative evidence decreases confidence
    conf_after_neg = calculate_updated_confidence(conf, weight=0.5, is_positive=False, evidence_count=5)
    assert 0.0 <= conf_after_neg < conf

    # Positive evidence increases confidence
    conf_after_pos = calculate_updated_confidence(conf, weight=0.5, is_positive=True, evidence_count=5)
    assert conf < conf_after_pos <= 1.0

    # Ensure hard bounds at 0.0 and 1.0
    assert calculate_updated_confidence(0.0, weight=1.0, is_positive=False, evidence_count=5) == 0.0
    assert calculate_updated_confidence(1.0, weight=1.0, is_positive=True, evidence_count=5) == 1.0


def test_mastery_different_from_confidence():
    # 10 positive evidences -> high mastery
    m_high = calculate_mastery(evidence_count=10, score=90.0, confidence=0.9)
    # 10 negative evidences -> low mastery despite initial confidence
    m_low = calculate_mastery(evidence_count=10, score=20.0, confidence=0.9)

    assert m_high > m_low
    assert 0.0 <= m_high <= 1.0
    assert 0.0 <= m_low <= 1.0


# =============================================================================
# 5. STATUS TRANSITION ENGINE TESTS
# =============================================================================

def test_status_transitions():
    # New state (< 3 evidence)
    s_new = determine_status(
        evidence_count=2, confidence=0.5, score=50.0, mastery=0.1,
        current_status=SkillStatus.NEW, latest_evidence_is_positive=False
    )
    assert s_new == SkillStatus.NEW

    # Learning state (evidence >= 3, mastery < 0.4)
    s_learn = determine_status(
        evidence_count=4, confidence=0.4, score=40.0, mastery=0.2,
        current_status=SkillStatus.NEW, latest_evidence_is_positive=True
    )
    assert s_learn == SkillStatus.LEARNING

    # Developing state (mastery >= 0.4)
    s_dev = determine_status(
        evidence_count=6, confidence=0.6, score=60.0, mastery=0.5,
        current_status=SkillStatus.LEARNING, latest_evidence_is_positive=True
    )
    assert s_dev == SkillStatus.DEVELOPING

    # Stable state (mastery >= 0.7)
    s_stable = determine_status(
        evidence_count=8, confidence=0.75, score=77.0, mastery=0.75,
        current_status=SkillStatus.DEVELOPING, latest_evidence_is_positive=True
    )
    assert s_stable == SkillStatus.STABLE

    # Mastered state (mastery >= 0.85, confidence >= 0.7)
    s_master = determine_status(
        evidence_count=12, confidence=0.88, score=88.0, mastery=0.90,
        current_status=SkillStatus.STABLE, latest_evidence_is_positive=True
    )
    assert s_master == SkillStatus.MASTERED

    # Refresh state (Severe blunder from STABLE/MASTERED)
    s_refresh = determine_status(
        evidence_count=13, confidence=0.70, score=70.0, mastery=0.80,
        current_status=SkillStatus.MASTERED, latest_evidence_is_positive=False,
        latest_severity="CRITICAL"
    )
    assert s_refresh == SkillStatus.REFRESH


# =============================================================================
# 6. PRIMARY SKILL SELECTION & COLD START TESTS
# =============================================================================

def test_primary_skill_cold_start(isolated_db):
    player_id = "cold_start_player"
    res = get_primary_skill(player_id)
    assert res["primary_skill"] is None
    assert res["reason"] == "INSUFFICIENT_EVIDENCE"


def test_primary_skill_selection_after_evidence(isolated_db):
    player_id = "active_learner"
    init_player_skills(player_id)

    # Add 4 negative pieces of evidence specifically for piece_safety
    for _ in range(4):
        ev = SkillEvidence(
            player_id=player_id,
            skill_id="piece_safety",
            event_type="HANGING_PIECE",
            severity="HIGH",
            evaluation_loss=3.0,
            is_positive=False
        )
        update_skill_state(player_id, ev)

    res = get_primary_skill(player_id)
    assert res["primary_skill"] is not None
    assert res["primary_skill"].skill_id == "piece_safety"
    assert res["supporting_habit"] is not None
    assert res["supporting_habit"].skill_id == "piece_safety"


# =============================================================================
# 7. COACHING JOURNEY SERVICE TESTS
# =============================================================================

def test_get_coaching_journey_structure(isolated_db):
    player_id = "journey_player"
    init_player_skills(player_id)

    journey = get_coaching_journey(player_id)
    assert "journey_state" in journey
    assert journey["journey_state"] == "COLD_START"
    assert "primary_skill" in journey
    assert "recent_evidence_summary" in journey
    assert "maintenance_skills" in journey
    assert "refresh_skills" in journey


# =============================================================================
# 8. API INTEGRATION TESTS
# =============================================================================

def test_api_get_skills(research_client):
    response = research_client.get("/api/skills")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 5
    skill_ids = [s["id"] for s in data]
    assert "piece_safety" in skill_ids


def test_api_get_player_skills(signed_in):
    client, player_id = signed_in()
    response = client.get(f"/api/players/{player_id}/skills")
    assert response.status_code == 200
    data = response.json()
    assert data["player_id"] == player_id
    assert len(data["skills"]) == 5


def test_api_get_primary_skill(signed_in):
    client, player_id = signed_in()
    response = client.get(f"/api/players/{player_id}/skills/primary")
    assert response.status_code == 200
    data = response.json()
    assert data["player_id"] == player_id
    assert data["reason"] == "INSUFFICIENT_EVIDENCE"


def test_api_get_coaching_journey(signed_in):
    client, player_id = signed_in()
    response = client.get(f"/api/players/{player_id}/coaching-journey")
    assert response.status_code == 200
    data = response.json()
    assert "journey_state" in data


# =============================================================================
# 9. EDGE CASES & BOUNDARY TESTS
# =============================================================================

def test_edge_cases_and_boundaries(isolated_db):
    player_id = "edge_case_user"

    # Extreme evaluation loss
    ev_extreme = SkillEvidence(
        player_id=player_id,
        skill_id="basic_calculation",
        event_type="CALCULATION_FAILURE",
        severity="CRITICAL",
        evaluation_loss=99.0,
        confidence=1.0,
        is_positive=False
    )
    state = update_skill_state(player_id, ev_extreme)
    assert 0.0 <= state.confidence <= 1.0
    assert 0.0 <= state.mastery <= 1.0

    # Zero evaluation loss
    ev_zero = SkillEvidence(
        player_id=player_id,
        skill_id="basic_calculation",
        event_type="CALCULATION_FAILURE",
        severity="LOW",
        evaluation_loss=0.0,
        confidence=0.5,
        is_positive=True
    )
    state_zero = update_skill_state(player_id, ev_zero)
    assert 0.0 <= state_zero.confidence <= 1.0
    assert 0.0 <= state_zero.mastery <= 1.0


def test_a_knight_checkmate_is_not_called_a_fork():
    import chess
    from training.skill_registry import evaluate_fork
    smothered = chess.Board('6rk/6pp/7N/8/8/8/8/6K1 w - - 0 1')
    mate = chess.Move.from_uci('h6f7')
    after = smothered.copy()
    after.push(mate)
    assert after.is_checkmate() and not evaluate_fork(smothered, mate, 'fork')
    fork = chess.Board('4k3/8/8/1N6/8/8/8/r3K3 w - - 0 1')
    fork.set_piece_at(chess.A8, chess.Piece.from_symbol('r'))
    assert evaluate_fork(fork, chess.Move.from_uci('b5c7'), 'fork')
