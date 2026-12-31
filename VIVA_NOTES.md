# Game Hub — Viva Study Notes

These notes explain how the **Game Hub** project works in plain English so you can confidently answer questions in your viva. Every file name, class, function, depth limit, time limit, and rule below matches the actual code in this folder.

---

## 1. How to Run and Test

Everything uses the local Python 3.12 virtual environment (`.venv`) inside the project folder so all required libraries are already installed and isolated.

### Run the application
```powershell
.venv\Scripts\python main.py
```

### Run the full test suite
```powershell
.venv\Scripts\python -m unittest discover -s tests -t .
```

### Run one test file by itself
```powershell
.venv\Scripts\python -m unittest tests.test_tictactoe
```
(Replace `test_tictactoe` with `test_common`, `test_sounds`, `test_main`, `test_draughts`, `test_chess_game`, `test_rps`, `test_connect_four`, or `test_snakes_ladders`.)

### Important environment details
- **`requirements.txt`** contains only two packages: `pygame-ce==2.5.5` and `chess` (`python-chess`).
- **Why `pygame-ce==2.5.5` is pinned:** Windows Smart App Control on this machine blocks DLLs in newer `pygame-ce` builds, so version `2.5.5` is kept.
- **How tests run without opening a window:** Every test file sets:
  ```python
  os.environ["SDL_VIDEODRIVER"] = "dummy"
  os.environ["SDL_AUDIODRIVER"] = "dummy"
  ```
  **before** `import pygame`. That tells SDL (the library under pygame) to draw onto a virtual off-screen display and skip real audio hardware. Mouse clicks in tests are sent as synthetic `pygame.MOUSEBUTTONDOWN` events carrying `event.pos`, and every game reads `event.pos` instead of querying a real hardware mouse on click.

---

## 2. What Each File Does

Every game file follows the same clean two-part structure:
- **Part 1 — Rules and AI:** plain Python functions (no pygame drawing), so the rules and AI can be tested directly without a window.
- **Part 2 — UI class `Game(BaseGame)`:** handles mouse/keyboard input, animations, and drawing inside `common.BOARD_AREA`.

| File | Role |
|---|---|
| `main.py` | Entry point. Contains `GAMES`, `_draw_icon`, and `App`. Opens a sharp borderless full-screen window (see section 11), runs the `60` FPS main loop (`App.run`), draws the 3×2 main menu and the mode/difficulty setup screen, dynamically imports the chosen game with `importlib.import_module`, and safely closes games on exit. |
| `common.py` | Shared code used by `main.py` and all six games: window/layout constants (`WIDTH`, `HEIGHT`, `FPS`, `BOARD_AREA`, `PANEL`), mode/difficulty constants (`MODE_2P`, `MODE_AI`, `EASY`, `HARD`), colour palette, cached font/text helpers (`get_font`, `draw_text`, `_wrap_text`), clickable `Button`, eased animation helper `Tween`, background thread runner (`SearchStopped`, `_AIJob`, `AIWorker`), and the parent class `BaseGame`. |
| `view.py` | The one scale used for everything on screen. Turns 1280 x 720 design units into real pixels for drawing, and mouse pixels back into design units (see section 11). |
| `sounds.py` | Builds all seven sound effects (`click`, `move`, `capture`, `dice`, `win`, `lose`, `draw`) mathematically in Python using only `math` and `array` — no `.wav` or `.mp3` files. Exposes `init()`, `play(name)`, `toggle_mute()`, and `is_muted()`. |
| `tictactoe.py` | Tic Tac Toe on a 3×3 board stored as a 9-element list (`EMPTY`, `X`, `O`). Rules (`new_board`, `legal_moves`, `check_winner`, `is_full`), full `minimax` with alpha-beta pruning (`best_move` for Hard, `easy_move` for Easy), and `Game(BaseGame)` with hover previews, animated `X`/`O` strokes, and an animated winning line. |
| `draughts.py` | English Draughts (Checkers) on an 8×8 board using dark squares only. Enforces forced captures, multi-jumps by the same piece, crowning that ends the turn, king movement in all 4 diagonal directions, win when the opponent has no pieces or no legal moves, and draws by threefold repetition or the 40-move (80-ply) no-progress rule (`DRAW_MOVE_LIMIT = 40`, `DRAW_PLY_LIMIT = 80`). Includes `evaluate_board`, `order_moves`, `alpha_beta`, and iterative-deepening `choose_ai_move`. |
| `chess_game.py` | Full Chess using the `chess` (`python-chess`) library for legal moves and draw/checkmate rules (`check_game_outcome`). Includes piece values (`PIECE_VALUES`), piece-square tables (`PIECE_TABLES`), `evaluate_board`, MVV-LVA move ordering (`_move_order_score`, `order_moves`), `plain_minimax` (for test verification), `alpha_beta`, iterative-deepening `choose_ai_move`, geometric shape-only piece drawing (`draw_piece`), and `Game(BaseGame)` with a 4-piece promotion picker (`PROMOTION_CHOICES`), castling animation, en passant handling, and recent SAN move text. |
| `rps.py` | Best-of-5 Rock Paper Scissors (first to `WINS_NEEDED = 3` round wins; draws are replayed). Includes `round_winner`, `outcome_reason`, `predict_player_move`, `choose_ai_move`, procedural hand drawings (`draw_hand`), clickable cards in vs AI mode, and simultaneous secret keyboard play (`A/S/D` and `J/K/L`) in 2-player mode. Overrides `draw_turn_card` for simultaneous 2-player display. |
| `connect_four.py` | Connect Four on a 6×7 board (`ROWS = 6`, `COLS = 7`, `ALL_LINES` = 69 four-cell lines). Includes `drop`, `landing_row`, `is_winning_move`, `winner`, `is_full`, window-based `evaluate` / `evaluate_window`, centre-first `COLUMN_ORDER = (3, 2, 4, 1, 5, 0, 6)`, `alpha_beta`, and iterative-deepening `choose_ai_move`. `Game(BaseGame)` pre-renders a blue board front with 42 transparent holes (`_build_board_front`) so gravity-driven discs visibly fall behind the frame and bounce, and pulses the winning four discs. |
| `snakes_ladders.py` | Snakes and Ladders on a 10×10 zigzag board (`square_to_grid`, `square_to_pixel`) with 8 ladders and 8 snakes stored in one `JUMPS` dictionary. Enforces an exact roll to reach 100 (`move_result`), one roll per turn, automatic AI rolls after `AI_ROLL_DELAY = 0.55` seconds, tumbling die animation, square-by-square walking, ladder climbing, and curvy S-shaped snake sliding (`snake_curve_point`). |
| `requirements.txt` | Lists the third-party dependencies (`pygame-ce==2.5.5` and `chess`). |
| `PLAN.md` | The design specification and shared contract all files follow. |
| `VIVA_NOTES.md` | This viva study guide. |
| `tests/` | `unittest` test suite containing `__init__.py` and one test file per module: `test_sounds.py`, `test_common.py`, `test_main.py`, `test_tictactoe.py`, `test_draughts.py`, `test_chess_game.py`, `test_rps.py`, `test_connect_four.py`, and `test_snakes_ladders.py`. |

---

## 3. How `main.py`, `BaseGame`, and a Game Work Together

The project uses inheritance and a shared interface so all six games look consistent and never duplicate menu, button, scoreboard, or thread-cleanup code.

### Step-by-step lifecycle

1. **Startup (`App.__init__` in `main.py`)**
   - Calls `pygame.init()`, `pygame.font.init()`, and `sounds.init()`.
   - Opens the `1000 x 720` window (unless tests pass an off-screen `screen` surface).
   - Starts in `self.state = "menu"`, showing six game cards built from `GAMES`.

2. **Choosing a game (`_open_setup` and `_start_game` in `main.py`)**
   - Clicking a game card calls `_open_setup(title, module_name)`, which imports that module on demand using `importlib.import_module(module_name)`.
   - It reads two class attributes from `module.Game`:
     - `TITLE` — heading shown on the setup screen and game header.
     - `HAS_DIFFICULTY` — `True` for Tic Tac Toe, Draughts, Chess, and Connect Four; `False` for Rock Paper Scissors and Snakes and Ladders (so clicking **vs AI** skips the Easy/Hard step and starts immediately).
   - Clicking **2 Players**, **Easy**, or **Hard** calls `_start_game(mode, difficulty)`, which runs:
     ```python
     self.game = self.selected_module.Game(mode, difficulty)
     self.state = "game"
     ```

3. **The main loop (`App.run` in `main.py`)**
   - Runs at `FPS = 60` using `clock.tick(common.FPS) / 1000.0`.
   - Caps `dt` (seconds since last frame) at `0.05` seconds so a lag spike never makes an animation jump wildly.
   - Each frame does three things:
     1. **Events:** `self.game.handle_event(event)` — if `self.game.want_menu` becomes `True`, calls `_leave_game()`.
     2. **Update:** `self.game.update(dt)` — advances timers, animations, and AI polling.
     3. **Draw:** `self.game.draw(self.screen)` followed by `pygame.display.flip()`.
   - A `try ... finally` block guarantees `self.close()` and `pygame.quit()` run even if an error happens.

4. **What `BaseGame` (`common.py`) handles for every game**
   - **Shared state:** `self.mode`, `self.difficulty`, `self.current` (`0` = Player 1, `1` = Player 2 / Computer), `self.names`, `self.scores` (`[p1_wins, p2_wins, draws]`), `self.message`, `self.ai` (an `AIWorker`), `self.want_menu`, `self.over`, and `self.winner`.
   - **Shared buttons & events (`handle_event`):** checks the side-panel **Restart**, **Sound: ON/OFF**, and **Back to Menu** buttons first, then the winner overlay's **Restart** and **Back to Menu** buttons when visible, and only forwards to `self.handle_board_event(event)` if `not self.over`.
   - **Shared drawing (`draw`):** fills `BG`, draws the title and mode badge (`_draw_header`), draws the frame around `BOARD_AREA` (`_draw_board_frame`), calls `self.draw_board(surface)`, draws the right-hand `PANEL` (`_draw_panel` -> `draw_turn_card`, `self.message`, scoreboard, and buttons), and draws the translucent winner popup (`_draw_winner_overlay`) once `WINNER_DELAY = 0.8` seconds have passed after `finish(winner)`.
   - **Shared lifecycle helpers:**
     - `is_ai_turn()` returns `True` when `self.mode == MODE_AI and self.current == 1 and not self.over`.
     - `finish(winner)` runs once per round (`if self.over: return`), cancels the AI, updates `self.scores`, and plays `"win"`, `"lose"` (when Computer wins in vs AI mode), or `"draw"`.
     - `restart()` cancels any running AI search, keeps `self.scores`, resets `self.current = 0`, `self.over = False`, `self.winner = None`, clears `self.message`, and calls `self.new_round()`.
     - `close()` calls `self.ai.cancel()`.

5. **What each game subclass must implement**
   Every game inherits from `common.BaseGame` and implements four hook methods:
   - `new_round(self)` — reset the board and animations (called automatically by `BaseGame.__init__` and `BaseGame.restart()`).
   - `handle_board_event(self, event)` — process clicks or keys for that game's board only.
   - `update_game(self, dt)` — advance animations and start/poll the AI.
   - `draw_board(self, surface)` — draw the game inside `common.BOARD_AREA`.

   *(Optional override: `rps.py` overrides `draw_turn_card(self, surface)` so 2-player mode shows `"SIMULTANEOUS / Both Players"` instead of `"CURRENT TURN / Player 1"`, while falling back to `super().draw_turn_card(surface)` in vs AI mode or when the match is over.)*

6. **Leaving a game cleanly**
   - Clicking **Back to Menu** sets `self.want_menu = True`.
   - `main.py` detects `self.game.want_menu`, calls `_leave_game()`, which calls `self.game.close()` (cancelling any running AI thread) and sets `self.state = "menu"`.

---

## 4. Minimax and Alpha-Beta Pruning (with Tiny Worked Examples)

### What is Minimax?

Minimax is a decision algorithm for two-player, turn-based, zero-sum games (one player's gain is the other player's loss).

- The AI is called **MAX** — it wants the **highest** possible score.
- The opponent is called **MIN** — we assume the opponent plays smartly and tries to leave the AI with the **lowest** possible score.
- To choose a move, MAX looks ahead: *"If I make Move A, what is the worst score MIN can force on me? If I make Move B, what is the worst score MIN can force on me? I will pick the move whose worst-case result is highest."*

#### Tiny Minimax Worked Example

Suppose it is **MAX's turn** and MAX has two moves: **A** or **B**. After MAX moves, **MIN** has two replies for each:

```text
               [MAX]  <-- picks max(3, 1) = 3  ==> chooses Move A!
              /     \
       Move A/       \Move B
            /         \
         [MIN]       [MIN]
         /   \       /   \
       +3    +5    +1    +9
```

1. Under **Move A**, MIN chooses between `+3` and `+5`. Because MIN wants to hurt MAX, MIN picks **`+3`**.
2. Under **Move B**, MIN chooses between `+1` and `+9`. Even though `+9` looks great for MAX, MIN will never let MAX have it — MIN picks **`+1`**.
3. Back at the top, MAX compares `Move A -> +3` against `Move B -> +1`, and chooses **Move A**.

*(In `tictactoe.py`, `minimax` scores an AI win as `10 - depth`, an AI loss as `depth - 10`, and a draw as `0`. Subtracting `depth` makes the AI prefer winning in fewer moves and delaying a loss as long as possible.)*

---

### What is Alpha-Beta Pruning?

Plain minimax checks **every** branch of the tree, even branches that cannot possibly change the final answer. **Alpha-beta pruning** cuts off ("prunes") those useless branches while returning the **exact same move and score** as plain minimax.

We carry two numbers down the recursion:
- **`alpha`** — the **best (highest)** score MAX is already guaranteed to get somewhere on the path so far (starts at `-INF`).
- **`beta`** — the **best (lowest)** score MIN is already guaranteed to hold MAX down to so far (starts at `+INF`).

Whenever **`beta <= alpha`** (written `beta <= alpha` in `tictactoe.py` and `draughts.py`, or `alpha >= beta` in `connect_four.py` and `chess_game.py`), we `break` out of the loop immediately.

#### Tiny Alpha-Beta Worked Example (Showing a Cut)

Take the **exact same tree** from above, searching left to right:

```text
               [MAX]  (starts: alpha = -inf, beta = +inf)
              /     \
       Move A/       \Move B
            /         \
         [MIN]       [MIN]  (receives alpha = 3, beta = +inf)
         /   \       /   \
       +3    +5    +1   [+9]  <-- PRUNED! Never visited!
```

Step by step:
1. MAX explores **Move A** first.
   - MIN checks `+3` (`beta` becomes `3`), then `+5` (`3` is still smaller).
   - MIN returns **`+3`** to MAX.
   - Now MAX knows it can guarantee **at least `+3`**, so MAX updates **`alpha = 3`**.
2. Next, MAX explores **Move B**, passing `alpha = 3, beta = +inf` down to MIN.
   - MIN looks at its first child and gets **`+1`**.
   - MIN updates **`beta = 1`** (MIN can hold MAX to at most `+1` here).
   - Check the cutoff rule: **`beta (1) <= alpha (3)` -> TRUE!**
   - **CUT!** We skip `+9` completely. Why? Because MIN already has `+1` available under Move B, so Move B's final score can only be `1` or *even worse* for MAX. Since MAX already has Move A worth `+3`, MAX will never choose Move B no matter what the skipped child is!

#### Why move ordering matters
Alpha-beta cuts far more branches if strong moves are checked **first**, because `alpha` rises quickly (or `beta` drops quickly). That is why our games sort moves before looping:
- **`connect_four.py`**: `COLUMN_ORDER = (3, 2, 4, 1, 5, 0, 6)` checks centre columns first.
- **`draughts.py`**: `order_moves` tries multi-captures, single captures, crownings, and centre squares first.
- **`chess_game.py`**: `_move_order_score` and `order_moves` try the previous depth's best move first, then captures ranked by **MVV-LVA** (Most Valuable Victim minus Least Valuable Attacker: `10000 + 10 * victim_value - attacker_value`), then promotions (`8000 + PIECE_VALUES[move.promotion]`).
- **`chess_game.py`** also keeps `plain_minimax` so `tests/test_chess_game.py` can verify that `alpha_beta` returns the exact same score as unpruned minimax!

---

## 5. Depth Limit, Iterative Deepening, and Evaluation Function

### Why we need a depth limit
- **Tic Tac Toe** has at most 9 moves, so `tictactoe.py` searches all the way to the end of the game (perfect play — Hard AI never loses).
- **Connect Four**, **Draughts**, and **Chess** have enormous game trees. Searching all the way to checkmate or a full board would take far longer than a couple of seconds, so we stop recursion when `depth == 0`.

### Evaluation function (heuristics)
When `depth == 0` and the game has not ended yet, we estimate who is ahead with an **evaluation function** (positive = good for the maximising side, negative = bad):

- **Connect Four (`evaluate` and `evaluate_window` in `connect_four.py`):**
  - Centre column bonus: `+4` for each AI disc in column `3`, `-4` for each opponent disc.
  - Scans all 69 possible four-cell lines (`ALL_LINES`):
    - Mixed line (both colours present): `0` (neither player can make four there).
    - 4 in a row: `+10,000` / `-10,000`.
    - 3 AI discs + 1 empty: `+12`; 2 AI discs + 2 empty: `+3`.
    - 3 opponent discs + 1 empty: `-14` (weighted slightly more heavily than `+12` to encourage blocking!); 2 opponent discs + 2 empty: `-3`.
- **Draughts (`evaluate_board` in `draughts.py`):**
  - A **man** is worth `100 + advance * 4` (more points as it moves closer to crowning), plus `+12` if it is guarding its home back row.
  - A **king** is worth `180`.
  - Any piece in the central 4×4 area (`2 <= row <= 5 and 2 <= col <= 5`) gets `+10`.
- **Chess (`evaluate_board` in `chess_game.py`):**
  - Always scored from White's point of view (White maximises, Black minimises).
  - Sums material values from `PIECE_VALUES` (Pawn `100`, Knight `320`, Bishop `330`, Rook `500`, Queen `900`, King `0`) plus positional bonuses from the six 64-square `PIECE_TABLES` (e.g., knights rewarded near the centre, pawns rewarded for advancing, kings rewarded for castled safety; mirrored for White with `chess.square_mirror(square)`).

### Iterative Deepening
Instead of starting straight at the maximum depth (say depth 7) and risking running out of time before finishing even the first move, `choose_ai_move` in `draughts.py`, `connect_four.py`, and `chess_game.py` runs:
```text
depth = 1  -> save best_move
depth = 2  -> search previous best_move first -> save best_move
depth = 3  -> search previous best_move first -> save best_move
... up to max_depth (or until stop() fires)
```
This gives three huge benefits:
1. **Always has an answer on time:** If the time limit runs out mid-way through depth 6, `SearchStopped` is caught and we safely return the `best_move` from the completed depth 5 (and we also keep a legal fallback move before depth 1 even begins).
2. **Faster alpha-beta pruning:** Trying the previous depth's best move first usually creates a very strong `alpha` immediately, pruning huge parts of the deeper tree.
3. **Early exit on forced wins:** If a forced win or checkmate is found (`iter_best_score >= WIN_SCORE` in `draughts.py`, `score >= WIN_SCORE` in `connect_four.py`, or `abs(best_score) >= MATE_SCORE - 100` in `chess_game.py`), iterative deepening stops immediately without wasting time.

### Exact AI Settings Across All Six Games

| Game | Easy Depth / Behaviour | Hard Depth | Time Limit |
|---|---|---|---|
| **Tic Tac Toe** (`tictactoe.py`) | `easy_move`: 50% random legal move (`random.random() < 0.5`), else full `best_move` | Full game tree (`best_move` + `minimax`) | `2.0` s (`AI_PAUSE_DURATION = 0.45` s visual pause) |
| **Draughts** (`draughts.py`) | `EASY_DEPTH = 2` | `HARD_DEPTH = 7` | `AI_TIME_LIMIT = 2.0` s (both) |
| **Chess** (`chess_game.py`) | `AI_DEPTH_EASY = 2` + random pick among non-mate moves within `65` centipawns of best | `AI_DEPTH_HARD = 4` | `AI_TIME_EASY = 1.5` s, `AI_TIME_HARD = 3.0` s |
| **Connect Four** (`connect_four.py`) | `EASY_DEPTH = 2` + `EASY_RANDOM_CHANCE = 0.25` (25% random legal column) | `HARD_DEPTH = 7` | `EASY_TIME_LIMIT = 1.0` s, `HARD_TIME_LIMIT = 2.0` s |
| **Rock Paper Scissors** (`rps.py`) | No difficulty (`HAS_DIFFICULTY = False`); history predictor + `AI_RANDOM_CHANCE = 0.15` | Same | Instant (no background thread needed) |
| **Snakes and Ladders** (`snakes_ladders.py`) | No difficulty (`HAS_DIFFICULTY = False`); pure dice luck | Same | Auto-rolls after `AI_ROLL_DELAY = 0.55` s |

---

## 6. Background Thread, Board Copy, Time Limit, and Cancelling

All minimax AIs run through `AIWorker` in `common.py`.

### Why run the AI in a background thread?
Pygame's main loop (`App.run`) draws 60 frames per second on the **main thread**. If a 2-second or 3-second search ran on the main thread, the entire window would freeze: animations would stop, `"Thinking..."` would not update, and clicking **Restart**, **Mute**, or **Back to Menu** would do nothing until the search finished. Running the search in a `threading.Thread(..., daemon=True)` keeps the UI smooth and responsive.

### Why search on a copy of the board?
During minimax, the AI plays and undoes thousands of hypothetical moves (mutating the board list in `tictactoe.py` and `connect_four.py`, creating boards from `work_board` in `draughts.py`, or calling `board.push()` / `board.pop()` in `chess_game.py`). If the AI thread touched the live `self.board` while the main thread was drawing it, pieces would flicker or crash the renderer. Therefore every game hands `AIWorker.start` an independent copy:
- `tictactoe.py`: `list(self.board)` (and `best_move` also makes `list(board)`)
- `draughts.py`: `copy_board(self.board)`
- `connect_four.py`: `copy_board(self.board)`
- `chess_game.py`: `self.board.copy()`

### How time limits and cancelling work (`AIWorker`, `_AIJob`, `SearchStopped`)
1. **`start(search, *args, time_limit=1.0)`:**
   - Computes `deadline = time.monotonic() + time_limit`. Using `time.monotonic()` instead of wall-clock time means a system clock change can never confuse the timeout.
   - Creates a brand-new `_AIJob(deadline)` object and marks any previous `self._job` as `cancelled = True` while holding `self._lock`.
   - Creates a `stop()` function:
     ```python
     def stop():
         return job.cancelled or time.monotonic() >= job.deadline
     ```
   - Starts a daemon thread running `search(*args, stop)`.
2. **Inside the AI search:**
   - Every recursive node checks `if stop is not None and stop(): raise common.SearchStopped()`.
   - Raising `SearchStopped` jumps straight out of deep recursion back into `choose_ai_move` (or `best_move`), which catches it and returns the best move from the last completed depth.
3. **Collecting the move (`poll()`):**
   - Called every frame in `update_game(dt)`.
   - While the thread is still working, `poll()` returns `None` immediately (never blocks).
   - Once `job.done` is `True`, `poll()` clears `self._job = None` (so `self.ai.busy` becomes `False`) and returns `job.result` **once**.
   - If the search crashed with an unexpected exception, the worker stores `job.error = exc` and `poll()` **re-raises** it on the main thread so bugs are never silently hidden.
4. **Cancelling immediately (`cancel()`):**
   - Called automatically by `BaseGame.restart()`, `BaseGame.finish()`, and `BaseGame.close()`.
   - Acquires `self._lock`, sets `self._job.cancelled = True`, and sets `self._job = None` right away without waiting for the worker thread to exit.
   - Because each search has its own `_AIJob` object, if an old cancelled thread finishes a moment later, it sees `job.cancelled` is `True` and throws its result away — it can never leak into a new round.
   - Setting `daemon=True` ensures a background thread can never keep Python stuck open when the user closes the window.

---

## 7. How Rock Paper Scissors Predicts Without Cheating (`rps.py`)

### Proof that the AI does not cheat
A classic student mistake in Rock Paper Scissors is reading the player's click first and *then* calling the AI. Even unintentionally, that makes it look like the AI could peek at the player's choice.

In `rps.py`:
1. At the start of every round, `_start_subround()` calls `_prepare_ai_choice()`, which runs `choose_ai_move(self.player_history)` and saves the answer in **`self.committed_ai_choice`** — **before** the player has clicked anything.
2. During the `"choosing"` phase, the arena already shows a green **`Ready`** badge for the Computer and `"Click a hand card below (Computer has locked in)"`.
3. When the player clicks a hand card in `handle_board_event`, the code only locks in `self.p1_choice = choice` and `self.p2_choice = self.committed_ai_choice`. It does **not** call `choose_ai_move` again.
4. `self.player_history.append(self.p1_choice)` happens later in `_resolve_round()`, so the AI only ever sees **past** moves.

### How the predictor works (`predict_player_move` & `choose_ai_move`)
Humans are bad at being truly random and often repeat transitions (for example, playing Paper right after Rock). `predict_player_move(history)` uses a simple three-level fallback:
1. **Last-move transition pattern (1-step Markov check):** If `len(history) >= 2`, take `last_move = history[-1]` and count what the player played immediately after `last_move` earlier in `history`. Pick the highest-count follow-up (breaking ties randomly).
2. **Overall most frequent move:** If `last_move` has never been followed by another move yet, count all moves in `history` and predict the player's overall favourite.
3. **No history yet (Round 1):** Pick uniformly at random from `CHOICES`.

Then `choose_ai_move(history)`:
- Plays `COUNTER_MOVE[predicted]` (the move that beats the prediction) **85%** of the time.
- Plays a random choice **15%** of the time (`AI_RANDOM_CHANCE = 0.15`) so a clever player cannot easily trap a 100% deterministic bot.

### Fair 2-player mode
In 2-player mode, Player 1 uses `A/S/D` (`P1_KEYS`) and Player 2 uses `J/K/L` (`P2_KEYS`). Until both players have pressed a key, the screen only shows `"Ready"` vs `"Choosing..."`, the key legend never highlights which key was pressed, and every key press plays the exact same `"click"` sound. Once both lock in, both fists shake (`SHAKE_DURATION = 0.75` s) and reveal together (`REVEAL_DURATION = 1.10` s).

---

## 8. How the Sounds Are Generated (`sounds.py`)

Instead of shipping external `.wav` or `.mp3` files (which can go missing or bloat the repo), `sounds.py` generates digital audio waveforms in pure Python using only `math` and `array`:

1. **Opening the mixer (`init()`):**
   - Calls `pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)` — 22,050 samples per second, signed 16-bit audio, mono.
   - Wrapped in `try ... except (pygame.error, RuntimeError, OSError, ValueError)` so computers without a sound card (or headless test environments) simply set `_ready = False` and keep running silently.
2. **Synthesizing waveforms (`_make_tone` and `_wave_sample`):**
   - For a tone of `duration` seconds, we loop over `int(sample_rate * duration)` samples.
   - At each sample, `freq` moves linearly from `start_freq` to `end_freq` (creating pitch slides, like a falling thump or rising chirp).
   - We accumulate `phase += 2.0 * math.pi * freq / sample_rate` so the frequency glide stays smooth without phase jumps.
   - Amplitude fades over the note with exponential decay `volume * math.exp(-decay * progress)`.
   - `_wave_sample(phase, kind)` supports three wave shapes:
     - `"sine"`: `math.sin(phase)` — pure, smooth tone.
     - `"triangle"`: `(2.0 / math.pi) * math.asin(math.sin(phase))` — warm, wooden sound.
     - `"soft_square"`: `math.tanh(2.5 * math.sin(phase))` — punchier retro sound.
3. **Preventing speaker pops (`_apply_fade`):**
   - Multiplies the first and last `6` milliseconds (`fade_sec=0.006`) by a linear ramp from `0` to `1` (and `1` to `0`) so the waveform always starts and ends cleanly at zero.
4. **Combining tones and gaps (`_build_all_sounds` & `_make_silence`):**
   - `click`: short high sine tap (920 -> 760 Hz, 45 ms).
   - `move`: soft falling triangle thump (330 -> 180 Hz, 85 ms).
   - `capture`: two-part punchy drop (`soft_square` + `triangle`).
   - `dice`: four short triangle taps (520, 740, 460, 680 Hz) separated by 16 ms silences.
   - `win`: rising C major arpeggio (C5 - E5 - G5 - C6).
   - `lose`: gentle falling notes (E4 - Eb4 - D4 - B3).
   - `draw`: calm two-note chime (G4 then E4).
5. **Converting to pygame audio (`_samples_to_sound`):**
   - Clamps each float to `[-1.0, 1.0]`, converts it to a signed 16-bit integer (`int(clamped * 32767)`), appends it to `array.array("h")` (once per channel), and constructs `pygame.mixer.Sound(buffer=buf)`.
6. **Safe playback (`play`, `toggle_mute`, `is_muted`):**
   - `play(name)` checks `if _muted or not _ready: return`, so calling `sounds.play(...)` before `init()` or when muted is always safe.

---

## 9. Why Chess Uses a Library and Why the File Is Called `chess_game.py`

### Why we use `python-chess` (`import chess`)
Chess has a huge set of subtle rules and edge cases:
- **Pins and checks:** a piece cannot move if it leaves its own king in check; double checks can only be answered by moving the king.
- **Castling:** king and rook must never have moved, squares between must be empty, king cannot be in check, and king cannot pass through or land on an attacked square.
- **En passant:** only legal on the very next turn after a two-square pawn advance, and can even be illegal if removing both pawns exposes your king to a horizontal rook/queen pin!
- **Pawn promotion:** choosing Queen, Rook, Bishop, or Knight on the 8th/1st rank.
- **All draw rules:** stalemate, insufficient material (e.g., King vs King+Bishop), threefold/fivefold repetition, and the 50-move/75-move rule.

Using `chess.Board()` from `python-chess` guarantees 100% accurate rules, fast `board.push(move)` / `board.pop()` for our minimax search, SAN move formatting (`board.san(move)`), and draw/checkmate detection (`board.outcome(claim_draw=True)`). Notice we still wrote the **AI** (`evaluate_board`, `PIECE_TABLES`, `order_moves`, `alpha_beta`, `choose_ai_move`) and all **shape-only graphics** (`draw_piece`) ourselves.

### Why the file is called `chess_game.py` (and NOT `chess.py`)
When Python runs `import chess`, it searches the **current project folder first**, before checking installed packages in `.venv\Lib\site-packages`.

If our file were named `chess.py`, then `import chess` inside it (or in `main.py` or tests) would import **our own file** instead of the `python-chess` library! This bug is called **module shadowing** and immediately causes errors like `AttributeError: module 'chess' has no attribute 'Board'`. Naming our file `chess_game.py` completely prevents shadowing.

---

## 10. Likely Viva Questions & Short Plain-English Answers

1. **Q: How is the project structured so you don't repeat UI code across all six games?**
   **A:** All shared UI (header, turn card, scoreboard, Restart/Mute/Menu buttons, winner overlay, and `AIWorker`) lives in `BaseGame` inside `common.py`. Each game inherits from `BaseGame` and only writes four game-specific methods: `new_round`, `handle_board_event`, `update_game`, and `draw_board`.

2. **Q: Why is every game file split into Part 1 (rules/AI) and Part 2 (`Game` class)?**
   **A:** Keeping the rules and AI as plain Python functions with no pygame drawing makes the logic much easier to read, debug, and unit-test directly without creating a screen or clicking pixels.

3. **Q: Why does `main.py` use `importlib.import_module` instead of importing all six games at the top?**
   **A:** Loading a game only when the user clicks its card keeps startup fast, avoids circular imports, and lets `main.py` show a friendly `"not available yet"` message if a game module is missing.

4. **Q: What is `dt` in `update(dt)` and why is it capped at `0.05` seconds?**
   **A:** `dt` is the elapsed time in seconds since the previous frame. Multiplying animation speeds and timers by `dt` makes animations run at the same real-world speed regardless of frame rate. Capping `dt` at `0.05` seconds prevents a temporary freeze or window drag from making pieces teleport across the screen.

5. **Q: How does `Tween` in `common.py` make animations look smooth instead of robotic?**
   **A:** Instead of moving at a flat constant speed, `Tween.value` applies a cubic ease-out curve `t = 1.0 - (1.0 - raw_t) ** 3`, so pieces start moving briskly and gently slow down as they settle on the target square.

6. **Q: How do you test pygame code automatically without opening a window?**
   **A:** Each test sets `SDL_VIDEODRIVER=dummy` and `SDL_AUDIODRIVER=dummy` before importing `pygame`, draws onto an off-screen `pygame.Surface`, and sends synthetic `MOUSEBUTTONDOWN` / `KEYDOWN` events using `event.pos` and `event.key`.

7. **Q: Why do all games check `event.pos` instead of asking for the mouse position on a click?**
   **A:** `event.pos` stores the exact point where the click happened (`App.handle_event` has already turned it into design units) and can be set directly by unit tests without moving the real OS cursor. (`view.mouse()` is only used for visual hover highlighting while drawing.)

8. **Q: Why does `common.py` cache fonts in `_font_cache`?**
   **A:** Loading a system font from disk every frame (60 times a second) would waste CPU and slow the game down. `get_font(size, bold)` creates each `(size, bold)` font once and reuses it from `_font_cache`.

9. **Q: Explain Minimax in one sentence.**
   **A:** Minimax looks ahead through alternating turns, assuming the AI picks the move with the highest score (MAX) and the opponent always replies with the move giving the AI the lowest score (MIN).

10. **Q: Does alpha-beta pruning ever change the move Minimax chooses?**
    **A:** No. It only skips branches that mathematically cannot affect the final decision (`beta <= alpha`), so it returns the exact same score and move as plain minimax, just much faster. `tests/test_chess_game.py` even checks `alpha_beta` against `plain_minimax` to prove this.

11. **Q: Why does Tic Tac Toe Hard AI never lose, and why does it score wins as `10 - depth`?**
    **A:** Tic Tac Toe has a small game tree, so `minimax` searches all the way to the end of the game. Scoring wins as `10 - depth` (and losses as `depth - 10`) makes the AI prefer winning as quickly as possible and delaying any loss as long as possible.

12. **Q: Why do Draughts, Chess, and Connect Four use a depth limit and an evaluation function while Tic Tac Toe does not?**
    **A:** Their game trees are far too huge to search to the end in 2–3 seconds. Stopping at `depth == 0` and calling an evaluation function estimates who is ahead using material and board position (like centre control, kings, 3-in-a-row windows, and piece-square tables).

13. **Q: What is iterative deepening and why do you use it instead of searching straight to max depth?**
    **A:** Iterative deepening searches depth 1, then 2, then 3, up to `max_depth`. If the time limit runs out during a deeper search, we still have the completed best move from the previous depth — and trying that move first at the next depth makes alpha-beta cut off way more branches.

14. **Q: Why does `AIWorker` run in a background thread, and why is it marked `daemon=True`?**
    **A:** Running the search off the main thread keeps the 60 FPS UI and Restart/Menu buttons responsive while the AI thinks. Marking it `daemon=True` ensures the background thread never prevents the Python process from exiting when the window is closed.

15. **Q: Why must the AI always search on a copy of the board?**
    **A:** The search pushes and undoes thousands of hypothetical moves. Searching on a copy (`list(board)`, `copy_board(board)`, `board.copy()`) guarantees the main thread never renders a half-mutated board from the AI's lookahead.

16. **Q: What happens if the user clicks Restart while the Computer is still thinking?**
    **A:** `BaseGame.restart()` calls `self.ai.cancel()`, which marks the current `_AIJob` as `cancelled = True` and clears `self._job` immediately. The worker thread's `stop()` returns `True`, raises `SearchStopped`, and even if it finishes a moment later, its result is discarded because that `_AIJob` is marked cancelled.

17. **Q: Why does `AIWorker` use `time.monotonic()` instead of `time.time()`?**
    **A:** `time.monotonic()` only ever moves forward, so a Windows clock sync or daylight-saving adjustment can never cause a search to time out early or hang forever.

18. **Q: How do you guarantee Rock Paper Scissors AI does not cheat?**
    **A:** `_start_subround()` computes and locks `self.committed_ai_choice` using only `self.player_history` (past rounds) **before** the player clicks anything. When the player clicks, the game simply uses the already-locked `self.committed_ai_choice`.

19. **Q: Why does `rps.py` override `draw_turn_card` from `common.py`?**
    **A:** Most games are turn-based, so `BaseGame.draw_turn_card` shows `"CURRENT TURN"` for one player. In 2-player Rock Paper Scissors both players press keys simultaneously, so `rps.py` overrides `draw_turn_card` to display `"SIMULTANEOUS / Both Players"` instead.

20. **Q: How does `sounds.py` create sounds without any `.wav` or `.mp3` files, and why does it apply a fade?**
    **A:** It computes sine, triangle, and soft-square wave samples with `math`, packs them into a signed 16-bit `array.array("h")`, and passes the buffer to `pygame.mixer.Sound`. `_apply_fade` ramps the first and last 6 ms to zero so the speaker does not make a sharp click/pop.

21. **Q: Why is the chess file named `chess_game.py` instead of `chess.py`?**
    **A:** Because Python searches the project folder before `site-packages`. Naming the file `chess.py` would shadow the installed `python-chess` package so `import chess` would import our own file instead of the library.

22. **Q: In `chess_game.py`, why does `check_game_outcome` double-check `is_fifty_moves()` and `is_repetition(3)` after calling `board.outcome(claim_draw=True)`?**
    **A:** In `python-chess`, `outcome(claim_draw=True)` also triggers when a draw could be claimed on a *possible next move*. Checking `board.is_fifty_moves()` and `board.is_repetition(3)` ensures the game only ends as a draw once the rule is actually reached on the current board.

23. **Q: How does `draughts.py` enforce forced captures, multi-jumps, and the 40-move draw rule?**
    **A:** `get_legal_moves` collects captures and simple moves separately and returns *only* captures if any exist. `_find_captures_from` recursively builds complete multi-jump paths (stopping immediately if a man reaches its crowning row). `Game` tracks `position_counts` for threefold repetition and increments `no_progress_plies` whenever a king makes a non-capturing move, declaring a draw at `DRAW_PLY_LIMIT = 80` (40 moves each).

24. **Q: How does Connect Four make discs visually fall *behind* the blue board frame?**
    **A:** `_build_board_front` pre-renders a blue `pygame.Surface` with `SRCALPHA` and punches 42 transparent circular holes `(0, 0, 0, 0)`. In `draw_board`, we draw the recessed dark background first, then the settled and falling discs, and finally blit `self.board_front` **on top** so discs appear inside the slots.

25. **Q: How does `snakes_ladders.py` handle zigzag numbering and the exact-roll rule?**
    **A:** `square_to_grid(square)` computes `row_from_bottom = (square - 1) // 10` and `offset = (square - 1) % 10`; even rows go left-to-right (`col = offset`) and odd rows go right-to-left (`col = 9 - offset`). In `move_result(position, roll)`, if `position + roll > 100`, it returns `(position, position)` so the token stays put until an exact roll lands on 100.

---

## 11. Sharp Full Screen (`view.py`)

**The old problem.** `pygame.SCALED` drew one small 1280 x 720 picture and stretched it over the whole screen, so text and edges looked soft.

**The fix.** Nothing finished is stretched any more. The program draws straight onto the real pixels of the monitor:

1. **Real pixels.** `_use_real_pixels()` in `main.py` tells Windows the program is DPI aware *before* the window opens. Otherwise Windows itself would enlarge the window.
2. **Borderless full screen.** `_create_window()` opens a window without a border at the monitor's own size. **F11** switches to a normal resizable window and back.
3. **One scale.** `scale = min(width / 1280, height / 720)`. On a 1920 x 1080 screen it is 1.5.
4. **Two kinds of numbers.** Rules, clicks and animations always use 1280 x 720 **design units**. Only the drawing code turns them into **pixels**: `view.u(length)`, `view.at(point)`, `view.rect(rectangle)`. `view.to_design(position)` turns a mouse position back.
5. **Letters and pictures at their final size.** `get_font(15)` loads a 22-pixel font at scale 1.5. Boards, pieces and artwork are drawn big enough for the screen and kept in a cache. The caches are rebuilt when the window size changes.
6. **Other screen shapes.** The background fills the whole window and the 1280 x 720 area (`view.frame`) sits in the centre, so there are no black bars.

**Q: Why does pressing F11 not disturb a game?**
**A:** The game never knows the window size. Its board, clicks and moving pieces are stored in design units; only the scale used for drawing changes.

**Q: Why does `view.rect` round the edges and not the width?**
**A:** Two neighbouring squares share an edge. Rounding that edge gives both the same pixel, so there is never a gap or an overlap.

**Q: How do you leave the program without a title bar?**
**A:** Press **Esc** twice in the lobby. The first press only shows a reminder, so one accidental press cannot close it.
