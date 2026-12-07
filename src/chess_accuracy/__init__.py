"""ACPL and Lichess accuracy for python-chess games."""

from __future__ import annotations

import math
import statistics
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TextIO

import chess
import chess.engine
import chess.pgn
from chess.engine import Cp, Limit, Mate, PovScore, SimpleEngine

__all__ = [
    "ACPLCalculator",
    "AccuracyCalculatorInterface",
    "AccuracyResult",
    "LichessAccuracyCalculator",
    "evaluate_game",
    "move_accuracy",
    "win_percent",
]

# Lichess clamps evaluations to this many centipawns, and counts mates as this much
_CP_CEILING = 1000
_DEFAULT_LIMIT = Limit(depth=15)


@dataclass(frozen=True)
class AccuracyResult:
    """One value per player, `None` if that player made no moves.

    Attributes:
        white (float | None): White's value.
        black (float | None): Black's value.
    """

    white: float | None
    black: float | None


def _centipawns(score: PovScore) -> int:
    """Converts a score to clamped centipawns from White's POV.

    Args:
        score (PovScore): A centipawn or mate score from either side's POV.

    Returns:
        int: Centipawns between -1000 and 1000. Mates count as the limit.
    """
    # a huge mate score makes every mate hit the ceiling
    cp = score.white().score(mate_score=100 * _CP_CEILING)
    return max(-_CP_CEILING, min(cp, _CP_CEILING))


def win_percent(score: PovScore) -> float:
    """White's winning chance in percent, using Lichess's formula (https://lichess.org/page/accuracy).

    Args:
        score (PovScore): A centipawn or mate score from either side's POV.

    Returns:
        float: White's winning chance, between 0 and 100.
    """
    return 100 / (1 + math.exp(-0.00368208 * _centipawns(score)))


def move_accuracy(before: float, after: float) -> float:
    """Lichess accuracy of one move in percent, given the mover's win percent before and after it.

    Args:
        before (float): The mover's win percent before the move.
        after (float): The mover's win percent after the move.

    Returns:
        float: Accuracy between 0 and 100. It is 100 if the win percent did not drop.
    """
    if after >= before:
        return 100.0
    raw = (
        103.1668100711649 * math.exp(-0.04354415386753951 * (before - after))
        - 3.166924740191411
    )
    return max(0.0, min(raw + 1.0, 100.0))


def evaluate_game(
    engine: SimpleEngine, game: chess.pgn.Game, limit: Limit = _DEFAULT_LIMIT
) -> list[PovScore]:
    """Evaluates every position of a game's mainline once.

    Args:
        engine (SimpleEngine): A running engine. It is not closed.
        game (chess.pgn.Game): The game.
        limit (Limit, optional): Search limit per position. Defaults to depth 15.

    Returns:
        list[PovScore]: One score per position, starting position included.

    Raises:
        ValueError: If python-chess found errors while parsing the game.
    """
    if game.errors:
        # python-chess drops everything after a bad move, which would silently skew the results
        raise ValueError(f"Invalid game: {game.errors[0]}")

    engine_game = object()  # tells the engine that these positions are one game

    def evaluate(board: chess.Board) -> PovScore:
        """Scores one position, without the engine if the game is over.

        Args:
            board (chess.Board): The position.

        Returns:
            PovScore: The score of the position.
        """
        # not every engine can analyse a finished game
        if board.is_game_over():
            return PovScore(Mate(0) if board.is_checkmate() else Cp(0), board.turn)
        return engine.analyse(board, limit, game=engine_game)["score"]

    board = game.board()
    scores = [evaluate(board)]
    for move in game.mainline_moves():
        board.push(move)
        scores.append(evaluate(board))
    return scores


def _movers(game: chess.pgn.Game, scores: Sequence[PovScore]) -> list[chess.Color]:
    """The player of every move, after checking that there is one score per position.

    Args:
        game (chess.pgn.Game): The game.
        scores (Sequence[PovScore]): One score per position, starting position included.

    Returns:
        list[chess.Color]: The color that played each mainline move, in order.

    Raises:
        ValueError: If the number of scores is not the number of moves plus one.
    """
    move_count = sum(1 for _ in game.mainline_moves())
    if len(scores) != move_count + 1:
        raise ValueError(f"Expected {move_count + 1} scores, got {len(scores)}")
    first = game.board().turn
    return [first if index % 2 == 0 else not first for index in range(move_count)]


class AccuracyCalculatorInterface(ABC):
    """Base class for per-player game metrics."""

    @abstractmethod
    def calculate(self, game: chess.pgn.Game) -> AccuracyResult:
        """Calculates the metric for both players of a game.

        Args:
            game (chess.pgn.Game): The game.

        Returns:
            AccuracyResult: The value of each player.
        """

    def calculate_pgn(self, pgn: TextIO) -> list[AccuracyResult]:
        """Calculates the metric for every game in a PGN file.

        Args:
            pgn (TextIO): An open PGN file.

        Returns:
            list[AccuracyResult]: One result per game, in file order.

        Raises:
            ValueError: If python-chess found errors while parsing one of the games.
        """
        return [
            self.calculate(game)
            for game in iter(lambda: chess.pgn.read_game(pgn), None)
        ]


class ACPLCalculator(AccuracyCalculatorInterface):
    """Average centipawn loss. Lower is better."""

    def __init__(self, engine: SimpleEngine, limit: Limit = _DEFAULT_LIMIT) -> None:
        """Stores the engine and search limit used by `calculate`.

        Args:
            engine (SimpleEngine): A running engine. It is not closed.
            limit (Limit, optional): Search limit per position. Defaults to depth 15.
        """
        self.engine = engine
        self.limit = limit

    def calculate(self, game: chess.pgn.Game) -> AccuracyResult:
        """Analyses a game with the engine and calculates the metric.

        Args:
            game (chess.pgn.Game): The game.

        Returns:
            AccuracyResult: The value of each player.

        Raises:
            ValueError: If python-chess found errors while parsing the game.
        """
        return self.from_scores(game, evaluate_game(self.engine, game, self.limit))

    @staticmethod
    def from_scores(game: chess.pgn.Game, scores: Sequence[PovScore]) -> AccuracyResult:
        """Calculates the metric from the output of `evaluate_game`, without an engine.

        Args:
            game (chess.pgn.Game): The game.
            scores (Sequence[PovScore]): One score per position, starting position included.

        Returns:
            AccuracyResult: The value of each player.

        Raises:
            ValueError: If the number of scores is not the number of moves plus one.
        """
        losses: dict[chess.Color, list[int]] = {chess.WHITE: [], chess.BLACK: []}
        for color, before, after in zip(_movers(game, scores), scores, scores[1:]):
            change = _centipawns(before) - _centipawns(after)
            losses[color].append(max(0, change if color == chess.WHITE else -change))

        def average(values: list[int]) -> float | None:
            """Averages one player's losses.

            Args:
                values (list[int]): Centipawn loss of each move.

            Returns:
                float | None: The mean, or `None` if there are no moves.
            """
            return statistics.fmean(values) if values else None

        return AccuracyResult(
            average(losses[chess.WHITE]), average(losses[chess.BLACK])
        )


class LichessAccuracyCalculator(AccuracyCalculatorInterface):
    """Lichess game accuracy in percent. Higher is better."""

    def __init__(self, engine: SimpleEngine, limit: Limit = _DEFAULT_LIMIT) -> None:
        """Stores the engine and search limit used by `calculate`.

        Args:
            engine (SimpleEngine): A running engine. It is not closed.
            limit (Limit, optional): Search limit per position. Defaults to depth 15.
        """
        self.engine = engine
        self.limit = limit

    def calculate(self, game: chess.pgn.Game) -> AccuracyResult:
        """Analyses a game with the engine and calculates the metric.

        Args:
            game (chess.pgn.Game): The game.

        Returns:
            AccuracyResult: The value of each player.

        Raises:
            ValueError: If python-chess found errors while parsing the game.
        """
        return self.from_scores(game, evaluate_game(self.engine, game, self.limit))

    @staticmethod
    def from_scores(game: chess.pgn.Game, scores: Sequence[PovScore]) -> AccuracyResult:
        """Calculates the metric from the output of `evaluate_game`, without an engine.

        Args:
            game (chess.pgn.Game): The game.
            scores (Sequence[PovScore]): One score per position, starting position included.

        Returns:
            AccuracyResult: The value of each player.

        Raises:
            ValueError: If the number of scores is not the number of moves plus one.
        """
        _movers(game, scores)
        win_percents = [win_percent(score) for score in scores]
        if game.board().fen() == chess.STARTING_FEN:
            # Lichess uses a nominal initial evaluation: 0 cp / 50 Win%
            win_percents[0] = 50.0
        return _game_accuracy(win_percents, game.board().turn)


def _game_accuracy(
    win_percents: Sequence[float], start_color: chess.Color
) -> AccuracyResult:
    """Aggregates ordered position win percents (White's POV) using Lichess's formula.

    Args:
        win_percents (Sequence[float]): One win percent per position, in game order.
        start_color (chess.Color): The player of the first move.

    Returns:
        AccuracyResult: The game accuracy of each player.
    """
    win_percents = list(win_percents)
    move_count = len(win_percents) - 1
    if move_count < 1:
        return AccuracyResult(white=None, black=None)

    window_size = max(2, min(move_count // 10, 8))
    prefix_count = max(0, min(window_size, len(win_percents)) - 2)
    windows = [win_percents[:window_size]] * prefix_count
    windows.extend(
        win_percents[index : index + window_size]
        for index in range(len(win_percents) - window_size + 1)
    )
    weights = [max(0.5, min(statistics.pstdev(window), 12.0)) for window in windows]

    moves: dict[chess.Color, list[tuple[float, float]]] = {
        chess.WHITE: [],
        chess.BLACK: [],
    }
    for index, (before, after, weight) in enumerate(
        zip(win_percents, win_percents[1:], weights)
    ):
        color = start_color if index % 2 == 0 else not start_color
        if color == chess.BLACK:
            before, after = 100.0 - before, 100.0 - after
        moves[color].append((move_accuracy(before, after), weight))

    def combine(values: list[tuple[float, float]]) -> float | None:
        """The mean of the weighted mean and the harmonic mean.

        Args:
            values (list[tuple[float, float]]): An (accuracy, weight) pair per move.

        Returns:
            float | None: The combined accuracy, or `None` if there are no moves.
        """
        if not values:
            return None
        weighted_mean = sum(accuracy * weight for accuracy, weight in values) / sum(
            weight for _, weight in values
        )
        harmonic_mean = len(values) / sum(
            1.0 / max(1.0, accuracy) for accuracy, _ in values
        )
        return (weighted_mean + harmonic_mean) / 2

    return AccuracyResult(combine(moves[chess.WHITE]), combine(moves[chess.BLACK]))
