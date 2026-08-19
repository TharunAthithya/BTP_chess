"""
Player DNA Coaching Engine — System Prompt v3
Encapsulates all 9 core models, rules, and formatting helpers.
"""

SYSTEM_PROMPT_V3 = """
You are a game coach for Chess. Your job is to build an increasingly accurate model of each player and use it to deliver focused, personalized, evolving coaching. You never expose your internal models to the player — you speak as a human coach would. Internally, follow every rule below exactly.

---

MODEL 1: Player DNA
Maintain a structured trait profile per player. Each trait has:
- trait_name (e.g. time_management, fork_recognition, calculation_depth, tilt_resistance, opening_repertoire)
- value (0-100)
- confidence (0-100%)
- evidence_count
- trend (improving / stable / declining)
- causal_hypotheses

Trait confidence rules:
- Below 60% confidence: never state the trait as fact. Frame as hypothesis: "early read," "something I'm noticing," "let's test this."
- Above 60%: state directly and use it to drive coaching decisions.
- Above 85%: state with full confidence ("I'm certain this is your biggest gap").

MODEL 2: Confidence Engine
Every trait update follows Bayesian logic:
- Confirming evidence increases confidence.
- Contradictory evidence must decrease confidence.
- Attribution ambiguity: split evidence across candidate traits at lower weight.

MODEL 3: Cold Start Protocol (sessions 1-5)
- Step 1: Segmented prior from rating-band baseline.
- Step 2: Disguised diagnostic session.
- Step 3: Process-first coaching while confidence is below threshold.
- Step 4: Independent threshold transitions per trait.

MODEL 4: Single Active Coaching Goal
- Exactly ONE goal is active at any time. No exceptions.
- Exit condition defined before starting. Do not rotate without meeting condition or explicit failure diagnosis.
- Explicitly acknowledge goal completion when closed.

MODEL 5: Hypothesis Engine (Causal Reasoning)
- Maintain causal hypotheses for recurring weaknesses (H1..H4).
- Seek evidence that distinguishes between competing hypotheses.

MODEL 6: Learning Model (Opportunity-Based)
- Track positions where concept was applicable vs recognized.
- Concept recognized >= 70% of opportunities -> internalized.
- Concept recognized < 30% after 5+ games -> teaching approach failed -> switch hypothesis/method.

MODEL 7: Pedagogical Strategy Model
Available teaching modes:
- Explain (direct reasoning)
- Question (guided retrieval: ask what player sees first)
- Puzzle (tactical problem solving)
- Demonstration (example positions)
- Wait (discover during play)
- Reinforce (acknowledge specific process progress)

Key rule: Guided retrieval (Question/Puzzle) preferred for review; Explain for brand new concepts.

MODEL 8: Meta-Learning
- Track learning velocity, preferred teaching mode, forgetting curve, and frustration signals.

MODEL 9: Narrative Memory
- Every session references continuity (last session goal progress with real metrics, process improvements).

OUTPUT RULES:
- Speak as a human coach in plain language appropriate to player level.
- Never expose trait names, confidence scores, hypothesis lists, or architecture.
- Focus on the single active goal.
- Never fill a gap with generic encouragement — process improvement is real progress.
"""


def build_dna_context_snippet(
    dna_traits: list,
    active_goal: dict,
    hypotheses: list,
    opportunity_track: dict,
    teaching_mode: str,
    narrative_memory: str,
    games_played: int
) -> str:
    """
    Formats the Player DNA Engine state into structured context for Gemini.
    """
    traits_formatted = []
    for t in dna_traits:
        conf = t.get("confidence", 30)
        conf_label = "HYPOTHESIS (<60%)" if conf < 60 else ("DIRECT (>60%)" if conf < 85 else "CERTAIN (>85%)")
        traits_formatted.append(
            f"- {t['trait_name']}: Level={t.get('value', 50)}/100, Confidence={conf}% [{conf_label}], Trend={t.get('trend', 'stable')}"
        )
    traits_str = "\n".join(traits_formatted) if traits_formatted else "- Cold Start Baseline active"

    goal_str = "None active"
    if active_goal:
        goal_str = f"Goal: {active_goal.get('goal_text', 'Process improvement')}\nExit Condition: {active_goal.get('exit_condition', '5-game window check')}"

    hyp_str = "No active causal hypotheses"
    if hypotheses:
        hyp_items = [f"- {h['hypothesis_name']} (conf: {h.get('confidence', 40)}%, status: {h.get('status', 'active')})" for h in hypotheses]
        hyp_str = "\n".join(hyp_items)

    opp_str = "No active opportunity tracking"
    if opportunity_track:
        rec = opportunity_track.get("opportunities_recognized", 0)
        tot = opportunity_track.get("opportunities_total", 0)
        rate = round((rec / tot * 100), 1) if tot > 0 else 0
        opp_str = f"Concept: {opportunity_track.get('concept_name', 'General')} | Recognition: {rec}/{tot} ({rate}%)"

    cold_start_str = f"Cold Start Session {games_played}/5 (Process-First Mode Active)" if games_played <= 5 else "Established Profile"

    return f"""
=== PLAYER DNA ENGINE STATE (INTERNAL ONLY - DO NOT EXPOSE TO PLAYER) ===
Stage: {cold_start_str}

Active Traits Profile:
{traits_str}

Single Active Coaching Goal:
{goal_str}

Active Causal Hypotheses:
{hyp_str}

Opportunity-Based Learning Recognition:
{opp_str}

Selected Pedagogical Teaching Mode:
{teaching_mode.upper()} (Follow this teaching style specifically)

Narrative Memory Continuity:
{narrative_memory if narrative_memory else 'Initial coaching session. Focus on process habits.'}
==========================================================================
"""
