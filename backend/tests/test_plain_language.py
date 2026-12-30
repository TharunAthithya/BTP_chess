"""Aura's own wording must stay short, plain and true."""
import re

import pytest

from analysis.turning_points import detect_turning_points
from coaching.gemini_coach import build_stockfish_fallback_explanation, build_stockfish_fallback_game_review
from coaching.plain_language import move_cost, shorten
from training.improve_service import CONCEPT_GUIDES

JARGON = re.compile(r'centipawn|\bcpl?\b|continuation|\bevidence\b|evaluation|stockfish 16|\bmaterial\b', re.I)


def played(move='Nf6', best='g6', loss=120, before=40, after=-80, **more):
    return {'move_number': 3, 'player_color': 'black', 'player_move': move, 'best_move': best, 'centipawn_loss': loss,
            'evaluation_before_cp': before, 'evaluation_after_cp': after, 'classification': 'mistake',
            'best_line': [best, 'Qf3', 'Nf6'], 'fen_before': f'{move}{best}{loss}', **more}


def assert_plain(text):
    assert not JARGON.search(text), text
    for sentence in re.split(r'(?<=[.!?])\s', text):
        assert len(sentence.split()) <= 15, sentence


@pytest.mark.parametrize('before,after,loss,words', [
    (43, -19950, 19993, 'allowed a forced checkmate'),
    (19950, 300, 19650, 'missed a forced checkmate'),
    (19950, 19850, 100, 'still wins'),
    (-19900, -19950, 50, 'could not stop checkmate'),
    (40, -90, 130, 'cost about 1.3 pawns'),
    (40, 35, 5, 'was a good move'),
])
def test_move_cost_describes_what_happened(before, after, loss, words):
    assert words in move_cost(played(before=before, after=after, loss=loss))


def test_shorten_keeps_move_numbers_together():
    assert shorten('Play 3. Nf3 next. Then castle. Then rest.') == 'Play 3. Nf3 next. Then castle.'
    assert shorten('After 3... Nf6 you are fine. Go on! Extra.') == 'After 3... Nf6 you are fine. Go on!'
    assert shorten('1. e4 is good. It opens lines. More.') == '1. e4 is good. It opens lines.'
    assert shorten('Your knight goes to e4. Then to f6. More.') == 'Your knight goes to e4. Then to f6.'
    assert shorten('Short') == 'Short'


def test_explanations_without_ai_are_plain():
    result = build_stockfish_fallback_explanation(played(), note='Gemini API note: 429 secret detail')
    for text in result.values():
        assert_plain(text)
        assert 'Gemini' not in text and 'Your move' not in text


def test_game_review_without_ai_is_plain_and_counts_only_the_player():
    mine = played(player_color='white', move='Bc4', best='Nf3', loss=10, classification='best')
    theirs = played(loss=19993, after=-19950, classification='blunder')
    review = build_stockfish_fallback_game_review([mine, theirs], {
        'worst_move': {'move_number': 3, 'player_color': 'white', 'played_move': 'Bc4', 'best_move': 'Nf3', 'centipawn_loss': 10},
        'opening': {'name': 'Italian Game'}})
    assert review['opening_summary'] == 'This was the Italian Game. You played this part well.'
    assert review['overall_advice'] == 'Well played. You made no big mistakes.'
    assert 'before the endgame' in review['endgame_summary']
    for text in review.values():
        assert_plain(text)


def test_only_moves_that_mattered_are_key_moments(monkeypatch):
    monkeypatch.setattr('analysis.turning_points.generate_coaching_explanation',
                        lambda res, difficulty: build_stockfish_fallback_explanation(res))
    points = detect_turning_points([played('Bxd1', 'Bxd1', 90), played('Bg4', 'Nf6', 23), played('Nxe5', 'd4', 450)])
    assert [p['played_move'] for p in points] == ['Nxe5']


def test_skill_guides_are_plain():
    for guide in CONCEPT_GUIDES.values():
        for text in [guide['meaning'], guide['impact'], guide['habit'], *guide['steps']]:
            assert_plain(text)
