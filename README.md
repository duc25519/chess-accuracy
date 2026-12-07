# chess-accuracy

ACPL and Lichess accuracy for [python-chess](https://python-chess.readthedocs.io/) games.
python-chess handles engines and PGNs; this package adds the metrics.

## Usage

```python
import chess.engine
import chess.pgn

from chess_accuracy import ACPLCalculator, LichessAccuracyCalculator

with open("game.pgn") as file:
    game = chess.pgn.read_game(file)

with chess.engine.SimpleEngine.popen_uci("/path/to/stockfish") as engine:
    engine.configure({"Threads": 4})
    calculator = LichessAccuracyCalculator(engine, chess.engine.Limit(depth=15))
    result = calculator.calculate(game)
    print(result.white, result.black)
```

You open, configure and close the engine. Any UCI engine works. The limit defaults to depth 15.

## A PGN file with several games

```python
with open("games.pgn") as file:
    results = calculator.calculate_pgn(file)  # one AccuracyResult per game, in file order
```

## Several metrics from one analysis

Each `calculate` call analyses the game again. To analyse once:

```python
from chess_accuracy import evaluate_game

scores = evaluate_game(engine, game, chess.engine.Limit(depth=15))
ACPLCalculator.from_scores(game, scores)
LichessAccuracyCalculator.from_scores(game, scores)
```

## Adding a metric

Subclass `AccuracyCalculatorInterface` and implement `calculate(game) -> AccuracyResult`; `calculate_pgn` comes with it.
`evaluate_game`, `win_percent` and `move_accuracy` are available as building blocks.

## Tests

```sh
uv run pytest
STOCKFISH_PATH=/path/to/stockfish uv run pytest  # includes the engine test
```
# chess-accuracy
