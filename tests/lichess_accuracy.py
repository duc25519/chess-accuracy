from pathlib import Path

import chess.engine
import chess.pgn

from chess_accuracy import ACPLCalculator, LichessAccuracyCalculator, evaluate_game

with open(Path(__file__).parent / "test.pgn") as file:
    game = chess.pgn.read_game(file)
    assert game is not None

with chess.engine.SimpleEngine.popen_uci(
    "/home/duc/Documents/stockfish/stockfish-linux-x86-64-universal"
) as engine:
    scores = evaluate_game(engine, game, chess.engine.Limit(depth=15))

print("ACPL:", ACPLCalculator.from_scores(game, scores))
print("Accuracy:", LichessAccuracyCalculator.from_scores(game, scores))
