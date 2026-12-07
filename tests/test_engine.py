"""Tests against a real engine. Set STOCKFISH_PATH to run them."""

import os
from pathlib import Path

import chess
import chess.engine
import chess.pgn
import pytest

from chess_accuracy import ACPLCalculator, LichessAccuracyCalculator

STOCKFISH_PATH = os.environ.get("STOCKFISH_PATH")
pytestmark = pytest.mark.skipif(not STOCKFISH_PATH, reason="STOCKFISH_PATH is not set")


def test_calculators_on_a_game() -> None:
    with open(Path(__file__).parent / "test.pgn") as file:
        game = chess.pgn.read_game(file)
    limit = chess.engine.Limit(depth=10)

    with chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH) as engine:
        acpl = ACPLCalculator(engine, limit).calculate(game)
        accuracy = LichessAccuracyCalculator(engine, limit).calculate(game)
        engine.ping()  # the calculators must leave the engine running

    assert 0 <= acpl.white < acpl.black
    assert 0 <= accuracy.black < accuracy.white <= 100
