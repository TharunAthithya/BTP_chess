"""Short, everyday wording for everything Aura tells a player."""
import re

MATE_ZONE = 2000  # ordinary scores are clamped to this; anything beyond is a forced mate

PLAIN_STYLE = """WRITING STYLE (applies to every text field, at every level):
- At most two sentences per field, about 12 words each. One idea per sentence.
- Use everyday words. Talk to the player as "you".
- Never write: centipawn, cp, CPL, evaluation, principal variation, PV, engine line, continuation, tactical motif.
- Say what happens on the board: "This loses your knight", not "this concedes material".
- If you are unsure why a move is weaker, say only that the other move was stronger."""

# A full stop after a move number ("3. Nf3", "3... Nf6") does not end a sentence.
_SENTENCE_END = re.compile(r'(?<=[.!?])(?<!^\d\.)(?<!^\d\d\.)(?<![\s(]\d\.)(?<![\s(]\d\d\.)(?<!\.\.\.)\s+')


def shorten(text, sentences=2):
    """Keep only the first few sentences, for language models that ignore the length limit."""
    if not isinstance(text, str):
        return text
    return ' '.join(_SENTENCE_END.split(text.strip())[:sentences])


def shorten_fields(data, sentences=2):
    return {key: shorten(value, sentences) if isinstance(value, str) else value for key, value in data.items()}


def move_cost(analysis):
    """What a move cost the side that played it, in one plain sentence."""
    move = analysis.get('player_move', 'This move')
    loss = analysis.get('centipawn_loss', 0)
    before = analysis.get('evaluation_before_cp') or 0
    after = analysis.get('evaluation_after_cp') or 0
    if loss < 30:
        return f'{move} was a good move.'
    if before < -MATE_ZONE:
        return f'{move} could not stop checkmate.'
    if after < -MATE_ZONE:
        return f'{move} allowed a forced checkmate.'
    if before > MATE_ZONE:
        return f'{move} missed a forced checkmate.' if after <= MATE_ZONE else f'{move} still wins, but more slowly.'
    return f'{move} cost about {loss / 100:.1f} pawns.'


def better_move(analysis):
    best = analysis.get('best_move', '')
    if not best or best == analysis.get('player_move'):
        return ''
    following = [move for move in (analysis.get('best_line') or [])[1:3] if move]
    return f'{best} was stronger.' + (f' Play could go on {", ".join(following)}.' if following else '')


def habit_for(analysis):
    if (analysis.get('evaluation_after_cp') or 0) < -MATE_ZONE:
        return 'Before you move, look for every check your opponent has.'
    if (analysis.get('evaluation_before_cp') or 0) > MATE_ZONE:
        return 'When you are winning, look at every check first.'
    return 'Before you move, check what your opponent can take.'
