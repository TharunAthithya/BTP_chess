"""Applied boards must be found quickly: verified seeds for rare motifs, constructed endgames."""
from itertools import islice

import chess
import pytest

from training import improve_service, skill_positions


@pytest.mark.parametrize("kind", ["fork", "pin", "mate"])
def test_every_seed_variant_is_playable(kind):
    boards = [b for fen in skill_positions.SEEDS[kind] for b in skill_positions.variants(fen)]
    assert len(boards) >= 16 and len({b.fen() for b in boards}) == len(boards)
    assert all(b.is_valid() and not b.is_game_over() for b in boards)
    assert {b.turn for b in boards} == {chess.WHITE, chess.BLACK}


def test_fork_variations_keep_a_knight_near_a_fork():
    # Stored seeds come first and may need a longer plan; only their random variations are pre-filtered.
    seeds = 4 * len(skill_positions.SEEDS["fork"])
    assert all(skill_positions.knight_near_fork(b) for b in islice(skill_positions.candidates("fork"), seeds, None))
    assert not skill_positions.knight_near_fork(chess.Board())


def test_harder_endgames_start_from_constructed_pawn_races():
    boards = list(islice(improve_service.candidates("endgame", 3), 20))
    assert len(boards) == 20
    assert all(set(p.piece_type for p in b.piece_map().values()) == {chess.KING, chess.PAWN} for b in boards)
