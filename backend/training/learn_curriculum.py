"""Explicit Learn stage completion, separate from statistical mastery evidence."""
from collections import Counter
import random
import chess

MATE_PATTERNS = {
    'back_rank': 'Back-rank mate',
    'supported_queen': 'Supported queen mate',
    'two_rooks': 'Two-rook mating net',
}


def mate_key(ex):
    if ex.get('curriculum_key') in MATE_PATTERNS:
        return ex['curriculum_key']
    board = chess.Board(ex['initial_fen'])
    side = board.turn
    if board.pieces(chess.QUEEN, side): return 'supported_queen'
    if len(board.pieces(chess.ROOK, side)) >= 2: return 'two_rooks'
    return 'back_rank'


def successes(state, include_assisted=False):
    """Keep saved successes; never double count a replay of one initial position."""
    seen = set()
    for i, result in enumerate(state.get('results', [])):
        valid = ('independent', 'assisted') if include_assisted else ('independent',)
        if result['level'] != state['level'] or result['outcome'] not in valid: continue
        key = result.get('position_key') or result.get('exercise_id') or f'legacy-{i}'
        if key in seen: continue
        seen.add(key)
        yield result


def progress(state):
    if state.get('version') == 2 or state.get('source') != 'learn' or state['level'] not in (2, 3): return None
    if state['skill'] == 'mate' and state['level'] == 2:
        results = list(successes(state, include_assisted=True))
        # The old level-two generator only supplied back-rank mates.
        counts = Counter(r.get('curriculum_key', 'back_rank') for r in results)
        items = [{'key': key, 'label': label, 'completed': min(2, counts[key]), 'required': 2}
                 for key, label in MATE_PATTERNS.items()]
        completed = sum(item['completed'] for item in items)
        remaining = ', '.join(f'{item["required"] - item["completed"]} {item["label"].lower()}'
                              for item in items if item['completed'] < item['required'])
        return {'completed': completed, 'required': 6, 'percent': round(100 * completed / 6),
                'ready': completed == 6, 'items': items,
                'summary': f'{completed} of 6 checkmates completed.',
                'detail': ('Stage complete. Continue to Build the plan.' if completed == 6 else
                           f'Remaining: {remaining}. You can ask Aura for help; a completed checkmate still counts. Each position counts once. Previous successes are included.')}
    results = list(successes(state))
    count = len(results)
    families = {r.get('family', 'legacy') for r in results}
    ready = count >= 4 and len(families) >= 3
    noun = 'plans' if state['level'] == 3 else 'examples'
    return {'completed': min(4, count), 'required': 4,
            'percent': round(100 * min(1, count / 4, len(families) / 3)), 'ready': ready,
            'items': [{'key': 'solves', 'label': f'Independent {noun}', 'completed': min(4, count), 'required': 4},
                      {'key': 'variety', 'label': 'Different position structures', 'completed': min(3, len(families)), 'required': 3}],
            'summary': f'{min(4, count)} of 4 independent {noun}; {min(3, len(families))} of 3 position structures.',
            'detail': ('Stage complete. Continue to the next stage.' if ready else
                       'Complete 4 different positions independently, covering at least 3 structures. Hints and retries are supported practice. Completed requirements stay credited.')}


def needs_new_family(state, family):
    """Select missing diversity rather than repeatedly asking for credited shapes."""
    if state.get('source') != 'learn' or state['level'] not in (2, 3): return False
    if state['skill'] == 'mate' and state['level'] == 2: return False
    known = {r.get('family', 'legacy') for r in successes(state)}
    return len(known) < 3 and family in known


def mate_candidates(state):
    """Legal template variations; solutions are still selected/checked by the engine."""
    rng = random.SystemRandom()
    if state['level'] == 3:
        # Planning begins before the mating net is established, not at mate-in-one.
        roots = [('plan', chess.Board(fen)) for fen in (
            '6k1/8/8/8/R7/8/8/1R5K w - - 0 1',
            '6k1/8/5K2/8/8/8/8/Q7 w - - 0 1',
        )]
    else:
        counts = {item['key']: item['completed'] for item in progress(state)['items']}
        last = state.get('exercise', {}).get('curriculum_key')
        if last is None and state.get('exercise', {}).get('initial_fen'):
            last = mate_key(state['exercise'])
        keys = list(MATE_PATTERNS)
        rng.shuffle(keys)
        keys.sort(key=lambda key: (counts[key] >= 2, key == last, counts[key]))
        roots = []
        for key in keys:
            if counts[key] >= 2: continue
            for file in range(1, 7):
                board = chess.Board(None)
                board.set_piece_at(chess.square(file, 7), chess.Piece(chess.KING, chess.BLACK))
                if key == 'back_rank':
                    for f in (file - 1, file, file + 1):
                        board.set_piece_at(chess.square(f, 6), chess.Piece(chess.PAWN, chess.BLACK))
                    board.set_piece_at(chess.square(0 if file > 3 else 7, rng.randrange(1, 6)), chess.Piece(chess.ROOK, chess.WHITE))
                    board.set_piece_at(chess.square(rng.randrange(1, 7), 0), chess.Piece(chess.KING, chess.WHITE))
                elif key == 'supported_queen':
                    board.set_piece_at(chess.square(file - 1, 5), chess.Piece(chess.KING, chess.WHITE))
                    board.set_piece_at(chess.square(file + 1, 5), chess.Piece(chess.QUEEN, chess.WHITE))
                else:
                    board.set_piece_at(chess.A7, chess.Piece(chess.ROOK, chess.WHITE))
                    board.set_piece_at(chess.B1, chess.Piece(chess.ROOK, chess.WHITE))
                    board.set_piece_at(chess.H1, chess.Piece(chess.KING, chess.WHITE))
                roots.append((key, board))
    # Keep category priority but vary placement/orientation within each category.
    for key, root in roots:
        variants = [root, root.transform(chess.flip_horizontal)]
        if not root.pawns:
            variants += [b.transform(chess.flip_diagonal) for b in list(variants)]
        variants += [b.mirror() for b in list(variants)]
        rng.shuffle(variants)
        for board in variants:
            if board.is_valid() and not board.is_game_over(): yield board, key
