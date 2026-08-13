import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

import database

logger = logging.getLogger("chess_coach_player_dna")

# Default rating-band priors for Model 1 & 3
RATING_BAND_PRIORS = {
    "beginner": { # 600-900
        "time_management": {"value": 35.0, "confidence": 40.0},
        "fork_recognition": {"value": 30.0, "confidence": 40.0},
        "calculation_depth": {"value": 25.0, "confidence": 40.0},
        "piece_safety": {"value": 35.0, "confidence": 40.0},
        "opening_repertoire": {"value": 30.0, "confidence": 30.0},
        "endgame_conversion": {"value": 25.0, "confidence": 30.0},
    },
    "intermediate": { # 1200-1500
        "time_management": {"value": 55.0, "confidence": 45.0},
        "fork_recognition": {"value": 60.0, "confidence": 45.0},
        "calculation_depth": {"value": 50.0, "confidence": 45.0},
        "piece_safety": {"value": 65.0, "confidence": 45.0},
        "opening_repertoire": {"value": 55.0, "confidence": 35.0},
        "endgame_conversion": {"value": 50.0, "confidence": 35.0},
    },
    "advanced": { # 1800+
        "time_management": {"value": 80.0, "confidence": 50.0},
        "fork_recognition": {"value": 85.0, "confidence": 50.0},
        "calculation_depth": {"value": 75.0, "confidence": 50.0},
        "piece_safety": {"value": 85.0, "confidence": 50.0},
        "opening_repertoire": {"value": 75.0, "confidence": 40.0},
        "endgame_conversion": {"value": 75.0, "confidence": 40.0},
    }
}

# Signal Tiers for Model 1 (minimum observations before confident)
TRAIT_FAST_SIGNAL = ["time_management", "piece_safety"]
TRAIT_MEDIUM_SIGNAL = ["fork_recognition", "calculation_depth"]
TRAIT_SLOW_SIGNAL = ["opening_repertoire", "endgame_conversion"]


def get_rating_band(rating: int) -> str:
    if rating < 1000:
        return "beginner"
    elif rating < 1600:
        return "intermediate"
    else:
        return "advanced"


# --- MODEL 1 & 2: Trait Profile & Confidence Engine ---

def get_player_dna_traits(user_id: str, player_rating: int = 1250) -> List[Dict[str, Any]]:
    """
    Retrieves all DNA traits for user. If empty, initializes rating-band priors.
    """
    rows = database.query_all("SELECT * FROM player_dna_traits WHERE user_id = ?", (user_id,))
    if not rows:
        band = get_rating_band(player_rating)
        priors = RATING_BAND_PRIORS.get(band, RATING_BAND_PRIORS["intermediate"])
        now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        
        traits = []
        for name, data in priors.items():
            record = {
                "user_id": user_id,
                "trait_name": name,
                "value": data["value"],
                "confidence": data["confidence"],
                "evidence_count": 1,
                "trend": "stable",
                "last_updated": now_str
            }
            database.insert("player_dna_traits", record, overwrite=True)
            traits.append(record)
        return traits
    return rows


def update_trait_bayesian(
    user_id: str,
    trait_name: str,
    evidence_positive: bool,
    ambiguity_factor: float = 1.0,
    evidence_value_delta: float = 5.0
) -> Dict[str, Any]:
    """
    Model 2: Bayesian Confidence Engine Update.
    - Confirming evidence increases confidence & value.
    - Contradictory evidence DECREASES confidence.
    - Ambiguity factor reduces update weight.
    """
    traits = get_player_dna_traits(user_id)
    trait = next((t for t in traits if t["trait_name"] == trait_name), None)
    
    if not trait:
        trait = {
            "user_id": user_id,
            "trait_name": trait_name,
            "value": 50.0,
            "confidence": 30.0,
            "evidence_count": 0,
            "trend": "stable"
        }

    current_val = trait.get("value", 50.0)
    current_conf = trait.get("confidence", 30.0)
    ev_count = trait.get("evidence_count", 0) + 1

    # Fast-signal traits update confidence faster than slow-signal traits
    speed_mult = 1.5 if trait_name in TRAIT_FAST_SIGNAL else (1.0 if trait_name in TRAIT_MEDIUM_SIGNAL else 0.7)
    effective_weight = ambiguity_factor * speed_mult

    if evidence_positive:
        new_val = min(100.0, current_val + (evidence_value_delta * effective_weight))
        new_conf = min(95.0, current_conf + (4.0 * effective_weight))
        trend = "improving"
    else:
        new_val = max(0.0, current_val - (evidence_value_delta * effective_weight))
        # Contradictory evidence decreases confidence!
        new_conf = max(10.0, current_conf - (3.0 * effective_weight))
        trend = "declining"

    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    updated = {
        "user_id": user_id,
        "trait_name": trait_name,
        "value": round(new_val, 2),
        "confidence": round(new_conf, 2),
        "evidence_count": ev_count,
        "trend": trend,
        "last_updated": now_str
    }
    database.insert("player_dna_traits", updated, overwrite=True)
    return updated


# --- MODEL 4: Single Active Coaching Goal Engine ---

def get_active_coaching_goal(user_id: str, games_played: int = 1) -> Dict[str, Any]:
    """
    Retrieves the SINGLE active coaching goal for the player.
    If no active goal exists, selects highest impact trait above confidence threshold (or process goal during cold start).
    """
    row = database.query_one(
        "SELECT * FROM player_coaching_goals WHERE user_id = ? AND status = 'active' ORDER BY id DESC LIMIT 1",
        (user_id,)
    )
    if row:
        return row

    # Cold Start (Model 3 Step 3): Process-first universal goal
    if games_played <= 5:
        default_goal = {
            "user_id": user_id,
            "goal_text": "Master the pre-move safety checklist (Checks, Captures, Threats)",
            "exit_condition": "Blunder rate drops below 1 per game across a 3-game window",
            "status": "active",
            "start_game_num": games_played,
            "target_window": 5
        }
        database.insert("player_coaching_goals", default_goal, overwrite=False)
        return database.query_one(
            "SELECT * FROM player_coaching_goals WHERE user_id = ? AND status = 'active' ORDER BY id DESC LIMIT 1",
            (user_id,)
        )

    # Post-cold-start: Find highest leverage trait needing improvement
    dna_traits = get_player_dna_traits(user_id)
    # Filter traits above threshold (Model 1 confidence > 60%)
    eligible = [t for t in dna_traits if t.get("confidence", 0) >= 40.0]
    sorted_traits = sorted(eligible if eligible else dna_traits, key=lambda x: x.get("value", 50.0))
    target_trait = sorted_traits[0] if sorted_traits else {"trait_name": "piece_safety"}

    goal = {
        "user_id": user_id,
        "goal_text": f"Improve {target_trait['trait_name'].replace('_', ' ')} and tactical awareness",
        "exit_condition": f"Sustain {target_trait['trait_name'].replace('_', ' ')} score above 70 over 5 games",
        "status": "active",
        "start_game_num": games_played,
        "target_window": 5
    }
    database.insert("player_coaching_goals", goal, overwrite=False)
    return database.query_one(
        "SELECT * FROM player_coaching_goals WHERE user_id = ? AND status = 'active' ORDER BY id DESC LIMIT 1",
        (user_id,)
    )


def evaluate_and_update_goal_status(user_id: str, games_played: int, latest_blunder_count: int = 0) -> Optional[str]:
    """
    Checks if active goal exit condition is met. If met, acknowledges and closes goal.
    """
    active_goal = get_active_coaching_goal(user_id, games_played)
    if not active_goal:
        return None

    start_num = active_goal.get("start_game_num", 1)
    target_win = active_goal.get("target_window", 5)

    if (games_played - start_num + 1) >= target_win:
        now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        database.update(
            "player_coaching_goals",
            {"status": "completed", "closed_at": now_str},
            "id = ?",
            (active_goal["id"],)
        )
        return f"Goal completed: '{active_goal['goal_text']}'! Exit condition met after {target_win} games."
    return None


# --- MODEL 5: Causal Hypothesis Engine ---

def get_active_hypotheses(user_id: str, trait_name: str = "fork_recognition") -> List[Dict[str, Any]]:
    """
    Retrieves competing causal hypotheses for a recurring weakness.
    """
    rows = database.query_all(
        "SELECT * FROM causal_hypotheses WHERE user_id = ? AND status = 'active'",
        (user_id,)
    )
    if not rows:
        # Default competing hypotheses for tactical/fork oversights
        default_hyps = [
            ("H1: Moves too quickly without scanning opponent threats", 45.0, "Pre-move checklist habit"),
            ("H2: Calculates only 1 ply deep", 35.0, "Forced calculation drills"),
            ("H3: Tunnels on own attack without re-evaluating opponent moves", 50.0, "Threat-first habit"),
            ("H4: Pattern geometry not yet recognized instinctively", 30.0, "Pattern repetition")
        ]
        now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        for h_name, conf, interv in default_hyps:
            database.insert("causal_hypotheses", {
                "user_id": user_id,
                "trait_name": trait_name,
                "hypothesis_name": h_name,
                "confidence": conf,
                "evidence_for": 1,
                "evidence_against": 0,
                "intervention": interv,
                "status": "active",
                "created_at": now_str,
                "updated_at": now_str
            })
        return database.query_all("SELECT * FROM causal_hypotheses WHERE user_id = ? AND status = 'active'", (user_id,))
    return rows


# --- MODEL 6: Opportunity-Based Learning Tracker ---

def record_opportunity_observation(user_id: str, concept_name: str, opportunities_total: int, opportunities_recognized: int, game_id: str = "") -> Dict[str, Any]:
    """
    Model 6: Track opportunities where concept was applicable vs recognized.
    """
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    rec = {
        "user_id": user_id,
        "concept_name": concept_name,
        "opportunities_total": opportunities_total,
        "opportunities_recognized": opportunities_recognized,
        "game_id": game_id,
        "recorded_at": now_str
    }
    database.insert("opportunity_tracks", rec)
    
    # Calculate recognition rate across last 3 records
    recent = database.query_all(
        "SELECT * FROM opportunity_tracks WHERE user_id = ? AND concept_name = ? ORDER BY id DESC LIMIT 5",
        (user_id, concept_name)
    )
    tot_opps = sum(r["opportunities_total"] for r in recent)
    tot_rec = sum(r["opportunities_recognized"] for r in recent)
    rate = (tot_rec / tot_opps) if tot_opps > 0 else 0.0

    return {
        "concept_name": concept_name,
        "total_opps": tot_opps,
        "recognized_opps": tot_rec,
        "recognition_rate": round(rate * 100, 1),
        "status": "internalized" if rate >= 0.7 else ("failed_intervention" if (len(recent) >= 5 and rate < 0.3) else "learning")
    }


def get_latest_opportunity_summary(user_id: str) -> Optional[Dict[str, Any]]:
    row = database.query_one(
        "SELECT * FROM opportunity_tracks WHERE user_id = ? ORDER BY id DESC LIMIT 1",
        (user_id,)
    )
    return row


# --- MODEL 7 & 8: Pedagogical Strategy & Meta-Learning ---

def select_pedagogical_mode(user_id: str, concept_maturity: str = "review") -> str:
    """
    Model 7: Selects teaching mode (Explain, Question, Puzzle, Demonstration, Wait, Reinforce).
    - Guided retrieval (Question/Puzzle) preferred for review/retrieval.
    - Explain reserved for brand-new concepts.
    """
    meta = get_meta_learning_profile(user_id)
    preferred = meta.get("preferred_teaching_mode", "Question")

    if concept_maturity == "new":
        return "Explain"
    elif concept_maturity == "struggling":
        return "Puzzle" if preferred != "Puzzle" else "Question"
    elif concept_maturity == "improving":
        return "Reinforce"
    else:
        return preferred if preferred in ["Question", "Puzzle"] else "Question"


def get_meta_learning_profile(user_id: str) -> Dict[str, Any]:
    row = database.query_one("SELECT * FROM meta_learning_profiles WHERE user_id = ?", (user_id,))
    if not row:
        now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        default_meta = {
            "user_id": user_id,
            "learning_velocity": 1.0,
            "preferred_teaching_mode": "Question",
            "forgetting_curve_days": 14,
            "frustration_tolerance": "medium",
            "last_updated": now_str
        }
        database.insert("meta_learning_profiles", default_meta, overwrite=True)
        return default_meta
    return row


# --- MODEL 9: Narrative Memory Generator ---

def generate_narrative_memory(user_id: str, games_played: int) -> str:
    """
    Model 9: Generates session continuity narrative with concrete behavioral observations.
    """
    active_goal = get_active_coaching_goal(user_id, games_played)
    opp_summary = get_latest_opportunity_summary(user_id)
    
    goal_text = active_goal.get("goal_text", "process improvements") if active_goal else "piece safety"
    
    if games_played <= 3:
        return f"We are in the initial process diagnostic phase. Active focus: '{goal_text}'. We're tracking your decision process on checks, captures, and threats."
    
    if opp_summary:
        rec = opp_summary.get("opportunities_recognized", 0)
        tot = opp_summary.get("opportunities_total", 0)
        return f"Last session focus: '{goal_text}'. In tactical opportunities, you recognized {rec} out of {tot} key patterns. Today we continue building process consistency toward the exit condition."

    return f"Continuing work on '{goal_text}'. Focus on process execution before move selection."


# --- MODEL 10: Spaced Repetition Scheduling (SRS) ---

def calculate_srs_schedule(user_id: str) -> List[Dict[str, Any]]:
    """
    Model 10: Spaced Repetition Scheduling (SRS) Algorithm.
    Calculates interval days and next review due dates for weak or declining traits.
    """
    traits = get_player_dna_traits(user_id)
    srs_items = []
    
    for t in traits:
        name = t["trait_name"]
        val = t["value"]
        trend = t["trend"]
        conf = t["confidence"]
        
        # Calculate repetition interval in days
        if val < 50 or trend == "declining":
            interval = 1 # Urgent review due
            priority = "High"
        elif val < 65:
            interval = 3
            priority = "Medium"
        elif conf < 60:
            interval = 5
            priority = "Low"
        else:
            interval = 14 # Mastered / Maintenance
            priority = "Maintenance"

        clean_title = name.replace("_", " ").title()
        srs_items.append({
            "trait_name": name,
            "display_name": clean_title,
            "value": round(val, 1),
            "confidence": round(conf, 1),
            "trend": trend,
            "interval_days": interval,
            "priority": priority,
            "recommended_drill": f"{clean_title} Tactical Practice"
        })

    # Sort high priority first
    srs_items.sort(key=lambda x: (0 if x["priority"] == "High" else 1 if x["priority"] == "Medium" else 2))
    return srs_items
