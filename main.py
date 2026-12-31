"""Entry point for Game Hub: window setup, settings, transitions, and main loop."""

import ctypes
import importlib
import os
import sys
import pygame
import art
import common
import effects
import lobby
import motion
import settings
import sounds
import theme
import view

# Table of (display title, module name) in display order.
GAMES = [
    ("Tic Tac Toe", "tictactoe"),
    ("Draughts", "draughts"),
    ("Chess", "chess_game"),
    ("Rock Paper Scissors", "rps"),
    ("Connect Four", "connect_four"),
    ("Snakes and Ladders", "snakes_ladders"),
]


WINDOW_SIZE = (1280, 720)
ICON_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gamehub.ico")   # also inside the exe
MIN_WINDOW = 300                 # ignore sizes too small to draw (such as a minimised window)


def _use_real_pixels():
    """Ask Windows for real pixels (DPI awareness). Must run before the window opens.

    Without this Windows draws the program small and enlarges it, which looks blurry.
    """
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))   # per monitor, v2
    except (AttributeError, OSError):
        ctypes.windll.user32.SetProcessDPIAware()                                 # older Windows


def _set_app_id():
    """Give the taskbar our own identity, so it shows our icon and not Python's."""
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("devAriz.GameHub")


def _set_window_icon():
    """Load gamehub.ico at the sizes Windows wants and use it for the window and taskbar."""
    window = pygame.display.get_wm_info().get("window")
    if sys.platform != "win32" or not window:       # the invisible test display has no window
        return
    user32 = ctypes.windll.user32
    user32.LoadImageW.restype = ctypes.c_void_p
    for kind, metric in ((0, 49), (1, 11)):         # small icon (title bar), big icon (taskbar)
        size = user32.GetSystemMetrics(metric)
        icon = user32.LoadImageW(None, ICON_PATH, 1, size, size, 0x10)     # 1 = icon, 0x10 = from a file
        if icon:
            user32.SendMessageW(ctypes.c_void_p(window), 0x80, kind, ctypes.c_void_p(icon))    # WM_SETICON


def _create_window(fullscreen=True):
    """Open a borderless window that fills the screen, or a normal resizable window."""
    if os.environ.get("SDL_VIDEODRIVER") == "dummy":
        fullscreen = False       # the invisible test display has no real screen to fill
    screen = None
    if fullscreen:
        try:
            screen = pygame.display.set_mode(pygame.display.get_desktop_sizes()[0], pygame.NOFRAME)
        except pygame.error:
            pass                 # fall back to a normal window
    if screen is None:
        screen = pygame.display.set_mode(WINDOW_SIZE, pygame.RESIZABLE)
    pygame.display.set_caption("Game Hub")
    _set_window_icon()
    return screen


class App:
    """Main application managing the lobby, setup screen, active game, and settings."""

    def __init__(self, screen=None):
        _use_real_pixels()
        _set_app_id()
        if not pygame.get_init():
            pygame.init()
        if not pygame.font.get_init():
            pygame.font.init()
        sounds.init()

        # Load and apply saved user preferences before building the UI.
        settings.load()
        common.set_theme(settings.get("theme"))
        motion.set_reduced(settings.get("reduced_motion"))
        sounds._muted = bool(settings.get("muted"))
        self._last_muted = sounds.is_muted()
        lobby.clear_ui_cache()

        # Tests may pass in their own drawing surface instead of a window.
        self.owns_window = screen is None
        self.fullscreen = self.owns_window
        self.screen = _create_window() if screen is None else screen
        view.set_size(self.screen.get_size())
        if self.owns_window:                    # show the background while the pictures are drawn
            self.screen.fill(common.BG)
            pygame.display.flip()

        self.running = True
        self.state = "menu"  # "menu", "setup", or "game"
        self.status_message = ""
        self._quit_timer = 0.0  # Esc pressed twice in the lobby closes the program

        # Currently chosen game on the setup screen.
        self.selected_title = ""
        self.selected_module = None
        self.selected_module_name = "tictactoe"
        self.has_difficulty = True
        self.setup_step = "mode"  # "mode" or "difficulty"

        # Active game instance when state == "game".
        self.game = None

        # Top-bar icon-and-label controls shared across menu and setup screens.
        self.theme_button = common.Button((806, 20, 128, 40), "Midnight", font_size=15)
        self.motion_button = common.Button((946, 20, 146, 40), "Motion: ON", font_size=15)
        self.mute_button = common.Button((1104, 20, 144, 40), "Sound: ON", font_size=15)
        self._topbar_buttons = [self.theme_button, self.motion_button, self.mute_button]

        # Setup screen buttons kept as direct attributes for tests and external callers.
        self.btn_2p = common.Button((626, 272, 482, 104), "2 Players", font_size=22)
        self.btn_ai = common.Button((626, 396, 482, 104), "vs AI", font_size=22)
        self.btn_easy = common.Button((626, 272, 482, 104), "Easy", font_size=22)
        self.btn_hard = common.Button((626, 396, 482, 104), "Hard", font_size=22)
        self.btn_back = common.Button((626, 540, 156, 48), "Back", font_size=17)

        # Build lobby and setup views and expose game_buttons on App.
        self.lobby = lobby.LobbyView(GAMES, self._topbar_buttons)
        self.lobby.refresh_recent(settings.get("recent"))
        self.game_buttons = self.lobby.game_buttons

        self.setup_view = lobby.SetupView(
            self.btn_2p,
            self.btn_ai,
            self.btn_easy,
            self.btn_hard,
            self.btn_back,
            self._topbar_buttons,
        )

        # Ambient background lights and short screen-fade transition.
        self.ambient = motion.Ambient(view.size)
        self.transition = motion.Transition(duration=0.22)
        self._transition_snapshot = None
        self._transition_stepped = False
        self._sync_topbar_labels()

    def _sync_topbar_labels(self):
        """Keep top-bar button labels aligned with current theme, motion, and sound."""
        theme_label = theme.THEME_NAMES.get(common.CURRENT_THEME, "Midnight")
        if common.CURRENT_THEME == "contrast":
            theme_label = "Contrast"
        self.theme_button.text = theme_label
        self.motion_button.text = "Motion: OFF" if motion.is_reduced() else "Motion: ON"
        self.mute_button.text = "Sound: OFF" if sounds.is_muted() else "Sound: ON"

    def _begin_transition(self):
        """Start a short fade transition while letting state change immediately.

        Snapshotting the outgoing frame lets real 60 FPS playback fade smoothly
        through motion.Transition while immediate state updates keep click-only
        tests (like tests/test_app.py) working without extra update() calls.
        """
        if motion.is_reduced():
            self._transition_snapshot = None
            self._transition_stepped = False
            self.transition.start(None)
            return

        self._transition_snapshot = self.screen.copy()
        self._transition_stepped = False

        def on_middle():
            self._transition_snapshot = None

        self.transition.start(on_middle)

    def _toggle_theme(self):
        """Switch between Midnight and High contrast themes and save."""
        next_theme = "contrast" if common.CURRENT_THEME == "midnight" else "midnight"
        common.set_theme(next_theme)
        settings.set("theme", next_theme)
        lobby.clear_ui_cache()
        self._sync_topbar_labels()

    def _toggle_motion(self):
        """Toggle reduced-motion mode and save."""
        next_reduced = not motion.is_reduced()
        motion.set_reduced(next_reduced)
        settings.set("reduced_motion", next_reduced)
        self._sync_topbar_labels()

    def _toggle_mute(self):
        """Toggle sound mute and save."""
        new_muted = sounds.toggle_mute()
        self._last_muted = new_muted
        settings.set("muted", new_muted)
        self._sync_topbar_labels()

    def _handle_topbar_action(self, button):
        """Run the action for one of the three top-bar control buttons."""
        if button is self.theme_button:
            self._toggle_theme()
            sounds.play("click")
        elif button is self.motion_button:
            self._toggle_motion()
            sounds.play("click")
        elif button is self.mute_button:
            self._toggle_mute()
            sounds.play("click")

    def toggle_fullscreen(self):
        """Switch between borderless full screen and a window. The game is not touched."""
        if not self.owns_window:
            return
        self.fullscreen = not self.fullscreen
        self.resize(_create_window(self.fullscreen))

    def resize(self, screen):
        """Use a new window surface: only the scale and the pictures change, never the game."""
        self.screen = screen
        if screen.get_size() == view.size or min(screen.get_size()) < MIN_WINDOW:
            return
        view.set_size(screen.get_size())
        effects.clear_cache()                     # pictures of the old size are no longer needed
        art.clear_cache()
        lobby.clear_ui_cache()
        self.ambient.resize(view.size)
        self._transition_snapshot = None          # the old picture has the old size

    def _open_setup(self, title, module_name):
        """Import the chosen game module and open its mode setup screen."""
        try:
            module = importlib.import_module(module_name)
        except ImportError:
            self.status_message = f"{title} is not available yet."
            return

        self._begin_transition()
        self.status_message = ""
        self._quit_timer = 0.0
        self.selected_module = module
        self.selected_module_name = module_name
        self.selected_title = getattr(module.Game, "TITLE", title)
        self.has_difficulty = bool(getattr(module.Game, "HAS_DIFFICULTY", True))
        self.setup_step = "mode"
        self.setup_view.sync_step("mode")
        self.state = "setup"

    def _start_game(self, mode, difficulty):
        """Create the game object, record it as recently played, and enter gameplay."""
        self._begin_transition()
        self.game = self.selected_module.Game(mode, difficulty)
        self.state = "game"
        recent = settings.add_recent(self.selected_module_name)
        self.lobby.refresh_recent(recent)

    def _leave_game(self):
        """Close the active game safely and return to the lobby."""
        self._begin_transition()
        if self.game is not None:
            self.game.close()
            self.game = None
        self.state = "menu"
        self.lobby.refresh_recent(settings.get("recent"))
        self.lobby.restart_entrance()

    def _return_to_menu(self):
        """Leave the setup screen back to the lobby."""
        self._begin_transition()
        self.state = "menu"
        self.lobby.restart_entrance()

    def close(self):
        """Clean up the active game when the window closes."""
        if self.game is not None:
            self.game.close()
            self.game = None

    def handle_event(self, event):
        """Process one pygame event for the current screen."""
        if event.type == pygame.VIDEORESIZE and self.owns_window:
            self.resize(pygame.display.get_surface())
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            self.toggle_fullscreen()
            return
        if hasattr(event, "pos"):       # from here on every position is in design units
            event = pygame.event.Event(event.type, {**event.dict, "pos": view.to_design(event.pos)})

        if event.type == pygame.QUIT:
            self.close()
            self.running = False
            return

        if self.state == "game":
            self.game.handle_event(event)
            # Persist mute if toggled from inside the game panel or via M key.
            if sounds.is_muted() != self._last_muted:
                self._last_muted = sounds.is_muted()
                settings.set("muted", self._last_muted)
            if self.game.want_menu:
                self._leave_game()
            return

        if self.state == "menu":
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                if self._quit_timer > 0:
                    self.running = False
                self._quit_timer = 2.5
                self.status_message = "Press Esc again to close Game Hub"
                return
            action = self.lobby.handle_event(event)
            if action is None:
                return
            kind, target = action
            if kind == "topbar":
                self._handle_topbar_action(target)
            elif kind == "open":
                sounds.play("click")
                title = self.lobby.title_by_mod.get(target, target)
                self._open_setup(title, target)
            return

        if self.state == "setup":
            action = self.setup_view.handle_event(event, self.setup_step)
            if action is None:
                return
            kind, target = action
            if kind == "topbar":
                self._handle_topbar_action(target)
            elif kind == "2p":
                sounds.play("click")
                self._start_game(common.MODE_2P, common.EASY)
            elif kind == "ai":
                sounds.play("click")
                if self.has_difficulty:
                    self.setup_step = "difficulty"
                    self.setup_view.sync_step("difficulty")
                else:
                    self._start_game(common.MODE_AI, common.EASY)
            elif kind == "easy":
                sounds.play("click")
                self._start_game(common.MODE_AI, common.EASY)
            elif kind == "hard":
                sounds.play("click")
                self._start_game(common.MODE_AI, common.HARD)
            elif kind == "back":
                sounds.play("click")
                if self.setup_step == "difficulty":
                    self.setup_step = "mode"
                    self.setup_view.sync_step("mode")
                else:
                    self._return_to_menu()

    def update(self, dt):
        """Update transitions, ambient lights, lobby/setup motion, or active game."""
        dt = min(max(0.0, dt), 0.05)

        if self.transition.active:
            self._transition_stepped = True
            self.transition.update(dt)

        if self.state == "game" and self.game is not None:
            self.game.update(dt)
            if self.game.want_menu:
                self._leave_game()
            return

        if self._quit_timer > 0:
            self._quit_timer -= dt
            if self._quit_timer <= 0:
                self.status_message = ""
        self.ambient.update(dt)
        mouse_pos = view.mouse()
        if self.state == "menu":
            self.lobby.update(dt, mouse_pos)
        elif self.state == "setup":
            self.setup_view.update(dt, mouse_pos, self.setup_step)

    def draw(self):
        """Draw the current screen and any active transition fade onto self.screen."""
        self._sync_topbar_labels()

        # During the fade-out half of a real transition, show the outgoing snapshot.
        if self.transition.active and self._transition_stepped and self._transition_snapshot is not None:
            self.screen.blit(self._transition_snapshot, (0, 0))
            self.transition.draw(self.screen)
            return

        # The background fills the whole window; everything else goes in the centred stage.
        in_game = self.state == "game" and self.game is not None
        if not in_game or view.frame.size != view.size:     # a game covers the whole stage itself
            self.screen.fill(common.BG)
        stage = self.screen.subsurface(view.frame)
        if in_game:
            self.game.draw(stage)
        else:
            self.ambient.draw(self.screen)
            mouse_pos = view.mouse()
            lobby.draw_top_bar(
                stage,
                self.theme_button,
                self.motion_button,
                self.mute_button,
                mouse_pos,
            )
            if self.state == "menu":
                self.lobby.draw(stage, mouse_pos, status_message=self.status_message)
            elif self.state == "setup":
                self.setup_view.draw(
                    stage,
                    self.selected_title,
                    self.selected_module_name,
                    self.setup_step,
                    self.has_difficulty,
                    mouse_pos,
                )

        if self.transition.active and self._transition_stepped:
            self.transition.draw(self.screen)

    def run(self):
        """Run the main event, update, and render loop."""
        clock = pygame.time.Clock()
        try:
            while self.running:
                dt = min(clock.tick(common.FPS) / 1000.0, 0.05)
                for event in pygame.event.get():
                    self.handle_event(event)
                if not self.running:
                    break
                self.update(dt)
                self.draw()
                pygame.display.flip()
        finally:
            self.close()
            pygame.quit()


if __name__ == "__main__":
    app = App()
    app.run()
