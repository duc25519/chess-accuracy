import chess
import pytest

from chess_accuracy import AccuracyResult, _game_accuracy


def test_lichess_game_accuracy_from_win_percents() -> None:
    result = _game_accuracy(
        [50.0, 40.0, 45.0, 20.0, 25.0],
        chess.WHITE,
    )

    assert result.white == pytest.approx(42.64140741115225)
    assert result.black == pytest.approx(80.81529992041436)


def test_lichess_game_accuracy_has_no_value_for_a_color_without_moves() -> None:
    result = _game_accuracy(
        [50.0, 50.0],
        chess.WHITE,
    )

    assert result == AccuracyResult(white=100.0, black=None)


def test_lichess_game_accuracy_handles_an_empty_game() -> None:
    result = _game_accuracy(
        [50.0],
        chess.WHITE,
    )

    assert result == AccuracyResult(white=None, black=None)


def test_lichess_game_accuracy_floors_values_for_harmonic_mean() -> None:
    result = _game_accuracy(
        [100.0, 0.0, 100.0, 0.0],
        chess.WHITE,
    )

    assert result == AccuracyResult(white=0.5, black=0.5)
