import io

import chess
import chess.pgn
import pytest
from chess.engine import Cp, Mate, MateGiven, PovScore

from chess_accuracy import (
    AccuracyResult,
    ACPLCalculator,
    LichessAccuracyCalculator,
    evaluate_game,
    win_percent,
)

CALCULATORS = [ACPLCalculator, LichessAccuracyCalculator]


def read(pgn: str) -> chess.pgn.Game:
    game = chess.pgn.read_game(io.StringIO(pgn))
    assert game is not None
    return game


def white(*scores) -> list[PovScore]:
    return [PovScore(score, chess.WHITE) for score in scores]


class FakeEngine:
    def __init__(self) -> None:
        self.positions: list[str] = []

    def analyse(self, board, limit, game=None):
        self.positions.append(board.fen())
        return {"score": PovScore(Cp(0), chess.WHITE)}


@pytest.mark.parametrize(
    ("score", "equivalent"),
    [(Cp(3000), 1000), (Mate(5), 1000), (MateGiven, 1000), (Mate(0), -1000)],
)
def test_win_percent_is_clamped(score, equivalent) -> None:
    assert win_percent(*white(score)) == win_percent(*white(Cp(equivalent)))


def test_win_percent_respects_the_point_of_view() -> None:
    assert win_percent(PovScore(Cp(100), chess.BLACK)) == win_percent(*white(Cp(-100)))


def test_custom_starting_position_with_black_to_move() -> None:
    game = read(
        '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/4P3/4K3 b - - 0 1"]\n\n1... Kd7 2. e4 *'
    )
    scores = white(Cp(0), Cp(40), Cp(10))
    assert ACPLCalculator.from_scores(game, scores) == AccuracyResult(30, 40)
    result = LichessAccuracyCalculator.from_scores(game, scores)
    assert result.white < 100 and result.black < 100


@pytest.mark.parametrize("calculator", CALCULATORS)
def test_color_without_moves(calculator) -> None:
    result = calculator.from_scores(read("1. e4 *"), white(Cp(0), Cp(0)))
    assert result.black is None


@pytest.mark.parametrize("calculator", CALCULATORS)
def test_score_count_must_match(calculator) -> None:
    with pytest.raises(ValueError, match="Expected 2 scores"):
        calculator.from_scores(read("1. e4 *"), white(Cp(0)))


def test_invalid_game_is_rejected() -> None:
    with pytest.raises(ValueError, match="Invalid game"):
        evaluate_game(FakeEngine(), read("1. e4 e4 *"))


def test_finished_position_is_not_sent_to_the_engine() -> None:
    engine = FakeEngine()
    scores = evaluate_game(engine, read("1. f3 e5 2. g4 Qh4# 0-1"))
    assert len(scores) == 5
    assert len(engine.positions) == 4
    assert scores[-1].white() == Mate(0)


@pytest.mark.parametrize("calculator", CALCULATORS)
def test_calculate_pgn_returns_one_result_per_game(calculator) -> None:
    pgn = io.StringIO("1. e4 e5 *\n\n1. d4 *\n")
    results = calculator(FakeEngine()).calculate_pgn(pgn)
    assert len(results) == 2
    assert results[0].black is not None
    assert results[1].black is None


def test_calculate_pgn_of_an_empty_file() -> None:
    assert ACPLCalculator(FakeEngine()).calculate_pgn(io.StringIO("")) == []
