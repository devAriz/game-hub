"""Visual themes, typography settings, and per-game metadata for Game Hub."""

# Font family stacks used as cross-platform fallbacks when system font files are looked up.
DISPLAY_FONTS = "segoeui,bahnschrift,arial,dejavusans"
UI_FONTS = "segoeui,arial,dejavusans"

# Preferred native TTF files (checked in the Windows Fonts folder first) so we never
# fall back to Segoe UI Light or trigger SDL_ttf synthetic faux bold.
DISPLAY_BOLD_FONT_FILES = ("segoeuib.ttf", "seguisb.ttf", "bahnschrift.ttf", "arialbd.ttf")
DISPLAY_FONT_FILES = ("seguisb.ttf", "bahnschrift.ttf", "segoeui.ttf", "arial.ttf")
UI_BOLD_FONT_FILES = ("seguisb.ttf", "segoeuib.ttf", "arialbd.ttf")
UI_FONT_FILES = ("segoeui.ttf", "arial.ttf")

# Design system spacing and corner-radius steps.
SPACE_XS = 8
SPACE_SM = 16
SPACE_MD = 24
SPACE_LG = 32
RADIUS_BUTTON = 10
RADIUS_CARD = 16
MIN_TEXT_SIZE = 14

# Ordered human-readable labels for each available theme key.
THEME_NAMES = {
    "midnight": "Midnight",
    "contrast": "High contrast",
}

# Midnight palette: calm dark tabletop with cyan, magenta, and violet accents.
_MIDNIGHT_P1 = (0, 217, 255)      # #00D9FF
_MIDNIGHT_P2 = (255, 64, 141)     # #FF408D

_MIDNIGHT = {
    "BG": (8, 11, 20),                # #080B14
    "SURFACE": (21, 28, 46),          # #151C2E
    "SURFACE_LIGHT": (31, 41, 64),    # #1F2940
    "BORDER": (43, 55, 84),           # #2B3754
    "TEXT": (241, 245, 249),          # #F1F5F9
    "MUTED": (178, 190, 212),         # #B2BED4
    "P1_COLOUR": _MIDNIGHT_P1,
    "P2_COLOUR": _MIDNIGHT_P2,
    "PLAYER_COLOURS": (_MIDNIGHT_P1, _MIDNIGHT_P2),
    "ACCENT": (137, 87, 255),         # #8957FF
    "ACCENT_HOVER": (162, 122, 255),
    "SUCCESS": (61, 220, 151),        # #3DDC97
    "WARNING": (251, 191, 36),        # #FBBF24
    "DANGER": (248, 113, 113),
    "WHITE": (255, 255, 255),
    "BLACK": (8, 11, 20),
    "BOARD_LIGHT": (216, 224, 236),
    "BOARD_DARK": (48, 60, 86),
    "HIGHLIGHT": (250, 204, 21),
    "LEGAL_MOVE": (61, 220, 151),
    "OVERLAY": (4, 6, 12, 110),
}

# High-contrast palette: near-black surfaces with brighter text and borders.
_CONTRAST_P1 = (64, 232, 255)
_CONTRAST_P2 = (255, 110, 174)

_CONTRAST = {
    "BG": (4, 5, 8),
    "SURFACE": (14, 17, 25),
    "SURFACE_LIGHT": (24, 30, 44),
    "BORDER": (148, 166, 198),
    "TEXT": (255, 255, 255),
    "MUTED": (208, 218, 235),
    "P1_COLOUR": _CONTRAST_P1,
    "P2_COLOUR": _CONTRAST_P2,
    "PLAYER_COLOURS": (_CONTRAST_P1, _CONTRAST_P2),
    "ACCENT": (168, 132, 255),
    "ACCENT_HOVER": (198, 172, 255),
    "SUCCESS": (96, 242, 180),
    "WARNING": (255, 216, 74),
    "DANGER": (255, 128, 128),
    "WHITE": (255, 255, 255),
    "BLACK": (0, 0, 0),
    "BOARD_LIGHT": (240, 244, 250),
    "BOARD_DARK": (34, 44, 66),
    "HIGHLIGHT": (255, 226, 72),
    "LEGAL_MOVE": (96, 242, 180),
    "OVERLAY": (0, 0, 0, 140),
}

# All colour themes keyed by theme identifier.
PALETTES = {
    "midnight": _MIDNIGHT,
    "contrast": _CONTRAST,
}

# Metadata for every game: accent colour, category, tagline, and 3-5 rule steps.
GAME_INFO = {
    "tictactoe": {
        "accent": (0, 217, 255),      # #00D9FF
        "category": "Quick play",
        "tagline": "Three in a row. No mercy on Hard.",
        "how_to": [
            "Take turns placing X and O on the 3x3 grid.",
            "Line up three marks in a row, column, or diagonal to win.",
            "If all nine squares fill with no line, the round is a draw.",
            "Hard AI plays perfectly; Easy leaves openings.",
        ],
    },
    "draughts": {
        "accent": (255, 107, 74),     # #FF6B4A
        "category": "Strategy",
        "tagline": "Forced captures. Long jumps.",
        "how_to": [
            "Player 1 has the cyan pieces and moves first, diagonally forward.",
            "Captures are forced; finish every multi-jump with the same piece.",
            "Reach the far row to crown a king: one step in any diagonal direction.",
            "Win when your rival has no moves; 40 quiet moves draw.",
        ],
    },
    "chess_game": {
        "accent": (232, 196, 106),    # #E8C46A
        "category": "Strategy",
        "tagline": "The full game, every rule.",
        "how_to": [
            "Player 1 plays White and moves first; click a piece for legal squares.",
            "Checkmate the enemy king to win the match.",
            "Pawns reaching the last rank promote to queen, rook, bishop, or knight.",
            "Stalemate, repetition, insufficient material, or 50 quiet moves draw.",
        ],
    },
    "rps": {
        "accent": (255, 64, 141),     # #FF408D
        "category": "Quick play",
        "tagline": "Best of five. Read your rival.",
        "how_to": [
            "Rock beats Scissors, Scissors beat Paper, Paper beats Rock.",
            "First player to win 3 rounds takes the Best-of-5 match.",
            "Drawn rounds are replayed without awarding a point.",
            "2-player keys: A/S/D for Player 1 and J/K/L for Player 2.",
        ],
    },
    "connect_four": {
        "accent": (79, 125, 255),     # #4F7DFF
        "category": "Strategy",
        "tagline": "Drop, block, connect.",
        "how_to": [
            "Click a column to drop your disc into the lowest open slot.",
            "Connect four discs horizontally, vertically, or diagonally to win.",
            "Watch for rival threats and block lines before they complete.",
            "If all 6x7 slots fill with no line of four, it is a draw.",
        ],
    },
    "snakes_ladders": {
        "accent": (61, 220, 151),     # #3DDC97
        "category": "Luck",
        "tagline": "Climb fast. Mind the snakes.",
        "how_to": [
            "Click Roll Dice to move your token across squares 1 to 100.",
            "Land on a ladder base to climb up, or a snake head to slide down.",
            "Each turn gets one roll; the computer rolls automatically.",
            "Roll the exact number needed to land on 100 and win.",
        ],
    },
}

# Fallback metadata for test games or unregistered modules.
_DEFAULT_GAME_INFO = {
    "accent": _MIDNIGHT["ACCENT"],
    "category": "Classic",
    "tagline": "Take turns and outplay your rival.",
    "how_to": [
        "Click the board or use arrow keys to choose a move.",
        "Follow the turn indicator on the status panel.",
        "Press R to restart or Esc to return to the menu.",
    ],
}


def game_info(module_name):
    """Return a copy of the metadata dict for module_name (with a safe fallback)."""
    key = module_name.rsplit(".", 1)[-1] if isinstance(module_name, str) else ""
    base = GAME_INFO.get(key, _DEFAULT_GAME_INFO)
    return {
        "accent": base["accent"],
        "category": base["category"],
        "tagline": base["tagline"],
        "how_to": list(base["how_to"]),
    }


def _relative_luminance(colour):
    """Compute WCAG 2.1 relative luminance for an RGB tuple."""
    channels = []
    for raw in colour[:3]:
        srgb = max(0.0, min(1.0, raw / 255.0))
        if srgb <= 0.03928:
            channels.append(srgb / 12.92)
        else:
            channels.append(((srgb + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(fg, bg):
    """Return the WCAG contrast ratio (1.0 to 21.0) between two RGB colours."""
    l1 = _relative_luminance(fg)
    l2 = _relative_luminance(bg)
    lighter_l = max(l1, l2)
    darker_l = min(l1, l2)
    return (lighter_l + 0.05) / (darker_l + 0.05)


def readable_text_on(background, dark=(8, 11, 20), light=(255, 255, 255)):
    """Pick dark or light text colour with the stronger contrast on background."""
    if contrast_ratio(dark, background) >= contrast_ratio(light, background):
        return dark
    return light
