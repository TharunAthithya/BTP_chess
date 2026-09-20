import chess
import chess.engine
from pathlib import Path

def test_fen(fen):
    board = chess.Board(fen)
    if not board.is_valid():
        print(f"FAILED: {fen} IS INVALID! STATUS: {board.status()}")
        return False
        
    engine_path = Path("d:/Projects/chess_coach/backend/engines/stockfish.exe")
    engine = chess.engine.SimpleEngine.popen_uci(str(engine_path))
    try:
        results = engine.analyse(board, chess.engine.Limit(depth=15), multipv=2)
        if isinstance(results, dict):
            results = [results]
        
        cands = []
        is_mate = False
        for res in results:
            score = res["score"].pov(board.turn)
            if score.is_mate():
                is_mate = True
                cands.append(10000)
            else:
                cands.append(score.score())
                
        print(f"FEN: {fen}")
        print(f"Mate: {is_mate}, Scores: {cands}")
        if is_mate:
            print("PASSED")
            return True
        elif len(cands) >= 2 and cands[0] is not None and cands[1] is not None and abs(cands[0] - cands[1]) >= 100:
            print("PASSED")
            return True
        else:
            print("FAILED (no tactical edge)")
            return False
    finally:
        engine.quit()

test_fen("8/8/8/8/2q3k1/8/4P3/3NK3 w - - 0 1")
test_fen("6k1/5ppp/8/8/8/8/8/4R1K1 w - - 0 1")
test_fen("6k1/5ppp/8/8/8/8/3R3P/6K1 w - - 0 1")
test_fen("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 0 4")
