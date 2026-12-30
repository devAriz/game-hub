# Game Hub: Plan

Python + pygame-ce, for a first-semester student. Simple, commented code. No placeholders, TODOs or skipped functions.

## 1. Folder structure

```
main.py             window, main loop, main menu, mode/difficulty screen
common.py           colours, fonts, Button, animation helper, AI worker, BaseGame
sounds.py           sounds generated in code, mute
tictactoe.py        draughts.py        chess_game.py
rps.py              connect_four.py    snakes_ladders.py
requirements.txt    pygame-ce, chess
VIVA_NOTES.md       explanation for the viva
tests/              __init__.py and one test_<file>.py per file (unittest)
```

- The chess file is `chess_game.py`. A file called `chess.py` would hide the `chess` library.
- Run: `.venv\Scripts\python main.py`. Test: `.venv\Scripts\python -m unittest discover -s tests -t .`
- A local `.venv` (Python 3.12) holds the packages. Keep `pygame-ce==2.5.5`: Windows Smart App Control on this PC blocks the DLLs of the newer build. Never change the venv, the package versions or Windows security settings. Ignore the empty file named `Game Hub`.

## 2. sounds.py

- `init()`: opens the mixer and builds the sounds with `math` and `array` only. If there is no audio device, it switches sound off and never raises an error.
- `play(name)`: names are `click move capture dice win lose draw`. Safe to call at any time, even before `init()`.
- `toggle_mute()` returns the new state; `is_muted()`.

## 3. common.py

- Constants: `WIDTH, HEIGHT = 1000, 720`, `FPS = 60`, `BOARD_AREA = pygame.Rect(40, 90, 600, 600)`, side panel `PANEL = pygame.Rect(670, 90, 290, 600)`, and the named colours.
- `MODE_2P = "2p"`, `MODE_AI = "ai"`, `EASY = "easy"`, `HARD = "hard"`.
- `draw_text(surface, text, size, colour, center=None, topleft=None, bold=False)` with cached fonts.
- `Button(rect, text, colour=...)`: `draw(surface)`, `clicked(event)` (left mouse button down inside the rect, using `event.pos`).
- `Tween(start, end, duration)`: `update(dt)`, `value` (a number or an (x, y) pair, eased), `done`.
- `SearchStopped(Exception)`.
- `AIWorker`: runs one search in a daemon thread.
  - `start(search, *args, time_limit)` calls `search(*args, stop)`. `stop()` returns True once the job is cancelled or out of time.
  - `busy`; `poll()` returns the move once, or None; `cancel()` returns immediately.
  - Every job is its own object, so a late result from a cancelled job is thrown away.
  - An exception in a search is stored and re-raised by `poll()`, never hidden.
- `BaseGame`: the parent class of every game (section 4).

## 4. The interface every game file follows

Each file has two parts: **rules and AI first** (plain functions/classes, no pygame drawing, testable without a window), then **one class `Game(BaseGame)`**.

```python
class Game(BaseGame):
    TITLE = "Connect Four"
    HAS_DIFFICULTY = True             # False for Rock Paper Scissors, Snakes and Ladders

    def new_round(self): ...          # reset the board; called by __init__ and restart()
    def handle_board_event(self, event): ...   # input for the board only
    def update_game(self, dt): ...    # animations and AI; dt is in seconds
    def draw_board(self, surface): ...
```

`BaseGame(mode, difficulty)` provides the rest, and games must not write their own version:

- `handle_event(event)`: Restart, Back to Menu and Mute buttons, then `handle_board_event` if the round is not over.
- `update(dt)`, `draw(surface)`: background, title, turn indicator, scoreboard, buttons, board, winner screen.
- `restart()`: cancels the AI, keeps the scores, calls `new_round()`. `close()`: cancels the AI.
- `self.current` (0 = Player 1, 1 = Player 2 or Computer), `self.names`, `self.scores` (`[p1, p2, draws]`), `self.message` (extra line in the panel), `self.ai` (an `AIWorker`), `self.want_menu`.
- `is_ai_turn()`: True in vs AI mode when `self.current == 1` and the round is not over.
- `finish(winner)`: 0, 1 or None for a draw. Updates the score once, plays win/lose/draw, shows the winner screen. `self.over`, `self.winner`.

`main.py` creates `Game(mode, difficulty)`, passes it events, and returns to the menu when `want_menu` is True, calling `close()` first. Closing the window also calls `close()`.

## 5. Rules for all games

- Player 1 is the human and moves first in vs AI mode.
- Clicks are ignored while a piece is animating or the AI is thinking.
- Legal moves are highlighted wherever the player chooses a square, piece or column.
- Clicks use `event.pos`, so tests can send events without a real mouse.
- Boards and pieces are shapes only: no image files, no Unicode chess symbols.
- Minimax AIs for Draughts, Chess and Connect Four: alpha-beta, iterative deepening up to a depth limit (lower for Easy), on a **copy** of the board, calling `stop()` at every node. When stopped, raise `SearchStopped` and return the best move of the last finished depth. There is always a legal fallback move.

## 6. Game decisions

- **Tic Tac Toe**: Hard = full minimax. Easy = often a random move.
- **Draughts**: Player 1 has the dark pieces at the bottom and moves first. Captures are forced, any capture may be chosen, and a multi-jump must be completed by the same piece. A man that reaches the last row is crowned and its turn ends. Kings move and capture one step in any diagonal direction. A player with no legal move loses. Draw: the same position three times, or 40 moves each without a capture or a man moving.
- **Chess**: python-chess decides all rules. Player 1 is White. A promotion picker offers queen, rook, bishop, knight. Draws include stalemate, insufficient material, threefold repetition and the 50-move rule.
- **Rock Paper Scissors**: best of 5, so first to 3 round wins; drawn rounds are replayed. The AI chooses **before** the player's click is handled, using past moves only. In 2-player mode only "ready" is shown until both have chosen (A/S/D and J/K/L = rock/paper/scissors).
- **Connect Four**: 6 rows x 7 columns, falling discs, winning four highlighted.
- **Snakes and Ladders**: an exact roll is needed to land on 100, otherwise the token stays. One roll per turn. The computer rolls by itself.

## 7. Tasks

1. common.py, sounds.py, main.py, requirements.txt and their tests
2. One task per game, with its tests
3. VIVA_NOTES.md
4. One final test of the whole app

A game task edits only its own file and its own test. If it needs a change in common.py, it reports that instead of making it.
