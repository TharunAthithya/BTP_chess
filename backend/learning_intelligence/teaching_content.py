"""
Teaching Content — unified rich teaching content for all skills.

Consolidates and enriches the teaching material previously split between
``improve_service.CONCEPT_GUIDES`` and ``learn_lessons.py``.  Both Learn and
Improve import from here so every skill family has a single, deep source of
pedagogical content.

The content is authored in code (not AI-generated) so it is deterministic and
always available without network calls.  Each skill entry provides content for
every learning stage: introduction, demonstration narration, guided practice
hints, mistake-type explanations, and assessment criteria.

Usage:
    from learning_intelligence.teaching_content import get_skill_content
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class StageHint:
    """One level of progressive assistance."""
    level: int            # 1 = lightest, 6 = solution reveal
    text: str
    reveals_piece: bool = False
    reveals_square: bool = False
    reveals_move: bool = False


@dataclass(frozen=True)
class MistakeTemplate:
    """Explanation template for a classified mistake type."""
    mistake_type: str     # 'wrong_piece', 'unsafe_square', 'missed_target', 'off_skill', 'calculation_error'
    explanation: str
    follow_up: str        # What the learner should try next


@dataclass(frozen=True)
class SkillContent:
    """Complete teaching content for one skill family."""

    skill_key: str
    name: str
    category: str
    tagline: str

    # ── Stage 1: LEARN ─────────────────────────────────────────
    meaning: str                           # What is this concept?
    impact: str                            # Why does it matter?
    prerequisites_intro: str               # What the learner should already know
    introduction_steps: tuple[str, ...]    # Teaching beat texts for "Meet the idea"
    demonstration_narration: tuple[str, ...] # Thinking-process voices for "Watch what changes"
    why_it_works: str                      # For "Understand why"
    common_mistakes: tuple[str, ...]       # Beginner misconceptions
    comprehension_question: str            # "Put it into words" prompt
    comprehension_choices: tuple[tuple[str, str], ...]  # (id, text) pairs
    comprehension_correct: str             # correct choice id

    # ── Stage 2: GUIDED PRACTICE ──────────────────────────────
    practice_steps: tuple[str, ...]        # 3 progressive concept steps (legacy CONCEPT_GUIDES.steps)
    habit: str                             # One-sentence board habit
    progressive_hints: tuple[StageHint, ...] # 6-level hint ladder
    mistake_templates: tuple[MistakeTemplate, ...]  # Contextual mistake explanations

    # ── Stage 3: APPLICATION ──────────────────────────────────
    calculation_prompts: tuple[str, ...]   # Scaffolding for Calculate stage
    application_focus: str                 # What to demonstrate in realistic positions
    game_transfer_advice: str              # Advice for the Prove stage


# ---------------------------------------------------------------------------
# Content definitions
# ---------------------------------------------------------------------------

_CONTENT: Dict[str, SkillContent] = {}


def _register(content: SkillContent) -> None:
    _CONTENT[content.skill_key] = content


# ── Knight Forks ──────────────────────────────────────────────────────────

_register(SkillContent(
    skill_key='fork',
    name='Knight forks',
    category='Tactics',
    tagline='One knight. Two targets.',

    meaning='A knight fork attacks two valuable pieces at the same time. The weakness is not '
            'the fork itself; it is missing the landing square or failing to check whether the '
            'knight can safely use it.',
    impact='You miss chances to win material even when the position already contains the tactical '
           'opportunity.',
    prerequisites_intro='Before studying forks, make sure you understand how the knight moves '
                        '(L-shape, jumping over pieces) and the relative values of pieces '
                        '(queen ≈ 9, rook ≈ 5, knight/bishop ≈ 3).',

    introduction_steps=(
        'A knight fork is one knight attacking two valuable pieces at the same time. '
        'First, find the knight and the opposing king and rook or queen.',
        'The knight moves in an L-shape: two squares in one direction and one sideways. '
        'Unlike other pieces, it can jump over anything in between.',
        'For a fork to win material, two conditions must hold: the knight must be safe on '
        'its landing square, and both targets must be valuable enough that the opponent '
        'cannot ignore either one.',
    ),
    demonstration_narration=(
        'Step 1: Look at the knight\'s current position. Where can it jump?',
        'Step 2: Which of those squares attack two valuable targets at once?',
        'Step 3: Is the landing square safe? Can the opponent capture the knight there?',
        'Step 4: If one target is the king, the opponent MUST answer the check first — '
        'then you can capture the other target.',
    ),
    why_it_works='The opponent must deal with both threats. If one target is the king, check '
                 'must be answered first. Then look for a safe capture of the other target.',
    common_mistakes=(
        'Seeing the two targets but not checking whether the fork square is safe for the knight.',
        'Missing that the opponent can move one target to defend the other before the fork lands.',
        'Forgetting to verify that the fork actually wins material after the forced sequence.',
    ),
    comprehension_question='What makes this a knight fork?',
    comprehension_choices=(('double', 'The knight attacks two valuable pieces.'),
                           ('jump', 'The knight moved over another piece.'),
                           ('capture', 'The knight already captured both pieces.')),
    comprehension_correct='double',

    practice_steps=(
        'Scan every legal knight jump before choosing a move.',
        'Look for two valuable targets: king, queen, rook, or an undefended piece.',
        'Check that the landing square is safe or that the fork wins more than the knight costs.',
    ),
    habit='Before moving, ask: "Does either knight have a safe double attack?"',
    progressive_hints=(
        StageHint(1, 'What is the mission? Find a single knight move that attacks two valuable enemy pieces.'),
        StageHint(2, 'Start with your knight. Click it to see its legal landing squares.', reveals_piece=True),
        StageHint(3, 'Compare the highlighted landing squares. Which one reaches two valuable targets?', reveals_square=True),
        StageHint(4, 'Look at the marked enemy targets. Compare which landing square reaches them.'),
        StageHint(5, 'Consider this specific move. From this square, the knight attacks both targets.', reveals_move=True),
        StageHint(6, 'Watch the full solution. The knight lands here, creating a double attack.', reveals_move=True),
    ),
    mistake_templates=(
        MistakeTemplate('wrong_piece', 'That is not a knight move. A fork requires a knight to attack two targets at once.', 'Find the knight and check its landing squares.'),
        MistakeTemplate('unsafe_square', 'Good eye for the double attack, but the knight would be captured on that square. Look for a safer landing.', 'Check whether the opponent defends that square.'),
        MistakeTemplate('missed_target', 'That knight move reaches one target but not two. Trace the L-shape to every legal square.', 'Compare which squares attack both the king/queen and the rook.'),
        MistakeTemplate('off_skill', 'That move may be playable, but it does not create a fork. Remember: one knight, two valuable targets.', 'Refocus: scan every knight landing square for a double attack.'),
        MistakeTemplate('calculation_error', 'The fork idea is correct, but the opponent can escape with a counter-threat. Calculate their reply.', 'After the fork, what is the opponent\'s strongest response?'),
    ),

    calculation_prompts=(
        'What are the candidate knight moves?',
        'Which squares attack two valuable pieces?',
        'After the fork, what does the opponent reply?',
        'After the opponent escapes the check, can you capture the remaining target?',
    ),
    application_focus='Find fork opportunities in realistic positions where the pattern is not obvious.',
    game_transfer_advice='In a real game, scan for fork chances after every opponent move. '
                         'Double-check your knight\'s landing squares before committing.',
))


# ── Absolute Pins ─────────────────────────────────────────────────────────

_register(SkillContent(
    skill_key='pin',
    name='Absolute pins',
    category='Tactics',
    tagline='See the piece that cannot move.',

    meaning='A pinned piece cannot move freely because something more valuable behind it would be '
            'exposed. This weakness means the restriction is not being recognized or increased.',
    impact='You overlook pieces that are effectively immobile and miss chances to add pressure or '
           'win material.',
    prerequisites_intro='You should know how rooks, bishops, and queens move along lines (files, '
                        'ranks, diagonals) and understand what "check" means.',

    introduction_steps=(
        'An absolute pin ties a piece to its king. A rook, bishop, or queen attacks along '
        'a line, with another piece blocking the way to the king.',
        'The pinned piece is stuck: if it moves off the line, the king would be in check, '
        'which is illegal.',
        'Once you spot a pin, you can add more pressure to the pinned piece, or use the '
        'restriction to win material.',
    ),
    demonstration_narration=(
        'Step 1: Trace the file, rank, or diagonal from your sliding piece toward the enemy king.',
        'Step 2: Is there exactly one enemy piece standing in between?',
        'Step 3: That piece is pinned — it cannot legally leave the line.',
        'Step 4: Can you add a second attacker to the pinned piece to win it?',
    ),
    why_it_works='The pinned piece cannot leave the line because doing so would expose its king '
                 'to check. This makes it a frozen target that you can pile attack onto.',
    common_mistakes=(
        'Confusing absolute pins (to the king) with relative pins (to another valuable piece).',
        'Assuming a pinned piece is immediately lost — it may capture along the pin line.',
        'Not adding more pressure to exploit the pin.',
    ),
    comprehension_question='Why can this pinned piece not leave the line?',
    comprehension_choices=(('king', 'It would expose its own king to check.'),
                           ('weak', 'Pinned pieces lose all their powers.'),
                           ('turn', 'Only kings may move during a pin.')),
    comprehension_correct='king',

    practice_steps=(
        'Trace rook, bishop, and queen lines toward the king or a valuable piece.',
        'Identify the piece standing in the line.',
        'Add pressure only after checking captures, defenders, and tactical counterplay.',
    ),
    habit='Scan every open file, rank, and diagonal for a valuable piece hidden behind another piece.',
    progressive_hints=(
        StageHint(1, 'Look for a line (file, rank, or diagonal) connecting one of your sliding pieces to the enemy king.'),
        StageHint(2, 'Start with the highlighted piece. It can create a pin.', reveals_piece=True),
        StageHint(3, 'Compare the highlighted destinations. Which one pins an enemy piece to its king?', reveals_square=True),
        StageHint(4, 'Trace the line: your piece → pinned piece → enemy king. The pinned piece cannot escape.'),
        StageHint(5, 'Consider this specific move. It pins the enemy piece to the king.', reveals_move=True),
        StageHint(6, 'Watch the full solution. The pin freezes the opponent\'s piece.', reveals_move=True),
    ),
    mistake_templates=(
        MistakeTemplate('wrong_piece', 'Only rooks, bishops, and queens can create pins along lines. Choose a sliding piece.', 'Find a sliding piece that has a line to the enemy king.'),
        MistakeTemplate('unsafe_square', 'That move creates a pin but puts your piece in danger. Find a safer pinning square.', 'Check whether the opponent can capture your piece.'),
        MistakeTemplate('missed_target', 'The piece you moved does not pin anything — there is no valuable piece behind the target.', 'Trace the line all the way to the king. Is a piece standing in between?'),
        MistakeTemplate('off_skill', 'That move does not exploit a pin. Look for an open line connecting your piece to their king.', 'Focus: rook/bishop/queen lines through an enemy piece to their king.'),
        MistakeTemplate('calculation_error', 'The pin is real, but the opponent can break it or generate counterplay. Review their response.', 'After pinning, what forcing moves does the opponent have?'),
    ),

    calculation_prompts=(
        'Which of your sliding pieces can see the enemy king along a line?',
        'Is any enemy piece standing in that line?',
        'After pinning, can the opponent break the pin by moving their king?',
        'Can you add a second attacker to the pinned piece?',
    ),
    application_focus='Spot pins in complex positions and learn to exploit them with added pressure.',
    game_transfer_advice='After every move, trace your sliding pieces\' lines toward the enemy king. '
                         'A pin opportunity often appears one move before a tactical combination.',
))


# ── Mating Patterns ──────────────────────────────────────────────────────

_register(SkillContent(
    skill_key='mate',
    name='Mating patterns',
    category='Tactics',
    tagline='Count the escapes. Find the finish.',

    meaning='Back-rank and king-safety patterns appear when the king has too few escape squares '
            'and forcing checks become decisive.',
    impact='A winning or equal position can end immediately when the king\'s escape squares '
           'and defensive resources are not counted.',
    prerequisites_intro='You need to understand check and checkmate: the king is attacked, and '
                        'there is no legal way to escape. Also review how rooks and queens '
                        'control ranks and files.',

    introduction_steps=(
        'Checkmate means the king is attacked and there is no legal way to escape: no safe '
        'squares, no blocking, no capturing the attacker.',
        'Common patterns: back-rank mate (rook/queen on the last rank, pawns blocking), '
        'supported queen mate, and two-rook mating nets.',
        'To find a checkmate, count the king\'s escape squares first, then look for a '
        'forcing check that covers them all.',
    ),
    demonstration_narration=(
        'Step 1: Find the enemy king. How many escape squares does it have?',
        'Step 2: Which of those squares are already blocked by its own pieces or controlled by yours?',
        'Step 3: Can you deliver a check that covers the remaining escape squares?',
        'Step 4: Verify: the king cannot move, the check cannot be blocked, the attacker cannot be captured.',
    ),
    why_it_works='This is checkmate: the king cannot move to safety, the checking piece cannot '
                 'be captured, and the attack cannot be blocked. All three escape methods fail.',
    common_mistakes=(
        'Seeing a check without confirming it is actually mate.',
        'Counting only the checking piece without verifying all escape squares are covered.',
        'Overlooking that a defender can block or capture the checking piece.',
    ),
    comprehension_question='What makes this checkmate rather than just check?',
    comprehension_choices=(('escape', 'There is no legal way to escape the check.'),
                           ('edge', 'The king is near the edge.'),
                           ('queen', 'The attacker must be a queen.')),
    comprehension_correct='escape',

    practice_steps=(
        'Count the king\'s legal escape squares.',
        'List forcing checks before quieter moves.',
        'Check whether a defender can capture, block, or create an escape square.',
    ),
    habit='Before every move, check both kings for forcing checks and escape squares.',
    progressive_hints=(
        StageHint(1, 'How many squares can the king escape to? Count them now.'),
        StageHint(2, 'Look at the highlighted piece. It can deliver a check.', reveals_piece=True),
        StageHint(3, 'Compare the highlighted check squares. Which one leaves the king no escape?', reveals_square=True),
        StageHint(4, 'Verify: after this check, can the king move? Can it be blocked or captured?'),
        StageHint(5, 'Consider this specific check. It covers all escape squares.', reveals_move=True),
        StageHint(6, 'Watch the full solution. This is checkmate.', reveals_move=True),
    ),
    mistake_templates=(
        MistakeTemplate('wrong_piece', 'That piece cannot deliver check on this move. Find a piece that attacks the king.', 'Which of your pieces can give check right now?'),
        MistakeTemplate('unsafe_square', 'That check can be blocked or captured. Look for a check that leaves no escape.', 'After this check, can any piece block or capture your checker?'),
        MistakeTemplate('missed_target', 'That is a check, but the king has an escape square. Count the exits again.', 'Trace every square adjacent to the king. Which are controlled by your pieces?'),
        MistakeTemplate('off_skill', 'That move does not deliver check. The goal is checkmate: attack the king with no escape.', 'Focus: find a forcing check, not a quiet move.'),
        MistakeTemplate('calculation_error', 'The mating idea is close, but the opponent has a defence. Verify all three escape methods.', 'Can the king move, can the check be blocked, can the attacker be captured?'),
    ),

    calculation_prompts=(
        'How many escape squares does the enemy king have?',
        'Which checks are available? List them.',
        'After the check, can the opponent block or capture?',
        'Do you need a preparatory move before delivering checkmate?',
    ),
    application_focus='Recognise mating nets in the middlegame, not just obvious back-rank positions.',
    game_transfer_advice='After every exchange, reassess king safety for both sides. '
                         'Mating attacks often arise after a key defender is traded.',
))


# ── Piece Safety ──────────────────────────────────────────────────────────

_register(SkillContent(
    skill_key='safety',
    name='Piece safety',
    category='Foundations',
    tagline='Spot the danger before you move.',

    meaning='Piece safety is the habit of noticing attacked, loose, or insufficiently defended '
            'pieces before committing a move.',
    impact='Material is lost in one move because the opponent\'s checks, captures, and threats '
           'were not fully scanned.',
    prerequisites_intro='You should be confident identifying attackers and defenders on any square, '
                        'and you should know the relative value of each piece.',

    introduction_steps=(
        'Before moving, look for your pieces that an opponent could capture. A piece may '
        'need to move, be defended, or have its attacker removed.',
        'A "hanging" piece is one that is undefended or insufficiently defended — it can '
        'be captured for free or for a material advantage.',
        'The final blunder check: after choosing your move, ask "What can my opponent '
        'capture after this?" If the answer is a valuable piece, reconsider.',
    ),
    demonstration_narration=(
        'Step 1: Which of your pieces are currently attacked?',
        'Step 2: For each attacked piece, count the defenders. Are there enough?',
        'Step 3: If you make this move, does your piece land on a safe square?',
        'Step 4: After this move, what can the opponent capture? Check their best reply.',
    ),
    why_it_works='A destination that looks active can still lose a piece. Before committing '
                 'to a move, check what the opponent could capture next.',
    common_mistakes=(
        'Moving to a square attacked by the opponent.',
        'Leaving a piece undefended after moving another piece away.',
        'Focusing only on your plan without checking what the opponent can capture.',
    ),
    comprehension_question='What should you check before committing to a move?',
    comprehension_choices=(('capture', 'What the opponent can capture afterward.'),
                           ('forward', 'Whether the piece moved forward.'),
                           ('speed', 'Whether it was the fastest move to play.')),
    comprehension_correct='capture',

    practice_steps=(
        'Identify every attacked piece on your side.',
        'Compare attackers and defenders on the destination square.',
        'After choosing a move, perform one final checks–captures–threats scan for the opponent.',
    ),
    habit='Use a final blunder check: "What can my opponent capture after this move?"',
    progressive_hints=(
        StageHint(1, 'Which of your pieces is currently under attack? Look for the danger first.'),
        StageHint(2, 'Focus on the highlighted piece — it needs to be moved or defended.', reveals_piece=True),
        StageHint(3, 'Compare the safe destinations for this piece. Which squares are unattacked?', reveals_square=True),
        StageHint(4, 'Check: after moving here, does the opponent have a capture or threat?'),
        StageHint(5, 'Consider this specific move. It resolves the attack safely.', reveals_move=True),
        StageHint(6, 'Watch the solution. The piece is saved and the position is safe.', reveals_move=True),
    ),
    mistake_templates=(
        MistakeTemplate('wrong_piece', 'That piece is not under attack. Find the one that is in danger.', 'Scan for opponent attacks on your pieces first.'),
        MistakeTemplate('unsafe_square', 'You moved to a square that is still attacked. Look for a truly safe destination.', 'Check whether the opponent defends that square.'),
        MistakeTemplate('missed_target', 'Your piece is saved but you left another piece hanging. Scan all your pieces.', 'After this move, check: are any other pieces now undefended?'),
        MistakeTemplate('off_skill', 'That move ignores the immediate threat. Address piece safety before other plans.', 'Which piece is under attack right now? Save it first.'),
        MistakeTemplate('calculation_error', 'The idea is right but the opponent has a stronger reply. Calculate their best capture.', 'After this move, what is the opponent\'s strongest response?'),
    ),

    calculation_prompts=(
        'Which of your pieces is currently attacked?',
        'Can you move it, defend it, or remove the attacker?',
        'After your move, what can the opponent capture?',
        'Is the new square truly safe?',
    ),
    application_focus='Practise the blunder-check habit in positions where the danger is not obvious.',
    game_transfer_advice='Before every move in a real game, do a quick scan: checks, captures, '
                         'threats — for the opponent. One extra second prevents most blunders.',
))


# ── Development ───────────────────────────────────────────────────────────

_register(SkillContent(
    skill_key='development',
    name='Development',
    category='Foundations',
    tagline='Give your pieces a purpose.',

    meaning='Development means bringing minor pieces into useful play while controlling the '
            'centre and preparing king safety.',
    impact='Repeated moves or early attacks can leave pieces inactive and the king exposed '
           'while the opponent completes development.',
    prerequisites_intro='You should know how knights and bishops move, and understand why '
                        'controlling the centre and castling matters.',

    introduction_steps=(
        'Development means bringing knights and bishops from their starting squares into '
        'active positions where they influence the board.',
        'Good development follows three principles: control the centre, prepare castling, '
        'and avoid moving the same piece repeatedly without a concrete reason.',
        'Each developed piece adds to your army\'s coordination. An undeveloped piece is '
        'essentially a bystander in the game.',
    ),
    demonstration_narration=(
        'Step 1: Which minor pieces are still on their starting squares?',
        'Step 2: Where can they go to influence the centre safely?',
        'Step 3: Does this move help prepare castling?',
        'Step 4: After developing, is the piece safe on its new square?',
    ),
    why_it_works='Developing pieces helps control useful squares and prepares king safety. Aim '
                 'to bring several pieces into play instead of moving the same one repeatedly.',
    common_mistakes=(
        'Moving the same piece repeatedly in the opening.',
        'Developing the queen too early, exposing it to attack.',
        'Ignoring castling and leaving the king in the centre.',
    ),
    comprehension_question='What is the purpose of development?',
    comprehension_choices=(('active', 'Bring pieces into useful play.'),
                           ('queen', 'Move the queen as often as possible.'),
                           ('capture', 'Capture something on every move.')),
    comprehension_correct='active',

    practice_steps=(
        'Develop knights and bishops toward active squares.',
        'Avoid moving the same piece repeatedly without a concrete reason.',
        'Connect development to central control and castling.',
    ),
    habit='In the opening, ask which undeveloped piece can improve safely with tempo.',
    progressive_hints=(
        StageHint(1, 'Which of your minor pieces (knight or bishop) is still on its starting square?'),
        StageHint(2, 'Focus on the highlighted piece — it can be developed.', reveals_piece=True),
        StageHint(3, 'Compare the highlighted active squares. Which one controls the centre safely?', reveals_square=True),
        StageHint(4, 'Check: is the development square safe? Will the opponent attack it immediately?'),
        StageHint(5, 'Consider this specific move. It develops the piece to an active square.', reveals_move=True),
        StageHint(6, 'Watch the solution. The piece is now active and the centre is supported.', reveals_move=True),
    ),
    mistake_templates=(
        MistakeTemplate('wrong_piece', 'That piece is already developed. Find one still on the starting rank.', 'Which knight or bishop has not moved yet?'),
        MistakeTemplate('unsafe_square', 'That development square is attacked. Find a safer active square.', 'Check whether the opponent can attack your piece immediately.'),
        MistakeTemplate('missed_target', 'That move develops but away from the centre. Centre influence is key.', 'Can the piece go to a square that controls central squares?'),
        MistakeTemplate('off_skill', 'That move ignores development. Bring an undeveloped piece into play.', 'Focus: develop a new piece rather than moving one that is already active.'),
        MistakeTemplate('calculation_error', 'Development is correct but the opponent has a tactical response. Verify.', 'After developing, does the opponent have a forcing reply?'),
    ),

    calculation_prompts=(
        'Which pieces are still on their starting squares?',
        'Where can this piece go to influence the centre?',
        'Is the destination square safe?',
        'Does this development prepare castling?',
    ),
    application_focus='Practise completing development efficiently in realistic opening positions.',
    game_transfer_advice='In every opening, aim to develop all minor pieces and castle within the '
                         'first 10-12 moves. Avoid premature attacks with unfinished development.',
))


# ── Fork Defense ──────────────────────────────────────────────────────────

_register(SkillContent(
    skill_key='fork_defense',
    name='Fork defense',
    category='Tactics',
    tagline='See the enemy fork before it lands.',

    meaning='An enemy knight can sometimes jump to one square and attack two of your important '
            'pieces. This weakness means the danger is noticed only after the fork lands.',
    impact='One ordinary-looking knight move can force you to lose material because both targets '
           'cannot be saved.',
    prerequisites_intro='You should understand how knight forks work (from the attacking side) '
                        'before learning to prevent them.',

    introduction_steps=(
        'Fork defense means spotting the opponent\'s possible knight forks before they happen.',
        'Map the opponent knight\'s legal landing squares. If two of your valuable pieces '
        'can be forked, you must act now.',
        'Defensive options: move a target, defend the landing square, or remove the knight.',
    ),
    demonstration_narration=(
        'Step 1: Where is the opponent\'s knight? What squares can it jump to?',
        'Step 2: Would any of those squares attack two of your valuable pieces?',
        'Step 3: Can you move a target, block the landing square, or trade the knight?',
        'Step 4: Which defensive option preserves the most material?',
    ),
    why_it_works='By anticipating the fork before it lands, you can reposition a target or '
                 'neutralise the knight, preventing the double attack entirely.',
    common_mistakes=(
        'Not checking the opponent\'s knight destinations after their move.',
        'Reacting to the fork after it has already landed, when it\'s too late.',
    ),
    comprehension_question='How do you prevent a knight fork?',
    comprehension_choices=(('anticipate', 'Spot the threat before it lands and reposition.'),
                           ('ignore', 'Hope the opponent doesn\'t see it.'),
                           ('trade', 'Always trade all knights.')),
    comprehension_correct='anticipate',

    practice_steps=(
        'Map the opponent knight\'s legal landing squares.',
        'Notice when your king and a major piece can be attacked together.',
        'Move a target, defend the landing square, or remove the knight before the fork arrives.',
    ),
    habit='After every opponent move, ask: "What can their knights attack next?"',
    progressive_hints=(
        StageHint(1, 'Where can the opponent\'s knight jump next? Map all possible landing squares.'),
        StageHint(2, 'Focus on the highlighted piece — it is one of the fork targets.', reveals_piece=True),
        StageHint(3, 'Compare defensive options: move a target, defend the square, or remove the knight.', reveals_square=True),
        StageHint(4, 'Which defensive move preserves the most material?'),
        StageHint(5, 'Consider this specific defense. It prevents the fork.', reveals_move=True),
        StageHint(6, 'Watch the solution. The fork is prevented.', reveals_move=True),
    ),
    mistake_templates=(
        MistakeTemplate('wrong_piece', 'That piece is not a fork target. Identify which two pieces are threatened.', 'Which valuable pieces can the enemy knight attack simultaneously?'),
        MistakeTemplate('off_skill', 'That move does not address the fork threat. The knight can still land on the dangerous square.', 'Focus: neutralise the knight or move a target.'),
        MistakeTemplate('calculation_error', 'The defense idea is right but the opponent has a follow-up. Calculate their reply.', 'After your defensive move, can the opponent still create a fork?'),
    ),

    calculation_prompts=(
        'Where can the opponent\'s knight jump?',
        'Which of your pieces would be forked?',
        'What defensive move eliminates the threat?',
    ),
    application_focus='Spot potential forks in middlegame positions before they happen.',
    game_transfer_advice='After every opponent move, check their knights\' landing squares.',
))


# ── Endgame ───────────────────────────────────────────────────────────────

_register(SkillContent(
    skill_key='endgame',
    name='Endgame technique',
    category='Endgame',
    tagline='Activate the king. Calculate the race.',

    meaning='Endgames reward accurate king activity, pawn calculation, and careful exchanges '
            'more than short-term threats.',
    impact='Small inaccuracies become decisive because there are fewer pieces available to '
           'repair the position.',
    prerequisites_intro='You should understand piece values, basic checkmate patterns, and '
                        'pawn movement (including promotion).',

    introduction_steps=(
        'In endgames the king becomes an active piece. Move it toward the centre.',
        'Pawn races must be calculated square by square — one tempo can decide everything.',
        'Before trading into an endgame, compare the resulting king and pawn activity.',
    ),
    demonstration_narration=(
        'Step 1: Where is your king? Can it move toward the centre?',
        'Step 2: Count the squares to promotion for both sides\' passed pawns.',
        'Step 3: If you trade this piece, does the resulting endgame favour you?',
    ),
    why_it_works='With fewer pieces, each move matters more. Active king placement and accurate '
                 'pawn calculation turn small advantages into wins.',
    common_mistakes=(
        'Keeping the king passive on the back rank in the endgame.',
        'Trading into a lost pawn endgame without calculating the race.',
    ),
    comprehension_question='What is the most important principle in basic endgames?',
    comprehension_choices=(('king', 'Activate the king toward the centre.'),
                           ('queen', 'Keep the queen on the board.'),
                           ('wait', 'Wait for the opponent to make a mistake.')),
    comprehension_correct='king',

    practice_steps=(
        'Activate the king when it is safe.',
        'Calculate pawn races square by square.',
        'Before trading, compare the resulting king and pawn activity.',
    ),
    habit='Before an endgame trade, visualise the position after the exchange and compare king activity.',
    progressive_hints=(
        StageHint(1, 'Where should your king go? Think about the centre and pawn support.'),
        StageHint(2, 'Focus on the highlighted piece. It is key to this endgame.', reveals_piece=True),
        StageHint(3, 'Compare active moves. Which one improves your king or pawn structure?', reveals_square=True),
        StageHint(4, 'Calculate: after this move, can the opponent\'s passed pawn promote first?'),
        StageHint(5, 'Consider this specific move. It activates your king or advances your plan.', reveals_move=True),
        StageHint(6, 'Watch the solution.', reveals_move=True),
    ),
    mistake_templates=(
        MistakeTemplate('off_skill', 'That move does not improve king activity or pawn structure. Refocus on endgame principles.', 'Activate the king or advance a passed pawn.'),
        MistakeTemplate('calculation_error', 'The idea is sound but the opponent wins the pawn race. Recount the squares.', 'Count how many moves each passed pawn needs to promote.'),
    ),

    calculation_prompts=(
        'Where should the king go?',
        'How many moves does each passed pawn need to promote?',
        'Does this trade help or hurt?',
    ),
    application_focus='Practise king activation and pawn calculation in realistic endgame positions.',
    game_transfer_advice='When pieces are being exchanged, start thinking about the endgame early.',
))


# ── General Tactics ───────────────────────────────────────────────────────

_register(SkillContent(
    skill_key='tactics',
    name='Tactical oversight',
    category='Tactics',
    tagline='Check first. Then choose.',

    meaning='Tactical oversight means choosing a move before fully checking forcing moves and '
            'the opponent\'s strongest response.',
    impact='Good strategic plans are spoiled by a short sequence of checks, captures, or threats.',
    prerequisites_intro='You should understand checks, captures, and how pieces interact on the board.',

    introduction_steps=(
        'Before choosing any move, scan for forcing moves: checks, captures, and direct threats.',
        'Calculate the opponent\'s strongest reply, not the reply you hope for.',
        'Recheck the final square before committing the move.',
    ),
    demonstration_narration=(
        'Step 1: What checks, captures, and threats are available?',
        'Step 2: For each forcing move, what is the opponent\'s best reply?',
        'Step 3: Which option gives you the best position after the opponent responds?',
    ),
    why_it_works='By checking all forcing moves first, you avoid missing tactical blows '
                 'and ensure your chosen move survives the opponent\'s best counterplay.',
    common_mistakes=(
        'Playing a quiet move when a forcing move wins material.',
        'Calculating the opponent\'s weakest reply instead of their strongest.',
    ),
    comprehension_question='What should you check before choosing a move?',
    comprehension_choices=(('forcing', 'All checks, captures, and threats for both sides.'),
                           ('quiet', 'Only quiet positional moves.'),
                           ('hope', 'What you hope the opponent plays.')),
    comprehension_correct='forcing',

    practice_steps=(
        'List checks, captures, and direct threats for both sides.',
        'Calculate the opponent\'s strongest reply, not the reply you hope for.',
        'Recheck the final square before committing the move.',
    ),
    habit='Use the same order every turn: checks, captures, threats, then quiet moves.',
    progressive_hints=(
        StageHint(1, 'Scan for forcing moves: checks, captures, and threats.'),
        StageHint(2, 'Focus on the highlighted piece. It has a strong forcing move.', reveals_piece=True),
        StageHint(3, 'Compare the forcing options. Which one gives the strongest advantage?', reveals_square=True),
        StageHint(4, 'Calculate: what is the opponent\'s best reply to your strongest move?'),
        StageHint(5, 'Consider this specific move. It is the strongest forcing continuation.', reveals_move=True),
        StageHint(6, 'Watch the full solution.', reveals_move=True),
    ),
    mistake_templates=(
        MistakeTemplate('off_skill', 'That is a quiet move. Check for forcing alternatives first.', 'Are there any checks, captures, or threats available?'),
        MistakeTemplate('calculation_error', 'Good forcing move idea, but the opponent has a stronger defence. Recalculate.', 'What is the opponent\'s very best reply?'),
    ),

    calculation_prompts=(
        'What checks are available?',
        'What captures are available?',
        'What threats can you create?',
        'What is the opponent\'s strongest reply?',
    ),
    application_focus='Practise the checks-captures-threats discipline in complex positions.',
    game_transfer_advice='Every single turn: checks, captures, threats — for both sides. Make it automatic.',
))


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_skill_content(skill_key: str) -> Optional[SkillContent]:
    """Return the teaching content for a skill family, or None if unknown."""
    return _CONTENT.get(skill_key)


def all_skill_content() -> List[SkillContent]:
    """Return all registered skill content entries."""
    return list(_CONTENT.values())


def get_hint(skill_key: str, level: int) -> Optional[StageHint]:
    """Return a specific progressive hint for a skill at the given level (1-6)."""
    content = _CONTENT.get(skill_key)
    if content is None:
        return None
    for hint in content.progressive_hints:
        if hint.level == level:
            return hint
    return None


def get_mistake_template(skill_key: str, mistake_type: str) -> Optional[MistakeTemplate]:
    """Return the mistake explanation template for a given type."""
    content = _CONTENT.get(skill_key)
    if content is None:
        return None
    for mt in content.mistake_templates:
        if mt.mistake_type == mistake_type:
            return mt
    return None
