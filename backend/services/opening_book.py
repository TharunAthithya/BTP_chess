"""
ECO Opening Book Resolver Service.
Provides fast position and move-sequence lookup for standard chess openings.
"""

import chess
from typing import Dict, Any, Optional

OPENING_DATABASE = {
    # e4 Openings
    "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5": {"name": "Italian Game: Giuoco Piano", "eco": "C50", "description": "Classic opening focusing on rapid minor piece development and pressure on f7."},
    "1. e4 e5 2. Nf3 Nc6 3. Bc4 Nf6": {"name": "Italian Game: Two Knights Defense", "eco": "C55", "description": "Aggressive black defense counter-attacking White's e4 pawn."},
    "1. e4 e5 2. Nf3 Nc6 3. Bb5": {"name": "Ruy Lopez (Spanish Opening)", "eco": "C60", "description": "One of the oldest and most deeply analyzed openings, putting pressure on Black's c6 knight."},
    "1. e4 e5 2. Nf3 Nc6 3. d4": {"name": "Scotch Game", "eco": "C44", "description": "Direct central confrontation opening the d-file early."},
    "1. e4 e5 2. f4": {"name": "King's Gambit", "eco": "C30", "description": "Romantic era gambit offering f-pawn for rapid central domination."},
    "1. e4 e5 2. Nf3 Nf6": {"name": "Petrov's Defense", "eco": "C42", "description": "Solid, symmetrical counter-attacking defense for Black."},
    "1. e4 c5": {"name": "Sicilian Defense", "eco": "B20", "description": "The most popular counter-attacking opening against 1.e4, fighting for d4 from the flank."},
    "1. e4 c5 2. Nf3 d6 3. d4 cxd4 4. Nxd4 Nf6 5. Nc3 a6": {"name": "Sicilian Defense: Najdorf Variant", "eco": "B90", "description": "Sharp, highly tactical defense favored by Fischer and Kasparov."},
    "1. e4 c5 2. Nf3 d6 3. d4 cxd4 4. Nxd4 Nf6 5. Nc3 g6": {"name": "Sicilian Defense: Dragon Variant", "eco": "B70", "description": "Aggressive kingside fianchetto structure with mutual attacking prospects."},
    "1. e4 e6": {"name": "French Defense", "eco": "C00", "description": "Asymmetrical, solid defense leading to locked pawn structures and counterplay on c5."},
    "1. e4 c6": {"name": "Caro-Kann Defense", "eco": "B10", "description": "Extremely solid defense preparing d5 without blocking the light-squared bishop."},
    "1. e4 d5": {"name": "Scandinavian Defense", "eco": "B01", "description": "Direct challenge to White's center on move one."},
    "1. e4 g6": {"name": "Modern Defense", "eco": "B06", "description": "Hypermodern defense allowing White central space to strike back later."},
    "1. e4 Nf6": {"name": "Alekhine's Defense", "eco": "B02", "description": "Provocative defense enticing White's pawns forward to target them."},

    # d4 Openings
    "1. d4 d5 2. c4": {"name": "Queen's Gambit", "eco": "D06", "description": "Fundamental closed opening offering a flank pawn for central control."},
    "1. d4 d5 2. c4 e6": {"name": "Queen's Gambit Declined", "eco": "D30", "description": "Classical, rock-solid defense maintaining a firm foothold in the center."},
    "1. d4 d5 2. c4 c6": {"name": "Slav Defense", "eco": "D10", "description": "Popular defense supporting d5 while keeping the c8-h3 diagonal open for the bishop."},
    "1. d4 Nf6 2. c4 g6 3. Nc3 Bg7": {"name": "King's Indian Defense", "eco": "E60", "description": "Dynamic hypermodern setup creating sharp opposite-wing pawn storms."},
    "1. d4 Nf6 2. c4 e6 3. Nc3 Bb4": {"name": "Nimzo-Indian Defense", "eco": "E20", "description": "Controls e4 by pinning the knight, avoiding early central pawn commitments."},
    "1. d4 Nf6 2. Nf3 d5 3. Bf4": {"name": "London System", "eco": "D02", "description": "Schematic, solid opening developing the dark-squared bishop early outside the pawn chain."},
    "1. d4 f5": {"name": "Dutch Defense", "eco": "A80", "description": "Aggressive asymmetrical defense fighting for the e4 square from move one."},

    # Flank Openings
    "1. c4": {"name": "English Opening", "eco": "A10", "description": "Flank opening fighting for control of d5 while keeping options open."},
    "1. Nf3": {"name": "Réti Opening", "eco": "A04", "description": "Flexible hypermodern opening delaying central pawn commitments."}
}


def identify_opening_from_moves(move_sans: list) -> Optional[Dict[str, Any]]:
    """
    Identifies the chess opening name and ECO code from a sequence of SAN moves.
    """
    if not move_sans:
        return None

    # Construct PGN-style move prefix strings (up to 10 plies / 5 full moves)
    moves_to_check = []
    current_str = ""
    
    for i, san in enumerate(move_sans[:10]):
        move_num = (i // 2) + 1
        if i % 2 == 0:
            current_str += f"{move_num}. {san}"
        else:
            current_str += f" {san}"
        moves_to_check.append(current_str.strip())

    # Match longest move prefix in database first
    for move_seq in reversed(moves_to_check):
        if move_seq in OPENING_DATABASE:
            return OPENING_DATABASE[move_seq]

    # Prefix match fallback
    for key, data in OPENING_DATABASE.items():
        if any(key.startswith(seq) or seq.startswith(key) for seq in moves_to_check):
            return data

    return None


def get_opening_for_fen(fen: str) -> Optional[Dict[str, Any]]:
    """
    Attempts to identify opening for a given board position FEN.
    """
    board = chess.Board(fen)
    if board.fullmove_number > 8:
        return None # Past opening phase
    
    # We can reconstruct opening if board has move history or is early position
    return None
