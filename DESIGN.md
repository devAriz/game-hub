# Game Hub: Redesign Contract

The approved redesign of the pygame app. PLAN.md still applies for rules, AI and code style; where the two differ on looks, this file wins. The original is kept in `baseline/` (never edit it).

## 1. Fixed decisions

- Still Python + pygame-ce 2.5.5 + chess. No new packages, no numpy, no image, font or sound files. All artwork is drawn in code.
- Left out because this is a desktop app: browser, WebGL, mobile. "3D" means shaded drawing (light from the top left, soft shadow to the bottom right), pre-rendered once and cached.
- **Game rules and AI do not change.** In each game file everything above the drawing/`Game` part stays exactly as it is, and existing tests keep passing without being weakened.
- Readers are first-semester students: short functions, plain names, useful comments.

## 2. Look

Premium, calm, tactile: like well-made physical game pieces on a dark table. Large quiet areas, one strong accent per screen.
Avoid: neon outlines around everything, glow on text, glass panels, identical cards with a small icon, animation without a reason.

Midnight palette: BG `#080B14`, SURFACE `#151C2E`, SURFACE_LIGHT `#1F2940`, BORDER `#2B3754`, TEXT `#F1F5F9`, MUTED `#9AA8C0`, cyan `#00D9FF`, violet `#8957FF`, magenta `#FF408D`.
P1_COLOUR = cyan, P2_COLOUR = magenta, ACCENT = violet. Text must reach a contrast of 4.5:1 on its background.
Second theme "High contrast": near-black background, brighter text and borders, for accessibility.

Spacing steps 8, 16, 24, 32. Corner radius 10 (buttons), 16 (cards). Text never smaller than 14 px.
Display font for headings: Bahnschrift, then fallbacks. Interface font: Segoe UI, then fallbacks.

| module | accent | category | tagline |
|---|---|---|---|
| tictactoe | `#00D9FF` | Quick play | Three in a row. No mercy on Hard. |
| draughts | `#FF6B4A` | Strategy | Forced captures. Long jumps. |
| chess_game | `#E8C46A` | Strategy | The full game, every rule. |
| rps | `#FF408D` | Quick play | Best of five. Read your rival. |
| connect_four | `#4F7DFF` | Strategy | Drop, block, connect. |
| snakes_ladders | `#3DDC97` | Luck | Climb fast. Mind the snakes. |

## 3. Layout (logical size 1280 x 720)

- `WIDTH, HEIGHT = 1280, 720` are design units, not pixels. The window opens borderless at the monitor's own size (F11: resizable window); see section 8.
- Unchanged: `BOARD_AREA = (40, 90, 600, 600)`, `PANEL = (670, 90, 290, 600)`. New: `INFO = pygame.Rect(980, 90, 260, 600)`.
- Lobby, all visible without scrolling: top bar (logo; theme, motion and sound controls), featured game on the left, 3 x 2 library of cards on the right, recently played below the featured game.

## 4. Files and owners

| file | content | task |
|---|---|---|
| `theme.py`, `settings.py`, `common.py` | palettes, fonts, saved settings, Button, focus, BaseGame | 1 |
| `effects.py`, `motion.py` | shaded drawing helpers; animations | 4 |
| `art.py`, `lobby.py`, `main.py` | artwork, lobby and setup screens, App | 2 |
| `tictactoe.py`, `connect_four.py`, `snakes_ladders.py` | drawing part only | 3a |
| `draughts.py`, `chess_game.py`, `rps.py` | drawing part only | 3b |
| `tests/test_redesign.py` | regression, keyboard, performance | 5 |

Edit only your own files and their own tests. Report needed changes elsewhere instead of making them.

## 5. Interfaces

**theme.py**: `PALETTES = {"midnight": {...}, "contrast": {...}}` with every colour constant common.py has now (same names); `THEME_NAMES`; `GAME_INFO[module] = {"accent", "category", "tagline", "how_to"}` where `how_to` is a list of 3 to 5 short instructions that match the real rules in PLAN.md section 6; `game_info(module_name)`.

**settings.py**: one small JSON file `settings.json` beside the code: `theme`, `reduced_motion`, `muted`, `recent` (module names, newest first, at most 3). `load()`, `save()`, `get(name)`, `set(name, value)`, `add_recent(module)`. A missing, broken or read-only file never raises an error. `settings.PATH` can be changed by tests, and every test must use a temporary file.

**common.py** keeps every name it has today, plus:
- `set_theme(name)` copies the palette into the module's constants. So always read colours as `common.BG` while drawing; never store them at import time or in default arguments.
- `draw_text(..., display=False)`: `display=True` uses the heading font.
- `Button(..., accent=None, kind="secondary")` with kinds `primary`, `secondary`, `ghost`. States: normal, hover, pressed, focused (a clearly visible 3 px ring). `button.focused`.
- `FocusGroup(buttons)`: Tab / Shift+Tab and arrow keys move the focus to the nearest button in that direction; Enter or Space activates. `handle_event(event)` returns the activated button or None. The ring shows only after a keyboard key was used, and hides on a mouse click.
- `BaseGame`: new column `INFO` with "How to play" and the keyboard help; result shown in the winner card; accent from `theme.game_info(self.__class__.__module__)`.
- Keyboard play: a game may define `keyboard_targets()`, returning a list of rows, each a list of (x, y) screen points that can be clicked now. Arrow keys move a visible cursor between them, Enter or Space sends a normal left click at that point to `handle_board_event`. Tab moves between the board and the panel buttons. Shortcuts: `R` restart, `M` mute, `Esc` back to menu.
- `BaseGame.celebrate()` is called once by `finish()`: confetti for a human win or a 2-player win, a soft pulse for a draw, a gentle dim for a loss.

**effects.py** (no game knowledge, results cached, colours passed in):
`lighter(colour, amount)`, `darker(colour, amount)`, `mix(a, b, t)`,
`vertical_gradient(size, top, bottom, radius=0)` -> Surface,
`soft_shadow(size, radius, blur=16, alpha=120)` -> Surface,
`draw_card(surface, rect, colour, radius=16, elevation=1)` (shadow, gentle gradient, thin top highlight),
`disc(radius, colour, rings=True)` -> Surface of a shaded, dimensional game piece,
`ball(radius, colour)` -> Surface, `glow(radius, colour, alpha=90)` -> Surface,
`rounded_line(surface, colour, start, end, width)` anti-aliased with round ends.

**motion.py**: `set_reduced(value)`, `is_reduced()`;
`ease_out(t)`, `ease_in_out(t)`;
`Entrance(count, delay=0.05, duration=0.35)` with `update(dt)`, `progress(index)` 0..1, `done`;
`Hover(speed=10)` with `update(dt, active)`, `value` 0..1;
`Transition(duration=0.22)` with `start(on_middle)`, `update(dt)`, `draw(surface)`, `active` (a short fade; `on_middle` is called exactly once);
`Confetti(rect, colours)` with `update(dt)`, `draw(surface)`, `done`; `Pulse(center, colour)` with the same methods;
`Ambient(size)` with `update(dt)`, `draw(surface)`: a few large, very faint drifting lights.
With reduced motion on: progress is 1 at once, transitions call `on_middle` immediately, confetti and ambient drift do not move or appear. Input is never blocked for longer than a transition.

**main.py** keeps `App`, `GAMES`, `app.state` (`menu`, `setup`, `game`), `app.setup_step`, `app.game_buttons` as (title, module, button), `btn_2p`, `btn_ai`, `btn_easy`, `btn_hard`, `btn_back`, `mute_button`, `status_message`, `selected_module`.

## 6. Performance budget

60 FPS at 1280 x 720: average frame under 10 ms and no frame over 33 ms after the first second, in every screen. Create surfaces once, never per frame, except for small ones. First lobby frame within 1.5 s of starting.

## 7. Done means

All old and new tests pass, the rules part of every game is unchanged from `baseline/`, every screen was looked at, before/after screenshots exist, and VIVA_NOTES.md describes the new files.

## 8. Sharp drawing at every window size

Nothing finished is ever stretched. Code keeps **thinking** in 1280 x 720 design units; `view.py` turns them into real pixels at the moment of drawing. Layout constants, click areas and rules never change with the window.

- `view.scale = min(width / 1280, height / 720)`; `view.frame` is the centred design area. The background fills the whole window, so there are no bars.
- `view.u(length)`, `view.at(point)` (whole pixels), `view.pt(point)` (exact), `view.rect(rect)` (edges are rounded, so neighbours always touch).
- `App.handle_event` converts mouse events with `view.to_design`; hovering uses `view.mouse()`.
- `common.draw_text`, `effects.draw_card` and `Button` take design units. `effects` functions that return a picture (`disc`, `ball`, `glow`, `soft_shadow`, `vertical_gradient`) take pixels.
- Every cached picture is built at its final pixel size and rebuilt when the window size or theme changes. A game in progress is not touched.
- At exactly 1280 x 720 the scale is 1 and every screen looks as it did before.
