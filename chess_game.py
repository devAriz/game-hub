"""Chess game for Game Hub using python-chess for all rules.

Part 1 contains the board rules, evaluation, minimax/alpha-beta AI, and helpers.
Part 2 contains the geometric piece and board drawing functions.
Part 3 contains the Game(BaseGame) class for the user interface.
"""

import random
import chess
import pygame
import common
import sounds

# =============================================================================
# Part 1: Chess Rules, Evaluation, and AI (no pygame drawing)
# =============================================================================

MATE_SCORE = 100000
INF = 10000000

# Standard centipawn values for each piece type.
PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}

# Piece-square tables written from White's point of view (row 0 = rank 8, row 7 = rank 1).
# For White we mirror the square index; for Black we use the square index directly.
PAWN_TABLE = [
    0, 0, 0, 0, 0, 0, 0, 0,
    50, 50, 50, 50, 50, 50, 50, 50,
    10, 10, 20, 30, 30, 20, 10, 10,
    5, 5, 10, 25, 25, 10, 5, 5,
    0, 0, 0, 20, 20, 0, 0, 0,
    5, -5, -10, 0, 0, -10, -5, 5,
    5, 10, 10, -20, -20, 10, 10, 5,
    0, 0, 0, 0, 0, 0, 0, 0,
]

KNIGHT_TABLE = [
    -50, -40, -30, -30, -30, -30, -40, -50,
    -40, -20, 0, 0, 0, 0, -20, -40,
    -30, 0, 10, 15, 15, 10, 0, -30,
    -30, 5, 15, 20, 20, 15, 5, -30,
    -30, 0, 15, 20, 20, 15, 0, -30,
    -30, 5, 10, 15, 15, 10, 5, -30,
    -40, -20, 0, 5, 5, 0, -20, -40,
    -50, -40, -30, -30, -30, -30, -40, -50,
]

BISHOP_TABLE = [
    -20, -10, -10, -10, -10, -10, -10, -20,
    -10, 0, 0, 0, 0, 0, 0, -10,
    -10, 0, 5, 10, 10, 5, 0, -10,
    -10, 5, 5, 10, 10, 5, 5, -10,
    -10, 0, 10, 10, 10, 10, 0, -10,
    -10, 10, 10, 10, 10, 10, 10, -10,
    -10, 5, 0, 0, 0, 0, 5, -10,
    -20, -10, -10, -10, -10, -10, -10, -20,
]

ROOK_TABLE = [
    0, 0, 0, 0, 0, 0, 0, 0,
    5, 10, 10, 10, 10, 10, 10, 5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    0, 0, 0, 5, 5, 0, 0, 0,
]

QUEEN_TABLE = [
    -20, -10, -10, -5, -5, -10, -10, -20,
    -10, 0, 0, 0, 0, 0, 0, -10,
    -10, 0, 5, 5, 5, 5, 0, -10,
    -5, 0, 5, 5, 5, 5, 0, -5,
    0, 0, 5, 5, 5, 5, 0, -5,
    -10, 5, 5, 5, 5, 5, 0, -10,
    -10, 0, 5, 0, 0, 0, 0, -10,
    -20, -10, -10, -5, -5, -10, -10, -20,
]

KING_TABLE = [
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -20, -30, -30, -40, -40, -30, -30, -20,
    -10, -20, -20, -20, -20, -20, -20, -10,
    20, 20, 0, 0, 0, 0, 20, 20,
    20, 30, 10, 0, 0, 10, 30, 20,
]

PIECE_TABLES = {
    chess.PAWN: PAWN_TABLE,
    chess.KNIGHT: KNIGHT_TABLE,
    chess.BISHOP: BISHOP_TABLE,
    chess.ROOK: ROOK_TABLE,
    chess.QUEEN: QUEEN_TABLE,
    chess.KING: KING_TABLE,
}

PROMOTION_CHOICES = [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT]

# AI search limits.
AI_DEPTH_EASY = 2
AI_DEPTH_HARD = 4
AI_TIME_EASY = 1.5
AI_TIME_HARD = 3.0


def check_game_outcome(board):
    """Check if the chess game has ended.

    Returns (winner, reason_text) where winner is 0 (White), 1 (Black), or None (draw),
    or returns None if the game is still in progress.

    Uses outcome(claim_draw=True), but checks that threefold repetition or the
    50-move rule is actually reached on the current board (not just claimable
    on a possible next move).
    """
    outcome = board.outcome(claim_draw=True)
    if outcome is None:
        return None

    term = outcome.termination
    if term == chess.Termination.CHECKMATE:
        winner = 0 if outcome.winner == chess.WHITE else 1
        return (winner, "Checkmate!")
    if term == chess.Termination.STALEMATE:
        return (None, "Draw by stalemate")
    if term == chess.Termination.INSUFFICIENT_MATERIAL:
        return (None, "Draw by insufficient material")
    if term == chess.Termination.SEVENTYFIVE_MOVES:
        return (None, "Draw by 75-move rule")
    if term == chess.Termination.FIVEFOLD_REPETITION:
        return (None, "Draw by fivefold repetition")

    # outcome(claim_draw=True) also flags draws claimable on a NEXT move.
    # Only end the game when the draw condition is true right now.
    if term in (chess.Termination.FIFTY_MOVES, chess.Termination.THREEFOLD_REPETITION):
        if board.is_fifty_moves():
            return (None, "Draw by 50-move rule")
        if board.is_repetition(3):
            return (None, "Draw by threefold repetition")
        return None

    return (None, "Draw")


def evaluate_board(board):
    """Return a heuristic score from White's point of view (positive favours White)."""
    score = 0
    for square, piece in board.piece_map().items():
        value = PIECE_VALUES[piece.piece_type]
        table = PIECE_TABLES[piece.piece_type]
        if piece.color == chess.WHITE:
            bonus = table[chess.square_mirror(square)]
            score += value + bonus
        else:
            bonus = table[square]
            score -= value + bonus
    return score


def _terminal_score(board, ply):
    """Return a terminal score if the position is over, or None to keep searching."""
    if not any(board.generate_legal_moves()):
        if board.is_check():
            # Prefer faster checkmates by adjusting the mate score with ply.
            if board.turn == chess.WHITE:
                return -MATE_SCORE + ply
            return MATE_SCORE - ply
        return 0  # Stalemate

    if board.is_insufficient_material() or board.is_fifty_moves() or board.is_repetition(3):
        return 0
    return None


def _move_order_score(board, move, preferred_move=None):
    """Score a move for ordering: preferred move first, then captures, then promotions."""
    if preferred_move is not None and move == preferred_move:
        return 100000

    score = 0
    if board.is_capture(move):
        if board.is_en_passant(move):
            victim_value = PIECE_VALUES[chess.PAWN]
        else:
            victim = board.piece_at(move.to_square)
            victim_value = PIECE_VALUES[victim.piece_type] if victim else 0
        attacker = board.piece_at(move.from_square)
        attacker_value = PIECE_VALUES[attacker.piece_type] if attacker else 0
        # Most Valuable Victim - Least Valuable Attacker.
        score += 10000 + 10 * victim_value - attacker_value

    if move.promotion is not None:
        score += 8000 + PIECE_VALUES[move.promotion]

    return score


def order_moves(board, moves, preferred_move=None):
    """Return moves sorted so the best move and captures are searched first."""
    return sorted(
        moves,
        key=lambda m: _move_order_score(board, m, preferred_move),
        reverse=True,
    )


def plain_minimax(board, depth, ply=0, stop=None):
    """Plain minimax search without alpha-beta pruning (used to verify alpha-beta)."""
    if stop is not None and stop():
        raise common.SearchStopped

    terminal = _terminal_score(board, ply)
    if terminal is not None:
        return terminal
    if depth == 0:
        return evaluate_board(board)

    moves = list(board.legal_moves)
    if board.turn == chess.WHITE:
        best = -INF
        for move in moves:
            board.push(move)
            try:
                score = plain_minimax(board, depth - 1, ply + 1, stop)
            finally:
                board.pop()
            if score > best:
                best = score
        return best

    best = INF
    for move in moves:
        board.push(move)
        try:
            score = plain_minimax(board, depth - 1, ply + 1, stop)
        finally:
            board.pop()
        if score < best:
            best = score
    return best


def alpha_beta(board, depth, alpha, beta, ply=0, stop=None):
    """Minimax search with alpha-beta pruning and capture-first move ordering."""
    if stop is not None and stop():
        raise common.SearchStopped

    terminal = _terminal_score(board, ply)
    if terminal is not None:
        return terminal
    if depth == 0:
        return evaluate_board(board)

    moves = order_moves(board, board.legal_moves)
    if board.turn == chess.WHITE:
        best = -INF
        for move in moves:
            board.push(move)
            try:
                score = alpha_beta(board, depth - 1, alpha, beta, ply + 1, stop)
            finally:
                board.pop()
            if score > best:
                best = score
            if best > alpha:
                alpha = best
            if alpha >= beta:
                break
        return best

    best = INF
    for move in moves:
        board.push(move)
        try:
            score = alpha_beta(board, depth - 1, alpha, beta, ply + 1, stop)
        finally:
            board.pop()
        if score < best:
            best = score
        if best < beta:
            beta = best
        if alpha >= beta:
            break
    return best


def _search_root(board, depth, preferred_move, stop):
    """Evaluate every root move at the given depth and return (best_move, scored_moves)."""
    moves = order_moves(board, board.legal_moves, preferred_move)
    maximizing = board.turn == chess.WHITE
    alpha = -INF
    beta = INF
    best_move = moves[0]
    best_score = -INF if maximizing else INF
    scored_moves = []

    for move in moves:
        if stop is not None and stop():
            raise common.SearchStopped

        board.push(move)
        try:
            score = alpha_beta(board, depth - 1, alpha, beta, 1, stop)
        finally:
            board.pop()

        scored_moves.append((move, score))
        if maximizing:
            if score > best_score:
                best_score = score
                best_move = move
            if best_score > alpha:
                alpha = best_score
        else:
            if score < best_score:
                best_score = score
                best_move = move
            if best_score < beta:
                beta = best_score

    return best_move, best_score, scored_moves


def choose_ai_move(board, difficulty=common.HARD, stop=None):
    """Choose a legal move using iterative deepening alpha-beta on a board copy."""
    work_board = board.copy()
    legal_moves = list(work_board.legal_moves)
    if not legal_moves:
        return None

    # Always keep a legal fallback move in case the search stops immediately.
    best_move = legal_moves[0]
    if len(legal_moves) == 1:
        return best_move

    max_depth = AI_DEPTH_EASY if difficulty == common.EASY else AI_DEPTH_HARD
    best_score = 0
    last_scored = []

    try:
        for depth in range(1, max_depth + 1):
            move, score, scored_moves = _search_root(work_board, depth, best_move, stop)
            best_move = move
            best_score = score
            last_scored = scored_moves
            # Stop early if a forced checkmate has already been found.
            if abs(best_score) >= MATE_SCORE - 100:
                break
    except common.SearchStopped:
        pass

    # On Easy mode, add controlled randomness among near-best non-mate moves.
    if difficulty == common.EASY and last_scored and abs(best_score) < MATE_SCORE - 100:
        maximizing = work_board.turn == chess.WHITE
        margin = 65
        near_best = [
            move for move, score in last_scored
            if (best_score - score <= margin if maximizing else score - best_score <= margin)
        ]
        if near_best:
            return random.choice(near_best)

    return best_move


def format_recent_moves(san_list, max_plies=4):
    """Format the most recent SAN moves cleanly (for example: '1. e4 e5 2. Nf3')."""
    if not san_list:
        return ""
    start = max(0, len(san_list) - max_plies)
    parts = []
    for idx in range(start, len(san_list)):
        move_num = idx // 2 + 1
        if idx % 2 == 0:
            parts.append(f"{move_num}. {san_list[idx]}")
        elif idx == start:
            parts.append(f"{move_num}... {san_list[idx]}")
        else:
            parts.append(san_list[idx])
    return " ".join(parts)


# =============================================================================
# Part 2: Board Geometry and Shape-Only Piece Drawing
# =============================================================================

import math
import effects
import motion
import view

# Board geometry inside BOARD_AREA (600 x 600) with top/bottom captured trays.
MARGIN_LEFT = 56
MARGIN_TOP = 44
SQUARE_SIZE = 62
GRID_LEFT = common.BOARD_AREA.left + MARGIN_LEFT
GRID_TOP = common.BOARD_AREA.top + MARGIN_TOP
GRID_SIZE = SQUARE_SIZE * 8
ANIM_DURATION = 0.21
CAPTURE_FADE_TIME = 0.20

# Starting piece counts per side used to derive captured pieces cleanly.
_START_COUNTS = (
    (chess.QUEEN, 1),
    (chess.ROOK, 2),
    (chess.BISHOP, 2),
    (chess.KNIGHT, 2),
    (chess.PAWN, 8),
)

# Caches for the pre-rendered board, Staunton pieces, and soft shadows (rebuilt per theme/size).
_BOARD_CACHE = {}
_PIECE_CACHE = {}
_SHADOW_CACHE = {}
_CACHE_VIEW = None


def _sync_cache_scale():
    """Drop cached pictures when the window size or scale changes so memory stays bounded."""
    global _CACHE_VIEW
    current_view = (view.size, view.scale)
    if _CACHE_VIEW != current_view:
        _BOARD_CACHE.clear()
        _PIECE_CACHE.clear()
        _SHADOW_CACHE.clear()
        _CACHE_VIEW = current_view


def _chess_palette():
    """Return theme-aware board, ivory, graphite, and marker colours."""
    accent = (232, 196, 106)  # Warm antique gold from theme.GAME_INFO["chess_game"]
    if common.CURRENT_THEME == "contrast":
        return {
            "frame_bg": (14, 18, 28),
            "tray_bg": (20, 25, 38),
            "light_sq": (214, 210, 198),
            "dark_sq": (48, 58, 76),
            "grid_border": effects.lighter(accent, 0.22),
            "coord": common.MUTED,
            "last_fill": (255, 224, 92, 72),
            "last_edge": common.HIGHLIGHT,
            "select_fill": (96, 242, 180, 68),
            "select_edge": common.LEGAL_MOVE,
            "legal": common.LEGAL_MOVE,
            "capture": (255, 118, 102),
            "check": (245, 72, 82),
            "accent": effects.lighter(accent, 0.16),
            "ivory_hi": (255, 254, 248),
            "ivory_mid": (244, 238, 224),
            "ivory_lo": (202, 192, 168),
            "ivory_out": (18, 18, 24),
            "graph_hi": (108, 120, 142),
            "graph_mid": (44, 52, 68),
            "graph_lo": (18, 22, 30),
            "graph_out": (222, 230, 244),
            "graph_rim": (184, 196, 218),
        }
    return {
        "frame_bg": (18, 24, 38),
        "tray_bg": (13, 18, 30),
        "light_sq": (196, 188, 170),
        "dark_sq": (64, 74, 92),
        "grid_border": effects.mix(common.BORDER, accent, 0.55),
        "coord": common.MUTED,
        "last_fill": (232, 196, 106, 62),
        "last_edge": accent,
        "select_fill": (61, 220, 151, 52),
        "select_edge": common.LEGAL_MOVE,
        "legal": common.LEGAL_MOVE,
        "capture": (248, 113, 113),
        "check": (224, 62, 72),
        "accent": accent,
        "ivory_hi": (254, 250, 238),
        "ivory_mid": (236, 227, 206),
        "ivory_lo": (188, 174, 146),
        "ivory_out": (28, 28, 34),
        "graph_hi": (98, 108, 128),
        "graph_mid": (44, 50, 64),
        "graph_lo": (22, 26, 36),
        "graph_out": (182, 192, 210),
        "graph_rim": (148, 160, 184),
    }


def square_to_rect(square):
    """Return the design-space pygame.Rect for a chess square (White at the bottom)."""
    col = chess.square_file(square)
    row = 7 - chess.square_rank(square)
    return pygame.Rect(
        GRID_LEFT + col * SQUARE_SIZE,
        GRID_TOP + row * SQUARE_SIZE,
        SQUARE_SIZE,
        SQUARE_SIZE,
    )


def square_center(square):
    """Return the (x, y) design-space center of a chess square."""
    return square_to_rect(square).center


def pos_to_square(pos):
    """Convert an (x, y) design-space position to a chess square, or None if outside."""
    x, y = pos
    if not (GRID_LEFT <= x < GRID_LEFT + GRID_SIZE and GRID_TOP <= y < GRID_TOP + GRID_SIZE):
        return None
    col = (x - GRID_LEFT) // SQUARE_SIZE
    row = (y - GRID_TOP) // SQUARE_SIZE
    rank = 7 - row
    return chess.square(col, rank)


def _quad_curve(p0, p1, p2, steps=7):
    """Sample a smooth quadratic Bezier curve from p0 through control p1 to p2."""
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]
        y = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def _sym_polygon(cx, cy, s, right_profile):
    """Mirror a right-side (rx, ry) profile around cx to create a smooth symmetric silhouette."""
    right = [(cx + rx * s, cy + ry * s) for rx, ry in right_profile]
    left = [(cx - rx * s, cy + ry * s) for rx, ry in reversed(right_profile)]
    return right + left


def _build_piece_gradient(size, hi_col, mid_col, lo_col, bounce_col):
    """Build a smooth directional top-left studio lighting gradient surface."""
    strip = pygame.Surface((size, 1), pygame.SRCALPHA)
    denom = max(1, size - 1)
    for x in range(size):
        t = x / denom
        if t < 0.36:
            col = effects.mix(hi_col, mid_col, t / 0.36)
        elif t < 0.84:
            col = effects.mix(mid_col, lo_col, (t - 0.36) / 0.48)
        else:
            col = effects.mix(lo_col, bounce_col, (t - 0.84) / 0.16)
        strip.set_at((x, 0), (*col, 255))
    horiz = pygame.transform.scale(strip, (size, size))

    # Add a gentle overhead top-to-bottom light falloff.
    v_fade = effects.vertical_gradient((size, size), (255, 255, 255), (218, 214, 208))
    horiz.blit(v_fade, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return horiz


def _piece_shapes(kind, cx, cy, s):
    """Return Staunton polygon/circle primitives describing a piece at scale s."""
    def pt(dx, dy):
        return (cx + dx * s, cy + dy * s)

    # Classic flared Staunton base shared across pieces (scaled slightly per piece).
    def base_profile(width_scale=1.0, top_y=0.22):
        w = width_scale
        return [
            (0.31 * w, 0.38),
            (0.31 * w, 0.33),
            (0.27 * w, 0.30),
            (0.25 * w, 0.27),
            (0.21 * w, top_y),
        ]

    polys = []
    circles = []
    carves = []
    details = []  # Decorative collar / rib lines drawn across the shaded body

    if kind == chess.PAWN:
        # Sweeping concave Staunton pawn profile from flared plinth to collar.
        stem_curve = _quad_curve((0.20, 0.21), (0.10, 0.09), (0.09, -0.05), steps=7)
        profile = base_profile(0.84, 0.21) + stem_curve[1:] + [(0.15, -0.06), (0.15, -0.10), (0.08, -0.11)]
        polys.append(_sym_polygon(cx, cy, s, profile))
        circles.append((pt(0.0, -0.21), 0.132 * s))
        details.append((pt(-0.23, 0.31), pt(0.23, 0.31)))
        details.append((pt(-0.14, -0.08), pt(0.14, -0.08)))

    elif kind == chess.ROOK:
        stem_curve = _quad_curve((0.22, 0.21), (0.16, 0.04), (0.16, -0.13), steps=6)
        profile = base_profile(0.95, 0.21) + stem_curve[1:] + [
            (0.23, -0.16),
            (0.24, -0.22),
            (0.24, -0.35),
            (0.13, -0.35),
            (0.13, -0.26),
            (0.065, -0.26),
            (0.065, -0.35),
        ]
        polys.append(_sym_polygon(cx, cy, s, profile))
        details.append((pt(-0.26, 0.31), pt(0.26, 0.31)))
        details.append((pt(-0.22, -0.16), pt(0.22, -0.16)))
        details.append((pt(-0.16, 0.18), pt(0.16, 0.18)))

    elif kind == chess.KNIGHT:
        # Plinth base + graceful sculpted Staunton stallion head and arched mane.
        polys.append(_sym_polygon(cx, cy, s, base_profile(0.96, 0.23)))
        mane_arc = _quad_curve((0.23, 0.23), (0.28, -0.10), (0.09, -0.30), steps=9)
        neck_front = _quad_curve((-0.18, 0.23), (-0.17, 0.08), (-0.07, -0.02), steps=7)
        jaw_curve = _quad_curve((-0.07, -0.02), (-0.17, 0.04), (-0.27, 0.01), steps=6)
        brow_arc = _quad_curve((-0.28, -0.08), (-0.22, -0.22), (-0.08, -0.30), steps=7)
        horse = (
            [pt(x, y) for x, y in neck_front]
            + [pt(x, y) for x, y in jaw_curve[1:]]
            + [pt(-0.29, -0.03), pt(-0.28, -0.08)]
            + [pt(x, y) for x, y in brow_arc[1:]]
            + [
                pt(-0.06, -0.39),
                pt(0.02, -0.31),
                pt(0.09, -0.30),
            ]
            + [pt(x, y) for x, y in reversed(mane_arc[:-1])]
        )
        polys.append(horse)
        # Eye dot and subtle nostril detail.
        carves.append(("circle", pt(-0.11, -0.16), 0.026 * s))
        carves.append(("line", pt(-0.25, -0.04), pt(-0.22, -0.05)))
        details.append((pt(-0.26, 0.31), pt(0.26, 0.31)))
        details.append((pt(-0.19, 0.23), pt(0.22, 0.23)))

    elif kind == chess.BISHOP:
        stem_curve = _quad_curve((0.21, 0.21), (0.11, 0.07), (0.10, -0.04), steps=6)
        mitre_curve = _quad_curve((0.15, -0.07), (0.19, -0.20), (0.015, -0.32), steps=8)
        profile = base_profile(0.94, 0.21) + stem_curve[1:] + [(0.16, -0.05)] + mitre_curve
        polys.append(_sym_polygon(cx, cy, s, profile))
        circles.append((pt(0.0, -0.355), 0.046 * s))
        # Iconic diagonal liturgical mitre slash.
        carves.append(("line", pt(0.01, -0.21), pt(0.11, -0.10)))
        details.append((pt(-0.25, 0.31), pt(0.25, 0.31)))
        details.append((pt(-0.15, -0.05), pt(0.15, -0.05)))

    elif kind == chess.QUEEN:
        stem_curve = _quad_curve((0.23, 0.21), (0.14, 0.08), (0.17, -0.03), steps=6)
        profile = base_profile(1.0, 0.21) + stem_curve[1:] + [
            (0.29, -0.23),
            (0.16, -0.11),
            (0.14, -0.28),
            (0.05, -0.12),
            (0.0, -0.31),
        ]
        polys.append(_sym_polygon(cx, cy, s, profile))
        for px, py in ((-0.29, -0.245), (-0.14, -0.295), (0.0, -0.328), (0.14, -0.295), (0.29, -0.245)):
            circles.append((pt(px, py), 0.038 * s))
        details.append((pt(-0.27, 0.31), pt(0.27, 0.31)))
        details.append((pt(-0.17, -0.02), pt(0.17, -0.02)))
        details.append((pt(-0.20, 0.20), pt(0.20, 0.20)))

    elif kind == chess.KING:
        stem_curve = _quad_curve((0.24, 0.21), (0.15, 0.08), (0.18, -0.01), steps=6)
        crown_curve = _quad_curve((0.26, -0.14), (0.19, -0.21), (0.04, -0.18), steps=6)
        profile = base_profile(1.02, 0.21) + stem_curve[1:] + [
            (0.26, -0.14),
        ] + crown_curve[1:] + [
            (0.042, -0.25),
            (0.125, -0.25),
            (0.125, -0.32),
            (0.042, -0.32),
            (0.042, -0.40),
        ]
        polys.append(_sym_polygon(cx, cy, s, profile))
        details.append((pt(-0.28, 0.31), pt(0.28, 0.31)))
        details.append((pt(-0.18, -0.01), pt(0.18, -0.01)))
        details.append((pt(0.0, -0.18), pt(0.0, -0.01)))

    return polys, circles, carves, details


def _render_staunton_piece(piece_type, is_white, size):
    """Render one supersampled shaded Staunton piece surface (size in pixels) with a soft base shadow."""
    pal = _chess_palette()
    scale = 4 if size <= 76 else 2
    px_scale = scale * view.scale
    big_n = size * scale
    cx = big_n * 0.5
    cy = big_n * 0.51
    s = float(big_n)

    polys, circles, carves, details = _piece_shapes(piece_type, cx, cy, s)

    # 1. Build crisp opaque silhouette mask at supersampled resolution.
    mask = pygame.Surface((big_n, big_n), pygame.SRCALPHA)
    for pts in polys:
        pygame.draw.polygon(mask, (255, 255, 255, 255), pts)
    for center_pt, rad in circles:
        pygame.draw.circle(mask, (255, 255, 255, 255), (int(round(center_pt[0])), int(round(center_pt[1]))), max(2, int(round(rad))))

    # 2. Fill silhouette with directional top-left studio shading.
    if is_white:
        body = _build_piece_gradient(big_n, pal["ivory_hi"], pal["ivory_mid"], pal["ivory_lo"], pal["ivory_mid"])
        outline = pal["ivory_out"]
        detail_col = effects.darker(pal["ivory_lo"], 0.38)
        sheen_col = (255, 255, 255, 110)
    else:
        body = _build_piece_gradient(big_n, pal["graph_hi"], pal["graph_mid"], pal["graph_lo"], pal["graph_rim"])
        outline = pal["graph_out"]
        detail_col = pal["graph_rim"]
        sheen_col = (*effects.lighter(pal["graph_hi"], 0.35), 95)

    body.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)

    # 3. Add crisp sculpted outline and inner collar/carve details.
    stroke = max(2, int(round(px_scale * (1.7 if size >= 44 * view.scale else 2.2))))
    detail_w = max(2, int(round(px_scale * 1.25)))

    # For Dark Graphite pieces, draw a subtle outer dark halo under the silver rim
    # so they stay crisp on light squares AND pop cleanly on dark squares.
    canvas = pygame.Surface((big_n, big_n), pygame.SRCALPHA)

    # Soft grounded elliptical base shadow tucked beneath the plinth.
    shadow = pygame.Surface((big_n, big_n), pygame.SRCALPHA)
    sh_rect = pygame.Rect(
        int(round(cx - 0.33 * s + 0.025 * s)),
        int(round(cy + 0.33 * s)),
        int(round(0.68 * s)),
        max(4, int(round(0.13 * s))),
    )
    pygame.draw.ellipse(shadow, (0, 0, 0, 145), sh_rect)
    blur_r = max(2, int(round(0.035 * s)))
    shadow = pygame.transform.box_blur(shadow, blur_r, repeat_edge_pixels=False)
    canvas.blit(shadow, (0, 0))

    canvas.blit(body, (0, 0))

    # Subtle glossy top-left highlight strip inside the silhouette.
    hi_layer = pygame.Surface((big_n, big_n), pygame.SRCALPHA)
    hi_rect = pygame.Rect(int(cx - 0.16 * s), int(cy - 0.34 * s), max(3, int(0.075 * s)), int(0.64 * s))
    pygame.draw.ellipse(hi_layer, sheen_col, hi_rect)
    hi_layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    canvas.blit(hi_layer, (0, 0))

    # Crisp outline strokes around every silhouette piece.
    for pts in polys:
        pygame.draw.polygon(canvas, outline, pts, width=stroke)
    for center_pt, rad in circles:
        pygame.draw.circle(canvas, outline, (int(round(center_pt[0])), int(round(center_pt[1]))), max(2, int(round(rad))), width=stroke)

    # Sculpted internal collars and carved features (eye, mitre cleft, crown ribs).
    for p1, p2 in details:
        pygame.draw.line(canvas, detail_col, p1, p2, detail_w)
    for item in carves:
        if item[0] == "circle":
            _, cpt, rad = item
            pygame.draw.circle(canvas, outline, (int(round(cpt[0])), int(round(cpt[1]))), max(2, int(round(rad))))
        elif item[0] == "line":
            _, p1, p2 = item
            pygame.draw.line(canvas, outline, p1, p2, max(2, int(round(px_scale * 2.1))))

    return pygame.transform.smoothscale(canvas, (size, size))


def _get_piece_surface(piece, size):
    """Return a cached high-resolution Staunton piece Surface (size in pixels)."""
    _sync_cache_scale()
    key = (common.CURRENT_THEME, piece.piece_type, piece.color, int(size))
    surf = _PIECE_CACHE.get(key)
    if surf is None:
        surf = _render_staunton_piece(piece.piece_type, piece.color == chess.WHITE, int(size))
        _PIECE_CACHE[key] = surf
    return surf


def draw_piece(surface, piece, center, size=SQUARE_SIZE):
    """Draw one cached shaded Staunton chess piece centered at a design point."""
    img = _get_piece_surface(piece, view.u(size))
    surface.blit(img, img.get_rect(center=view.at(center)))


def _get_lift_shadow(size):
    """Return a cached soft elliptical shadow drawn beneath a lifted moving piece (size in pixels)."""
    _sync_cache_scale()
    key = int(size)
    surf = _SHADOW_CACHE.get(key)
    if surf is not None:
        return surf

    w = int(key * 1.1)
    h = max(view.u(12), int(key * 0.45))
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    pad_x = view.u(6)
    pad_y = view.u(4)
    min_ell = view.u(4)
    pygame.draw.ellipse(surf, (0, 0, 0, 115), (pad_x, pad_y, max(min_ell, w - 2 * pad_x), max(min_ell, h - 2 * pad_y)))
    surf = pygame.transform.box_blur(surf, max(view.u(2), key // 14), repeat_edge_pixels=False)
    _SHADOW_CACHE[key] = surf
    return surf


def _build_tile(tile_size, base_colour, is_light):
    """Build one light or dark chess tile of exact pixel size tile_size."""
    tw, th = tile_size
    if is_light:
        tile = effects.vertical_gradient(
            tile_size,
            effects.lighter(base_colour, 0.03),
            effects.darker(base_colour, 0.04),
        ).copy()
        grain_col = effects.darker(base_colour, 0.025)
    else:
        tile = effects.vertical_gradient(
            tile_size,
            effects.lighter(base_colour, 0.04),
            effects.darker(base_colour, 0.05),
        ).copy()
        grain_col = effects.lighter(base_colour, 0.03)

    thin = view.u(1)
    # Very subtle horizontal grain lines (quiet so pieces always command attention).
    for y in range(7, SQUARE_SIZE, 12):
        py = view.u(y)
        if py < th:
            pygame.draw.line(tile, grain_col, (0, py), (tw - 1, py), thin)
    return tile


def _build_board_surface(theme_name):
    """Pre-render the chess board frame, trays, tiles, and coordinates at pixel size."""
    pal = _chess_palette()
    board_px = view.rect(common.BOARD_AREA)
    ox, oy = common.BOARD_AREA.topleft
    surf = pygame.Surface(board_px.size, pygame.SRCALPHA)

    # Subtle top-to-bottom studio sheen across the dark walnut-slate board frame.
    frame_grad = effects.vertical_gradient(
        board_px.size,
        effects.lighter(pal["frame_bg"], 0.08),
        effects.darker(pal["frame_bg"], 0.14),
        radius=view.u(12),
    )
    surf.blit(frame_grad, (0, 0))

    # Recessed top and bottom trays for captured pieces with quiet side labels.
    thin = view.u(1)
    tray_radius = view.u(8)
    label_col = effects.mix(pal["tray_bg"], common.MUTED, 0.65)
    tray_specs = ((96 - oy, "Black"), (654 - oy, "White"))
    for tray_y, side_label in tray_specs:
        tray = pygame.Rect(GRID_LEFT - ox, tray_y, GRID_SIZE, 30)
        tray_px = view.rect(tray.move(ox, oy)).move(-board_px.left, -board_px.top)
        pygame.draw.rect(surf, pal["tray_bg"], tray_px, border_radius=tray_radius)
        pygame.draw.rect(surf, common.BORDER, tray_px, width=thin, border_radius=tray_radius)
        lbl_w = common.text_width(side_label, 14, bold=True)
        common.draw_text(
            surf,
            side_label,
            14,
            label_col,
            topleft=(tray.right - 12 - lbl_w, tray.top + 5),
            bold=True,
        )

    light_base = pal["light_sq"]
    dark_base = pal["dark_sq"]
    gx = GRID_LEFT - ox
    gy = GRID_TOP - oy
    grid_px = view.rect((GRID_LEFT, GRID_TOP, GRID_SIZE, GRID_SIZE)).move(-board_px.left, -board_px.top)

    # Soft shadow behind the playing grid to separate it from the tabletop frame.
    blur = view.u(8)
    grid_shadow = effects.soft_shadow(grid_px.size, radius=view.u(2), blur=blur, alpha=120)
    surf.blit(grid_shadow, (grid_px.left - blur + view.u(2), grid_px.top - blur + view.u(3)))

    # Build reusable tiles per exact pixel size so neighbouring squares always touch.
    tiles = {}
    for row in range(8):
        for col in range(8):
            sq_design = (
                GRID_LEFT + col * SQUARE_SIZE,
                GRID_TOP + row * SQUARE_SIZE,
                SQUARE_SIZE,
                SQUARE_SIZE,
            )
            sq_px = view.rect(sq_design).move(-board_px.left, -board_px.top)
            is_light = (row + col) % 2 == 0
            tile_key = (is_light, sq_px.size)
            tile = tiles.get(tile_key)
            if tile is None:
                tile = _build_tile(sq_px.size, light_base if is_light else dark_base, is_light)
                tiles[tile_key] = tile
            surf.blit(tile, sq_px.topleft)

    # Crisp antique-gold trimmed bezel around the 8x8 grid.
    bezel = view.u(2)
    grid_rect = grid_px.inflate(bezel * 2, bezel * 2)
    pygame.draw.rect(surf, pal["grid_border"], grid_rect, width=bezel, border_radius=bezel)

    # Rank labels (8 down to 1) cleanly aligned on the left margin.
    for row in range(8):
        cy = gy + row * SQUARE_SIZE + SQUARE_SIZE // 2
        common.draw_text(surf, str(8 - row), 14, pal["coord"], center=(gx - 20, cy), bold=True)

    # File labels (a to h) cleanly aligned directly below the grid.
    file_y = gy + GRID_SIZE + 11
    for col in range(8):
        cx = gx + col * SQUARE_SIZE + SQUARE_SIZE // 2
        common.draw_text(surf, "abcdefgh"[col], 14, pal["coord"], center=(cx, file_y), bold=True)

    return surf


def _get_board_surface():
    """Return the cached chess board backdrop for the active theme and window size."""
    _sync_cache_scale()
    key = common.CURRENT_THEME
    surf = _BOARD_CACHE.get(key)
    if surf is None:
        surf = _build_board_surface(key)
        _BOARD_CACHE[key] = surf
    return surf


def _captured_pieces(board):
    """Return (captured_by_white, captured_by_black, white_lead) from board state."""
    counts = {chess.WHITE: {}, chess.BLACK: {}}
    for piece in board.piece_map().values():
        side = counts[piece.color]
        side[piece.piece_type] = side.get(piece.piece_type, 0) + 1

    # White captures Black pieces; Black captures White pieces.
    by_white = []
    by_black = []
    for piece_type, start_qty in _START_COUNTS:
        missing_black = max(0, start_qty - counts[chess.BLACK].get(piece_type, 0))
        missing_white = max(0, start_qty - counts[chess.WHITE].get(piece_type, 0))
        by_white.extend([piece_type] * missing_black)
        by_black.extend([piece_type] * missing_white)

    white_mat = sum(PIECE_VALUES[p.piece_type] for p in board.piece_map().values() if p.color == chess.WHITE)
    black_mat = sum(PIECE_VALUES[p.piece_type] for p in board.piece_map().values() if p.color == chess.BLACK)
    lead_pawns = (white_mat - black_mat) // 100
    return by_white, by_black, lead_pawns


def _draw_corner_brackets(surface, rect, colour, arm=11, width=3):
    """Draw four sharp corner brackets inside a design rect."""
    px = view.rect(rect)
    arm_px = view.u(arm)
    width_px = view.u(width)
    l, t, r, b = px.left, px.top, px.right - 1, px.bottom - 1
    corners = (
        ((l, t + arm_px), (l, t), (l + arm_px, t)),
        ((r - arm_px, t), (r, t), (r, t + arm_px)),
        ((l, b - arm_px), (l, b), (l + arm_px, b)),
        ((r - arm_px, b), (r, b), (r, b - arm_px)),
    )
    for pts in corners:
        pygame.draw.lines(surface, colour, False, pts, width_px)


def _draw_capture_corners(surface, rect, colour, size=12):
    """Draw four small triangular corner wedges inside a design rect without hiding the piece."""
    px = view.rect(rect)
    inset = view.u(2)
    size_px = view.u(size)
    l, t, r, b = px.left + inset, px.top + inset, px.right - inset, px.bottom - inset
    triangles = (
        ((l, t), (l + size_px, t), (l, t + size_px)),
        ((r, t), (r - size_px, t), (r, t + size_px)),
        ((l, b), (l + size_px, b), (l, b - size_px)),
        ((r, b), (r - size_px, b), (r, b - size_px)),
    )
    for tri in triangles:
        pygame.draw.polygon(surface, colour, tri)


# =============================================================================
# Part 3: Game Class
# =============================================================================

class Game(common.BaseGame):
    """Interactive Chess game inside the Game Hub."""

    TITLE = "Chess"
    HAS_DIFFICULTY = True

    def new_round(self):
        """Reset the chess board and all round state."""
        self.board = chess.Board()
        self.selected_square = None
        self.legal_targets = {}
        self.pending_promotion = None
        self.last_move = None
        self.move_history_san = []
        self.animations = []
        self.anim_captured = None
        self.fading_captures = []
        self._fx_time = 0.0
        self._sq_overlay = None
        self._promo_veil = None
        self.end_reason = ""
        self.message = "White to move. Select a piece."

    def keyboard_targets(self):
        """Return clickable promotion buttons when open, or the 8x8 board grid."""
        if self.over or self.is_ai_turn():
            return []
        if self.pending_promotion is not None:
            rects = self.get_promotion_rects()
            return [[rects[pt].center for pt in PROMOTION_CHOICES if pt in rects]]
        return [
            [square_center(chess.square(col, 7 - row)) for col in range(8)]
            for row in range(8)
        ]

    def _select_square(self, square):
        """Select a piece on square and collect all of its legal target moves."""
        piece = self.board.piece_at(square)
        if piece is None or piece.color != self.board.turn:
            self.selected_square = None
            self.legal_targets = {}
            return False

        targets = {}
        for move in self.board.legal_moves:
            if move.from_square == square:
                targets.setdefault(move.to_square, []).append(move)

        self.selected_square = square
        self.legal_targets = targets
        return True

    def get_promotion_panel_rect(self):
        """Return the bounding pygame.Rect of the promotion picker, or None."""
        if self.pending_promotion is None:
            return None

        _from_sq, to_sq = self.pending_promotion
        box_size = 66
        gap = 8
        pad = 12
        header_h = 42
        panel_w = pad * 2 + 4 * box_size + 3 * gap
        panel_h = header_h + box_size + pad

        target_rect = square_to_rect(to_sq)
        left = target_rect.centerx - panel_w // 2
        left = max(GRID_LEFT + 6, min(left, GRID_LEFT + GRID_SIZE - panel_w - 6))

        if chess.square_rank(to_sq) == 7:
            top = target_rect.bottom + 8
        else:
            top = target_rect.top - panel_h - 8

        return pygame.Rect(left, top, panel_w, panel_h)

    def get_promotion_rects(self):
        """Return a dict mapping each promotion piece type to its clickable Rect."""
        panel = self.get_promotion_panel_rect()
        if panel is None:
            return {}

        box_size = 66
        gap = 8
        pad = 12
        header_h = 42
        rects = {}
        for idx, piece_type in enumerate(PROMOTION_CHOICES):
            x = panel.left + pad + idx * (box_size + gap)
            y = panel.top + header_h
            rects[piece_type] = pygame.Rect(x, y, box_size, box_size)
        return rects

    def _update_status_message(self):
        """Update the side panel message with check status and recent SAN moves."""
        recent = format_recent_moves(self.move_history_san)
        if self.board.is_check():
            self.message = f"Check! {recent}" if recent else "Check!"
        elif recent:
            self.message = f"Moves: {recent}"
        else:
            side = "White" if self.board.turn == chess.WHITE else "Black"
            self.message = f"{side} to move. Select a piece."

    def _apply_move(self, move):
        """Push a legal move onto the board, start piece animations, and check game end."""
        san = self.board.san(move)
        is_capture = self.board.is_capture(move)
        is_castling = self.board.is_castling(move)
        is_en_passant = self.board.is_en_passant(move)
        moving_piece = self.board.piece_at(move.from_square)

        # Keep the captured piece visible until the moving piece arrives.
        self.anim_captured = None
        if is_en_passant:
            cap_sq = chess.square(
                chess.square_file(move.to_square),
                chess.square_rank(move.from_square),
            )
            cap_piece = self.board.piece_at(cap_sq)
            if cap_piece is not None:
                self.anim_captured = (cap_piece, cap_sq)
        elif is_capture:
            cap_piece = self.board.piece_at(move.to_square)
            if cap_piece is not None:
                self.anim_captured = (cap_piece, move.to_square)

        # Record rook animation info before castling moves it.
        rook_anim_info = None
        if is_castling:
            rank = chess.square_rank(move.from_square)
            if chess.square_file(move.to_square) == 6:
                rook_from = chess.square(7, rank)
                rook_to = chess.square(5, rank)
            else:
                rook_from = chess.square(0, rank)
                rook_to = chess.square(3, rank)
            rook_piece = self.board.piece_at(rook_from)
            if rook_piece is not None:
                rook_anim_info = (rook_piece, rook_from, rook_to)

        self.board.push(move)
        self.last_move = move
        self.move_history_san.append(san)

        # Build slide animations for the moving piece (and rook when castling).
        self.animations = []
        if moving_piece is not None:
            tween = common.Tween(
                square_center(move.from_square),
                square_center(move.to_square),
                ANIM_DURATION,
            )
            self.animations.append((moving_piece, move.to_square, tween))
        if rook_anim_info is not None:
            rook_piece, rook_from, rook_to = rook_anim_info
            rook_tween = common.Tween(
                square_center(rook_from),
                square_center(rook_to),
                ANIM_DURATION,
            )
            self.animations.append((rook_piece, rook_to, rook_tween))

        sounds.play("capture" if is_capture else "move")
        self.current = 0 if self.board.turn == chess.WHITE else 1

        outcome = check_game_outcome(self.board)
        if outcome is not None:
            winner, reason = outcome
            self.end_reason = reason
            self.message = f"{reason} ({san})"
            self.finish(winner)
        else:
            self._update_status_message()

    def handle_board_event(self, event):
        """Handle clicks on the chess board and the promotion picker."""
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        if self.animations or self.is_ai_turn() or self.ai.busy:
            return

        # Handle promotion picker first if it is open.
        if self.pending_promotion is not None:
            from_sq, to_sq = self.pending_promotion
            for piece_type, rect in self.get_promotion_rects().items():
                if rect.collidepoint(event.pos):
                    move = chess.Move(from_sq, to_sq, promotion=piece_type)
                    self.pending_promotion = None
                    self.selected_square = None
                    self.legal_targets = {}
                    if move in self.board.legal_moves:
                        self._apply_move(move)
                    return

            # Clicking outside the four choices cancels the promotion move.
            self.pending_promotion = None
            self.selected_square = None
            self.legal_targets = {}
            sounds.play("click")
            return

        clicked_square = pos_to_square(event.pos)
        if clicked_square is None:
            self.selected_square = None
            self.legal_targets = {}
            return

        # If a piece is selected and the user clicks a legal target square, move it.
        if self.selected_square is not None and clicked_square in self.legal_targets:
            moves = self.legal_targets[clicked_square]
            if len(moves) > 1 or moves[0].promotion is not None:
                self.pending_promotion = (self.selected_square, clicked_square)
                sounds.play("click")
                return
            self.selected_square = None
            self.legal_targets = {}
            self._apply_move(moves[0])
            return

        # Clicking the already-selected square deselects it.
        if clicked_square == self.selected_square:
            self.selected_square = None
            self.legal_targets = {}
            sounds.play("click")
            return

        # Otherwise try to select a piece belonging to the side to move.
        if self._select_square(clicked_square):
            sounds.play("click")

    def update_game(self, dt):
        """Advance slide animations, fading captures, and the background AI."""
        self._fx_time += max(0.0, dt)

        if self.fading_captures:
            if motion.is_reduced():
                self.fading_captures.clear()
            else:
                remaining = []
                for entry in self.fading_captures:
                    entry[2] += dt
                    if entry[2] < CAPTURE_FADE_TIME:
                        remaining.append(entry)
                self.fading_captures = remaining

        if self.animations:
            for _piece, _dest, tween in self.animations:
                tween.update(dt)
            if all(tween.done for _piece, _dest, tween in self.animations):
                if self.anim_captured is not None and not motion.is_reduced():
                    cap_piece, cap_sq = self.anim_captured
                    self.fading_captures.append([cap_piece, square_center(cap_sq), 0.0])
                self.animations = []
                self.anim_captured = None
            return

        if self.over:
            return

        if self.is_ai_turn():
            if not self.ai.busy:
                limit = AI_TIME_HARD if self.difficulty == common.HARD else AI_TIME_EASY
                self.ai.start(
                    choose_ai_move,
                    self.board.copy(),
                    self.difficulty,
                    time_limit=limit,
                )
            else:
                move = self.ai.poll()
                if move is not None and move in self.board.legal_moves:
                    self._apply_move(move)

    # --- Drawing ---

    def _get_sq_overlay(self, size):
        """Return the reusable square overlay Surface resized to exact pixel size."""
        if self._sq_overlay is None or self._sq_overlay.get_size() != size:
            self._sq_overlay = pygame.Surface(size, pygame.SRCALPHA)
        return self._sq_overlay

    def _fill_square_tint(self, surface, square, rgba):
        """Blit a translucent wash over one square using a reusable surface."""
        px = view.rect(square_to_rect(square))
        overlay = self._get_sq_overlay(px.size)
        overlay.fill(rgba)
        surface.blit(overlay, px.topleft)

    def _draw_captured_trays(self, surface, pal):
        """Draw captured pieces and material lead cleanly in the top and bottom trays."""
        by_white, by_black, white_lead = _captured_pieces(self.board)

        # Top tray: White pieces captured by Black; Bottom tray: Black pieces captured by White.
        trays = (
            (by_black, chess.WHITE, 111, -white_lead),
            (by_white, chess.BLACK, 669, white_lead),
        )
        mini_size = 25
        for pieces, colour, center_y, lead in trays:
            if not pieces and lead <= 0:
                continue
            step = 20 if len(pieces) <= 10 else 16
            x = GRID_LEFT + 18
            for pt in pieces:
                draw_piece(surface, chess.Piece(pt, colour), (x, center_y), size=mini_size)
                x += step
            if lead > 0:
                badge_x = max(x + 12, GRID_LEFT + 24)
                if badge_x < GRID_LEFT + GRID_SIZE - 26:
                    common.draw_text(
                        surface,
                        f"+{lead}",
                        14,
                        pal["accent"],
                        center=(badge_x, center_y),
                        bold=True,
                    )

    def _draw_square_markers(self, surface, pal):
        """Draw refined last-move, selection, hover, check, and checkmate markers."""
        hover_sq = None
        if not self.over and not self.is_ai_turn() and not self.animations and self.pending_promotion is None:
            hover_sq = pos_to_square(view.mouse())

        # Last move: warm antique-gold wash + distinct corner marks (not colour alone).
        if self.last_move is not None:
            from_sq = self.last_move.from_square
            to_sq = self.last_move.to_square
            self._fill_square_tint(surface, from_sq, pal["last_fill"])
            self._fill_square_tint(surface, to_sq, pal["last_fill"])
            from_rect = square_to_rect(from_sq).inflate(-6, -6)
            pygame.draw.rect(surface, pal["last_edge"], view.rect(from_rect), width=view.u(1), border_radius=view.u(2))
            _draw_corner_brackets(surface, square_to_rect(to_sq).inflate(-4, -4), pal["last_edge"], arm=9, width=2)

        # Selected square: subtle sage-mint wash + crisp corner brackets.
        if self.selected_square is not None and not self.over:
            self._fill_square_tint(surface, self.selected_square, pal["select_fill"])
            _draw_corner_brackets(
                surface,
                square_to_rect(self.selected_square).inflate(-4, -4),
                pal["select_edge"],
                arm=10,
                width=2,
            )

        # Subtle hover cue on a selectable piece or legal target.
        if hover_sq is not None and hover_sq != self.selected_square:
            hovered_piece = self.board.piece_at(hover_sq)
            if hover_sq in self.legal_targets or (hovered_piece is not None and hovered_piece.color == self.board.turn):
                rect = square_to_rect(hover_sq).inflate(-3, -3)
                pygame.draw.rect(surface, pal["accent"], view.rect(rect), width=view.u(1), border_radius=view.u(3))

        # King in check: radial crimson glow (quantized alpha for cache hits) + beveled danger frame.
        if self.board.is_check():
            king_sq = self.board.king(self.board.turn)
            if king_sq is not None:
                king_rect = square_to_rect(king_sq)
                pulse = 0.85 if motion.is_reduced() else (0.70 + 0.30 * math.sin(self._fx_time * 5.0))
                glow_alpha = int(round((155 * pulse) / 20.0)) * 20
                halo = effects.glow(view.u(int(SQUARE_SIZE * 0.62)), pal["check"], alpha=glow_alpha)
                surface.blit(halo, halo.get_rect(center=view.at(king_rect.center)))
                self._fill_square_tint(surface, king_sq, (*pal["check"], 65))
                _draw_corner_brackets(surface, king_rect.inflate(-4, -4), pal["check"], arm=12, width=3)

        # Winning moment: crown the victorious king with a warm antique-gold halo.
        if self.over and self.winner is not None:
            win_color = chess.WHITE if self.winner == 0 else chess.BLACK
            win_king_sq = self.board.king(win_color)
            if win_king_sq is not None:
                center_px = view.at(square_center(win_king_sq))
                halo = effects.glow(view.u(int(SQUARE_SIZE * 0.64)), pal["accent"], alpha=120)
                surface.blit(halo, halo.get_rect(center=center_px))
                pygame.draw.aacircle(surface, pal["accent"], center_px, view.u(SQUARE_SIZE // 2 - 3), width=view.u(2))

    def _draw_legal_highlights(self, surface, pal):
        """Draw distinct dots for quiet moves and corner wedges for captures."""
        if self.selected_square is None or self.pending_promotion is not None or self.over:
            return

        hover_sq = pos_to_square(view.mouse())
        for target_sq, moves in self.legal_targets.items():
            rect = square_to_rect(target_sq)
            is_hovered = target_sq == hover_sq
            if self.board.is_capture(moves[0]):
                col = pal["capture"]
                _draw_capture_corners(surface, rect, col, size=14 if is_hovered else 11)
                pygame.draw.rect(
                    surface,
                    col,
                    view.rect(rect.inflate(-4, -4)),
                    width=view.u(2 if is_hovered else 1),
                    border_radius=view.u(3),
                )
            else:
                col = pal["legal"]
                dot_r = 9 if is_hovered else 7
                # Refined translucent dot with soft rim so quiet legal moves stay subtle.
                px = view.rect(rect)
                overlay = self._get_sq_overlay(px.size)
                overlay.fill((0, 0, 0, 0))
                mid = (px.width // 2, px.height // 2)
                pygame.draw.aacircle(overlay, (14, 18, 28, 120), mid, view.u(dot_r + 2))
                pygame.draw.aacircle(overlay, (*col, 215 if is_hovered else 180), mid, view.u(dot_r))
                if is_hovered:
                    pygame.draw.aacircle(overlay, (*col, 225), mid, view.u(dot_r + 6), width=view.u(2))
                surface.blit(overlay, px.topleft)

    def _draw_pieces(self, surface):
        """Draw shrinking captures, stationary pieces, and lifted sliding pieces."""
        hidden_squares = {dest_sq for _piece, dest_sq, _tween in self.animations}
        piece_px = view.u(SQUARE_SIZE)
        min_side = view.u(4)

        # Captured piece still waiting on square until the attacker lands.
        if self.anim_captured is not None:
            cap_piece, cap_sq = self.anim_captured
            draw_piece(surface, cap_piece, square_center(cap_sq), SQUARE_SIZE)

        # Captured pieces shrinking and fading smoothly after landing.
        for cap_piece, cap_center, elapsed in self.fading_captures:
            t = motion.ease_out(elapsed / CAPTURE_FADE_TIME)
            img = _get_piece_surface(cap_piece, piece_px)
            scale = max(0.35, 1.0 - 0.55 * t)
            w = max(min_side, int(round(img.get_width() * scale)))
            h = max(min_side, int(round(img.get_height() * scale)))
            shrunk = pygame.transform.smoothscale(img, (w, h))
            shrunk.set_alpha(max(0, int(255 * (1.0 - t))))
            surface.blit(shrunk, shrunk.get_rect(center=view.at(cap_center)))

        # Stationary pieces (selected piece lifts slightly unless reduced motion).
        for square, piece in self.board.piece_map().items():
            if square in hidden_squares:
                continue
            cx, cy = square_center(square)
            if square == self.selected_square and not self.over and not motion.is_reduced():
                shadow = _get_lift_shadow(piece_px)
                surface.blit(shadow, shadow.get_rect(center=view.at((cx + 2, cy + 20))))
                draw_piece(surface, piece, (cx, cy - 4), SQUARE_SIZE)
            else:
                draw_piece(surface, piece, (cx, cy), SQUARE_SIZE)

        # Sliding pieces: smooth lift arc + grounded shadow, direct slide when reduced.
        for piece, _dest_sq, tween in self.animations:
            px, py = tween.value
            if motion.is_reduced():
                draw_piece(surface, piece, (px, py), SQUARE_SIZE)
            else:
                raw_t = min(1.0, tween.elapsed / max(1e-6, tween.duration))
                arc = math.sin(math.pi * raw_t)
                lift = arc * 14.0
                scale = 1.0 + 0.06 * arc
                shadow = _get_lift_shadow(piece_px)
                shadow_copy = shadow.copy()
                shadow_copy.set_alpha(max(45, int(130 - lift * 3)))
                sh_x, sh_y = view.pt((px + lift * 0.25, py + 21))
                surface.blit(shadow_copy, shadow_copy.get_rect(center=(int(sh_x), int(sh_y))))

                img = _get_piece_surface(piece, piece_px)
                w = max(min_side, int(round(img.get_width() * scale)))
                h = max(min_side, int(round(img.get_height() * scale)))
                scaled = pygame.transform.smoothscale(img, (w, h))
                surface.blit(scaled, scaled.get_rect(center=view.at((px, py - lift))))

    def _draw_promotion_picker(self, surface, pal):
        """Draw the redesigned elevated promotion picker when a pawn reaches rank 1/8."""
        panel = self.get_promotion_panel_rect()
        if panel is None:
            return

        board_px = view.rect(common.BOARD_AREA)
        if self._promo_veil is None or self._promo_veil.get_size() != board_px.size:
            self._promo_veil = pygame.Surface(board_px.size, pygame.SRCALPHA)
            self._promo_veil.fill((6, 9, 16, 135))
        surface.blit(self._promo_veil, board_px.topleft)
        effects.draw_card(surface, panel, common.SURFACE, radius=14, elevation=2)
        if common.CURRENT_THEME == "contrast":
            pygame.draw.rect(surface, common.BORDER, view.rect(panel), width=view.u(2), border_radius=view.u(14))

        # Thin antique-gold top accent bar matching BaseGame card styling.
        bar = pygame.Rect(panel.left + 16, panel.top + 8, panel.width - 32, 3)
        pygame.draw.rect(surface, pal["accent"], view.rect(bar), border_radius=view.u(2))
        common.draw_text(
            surface,
            "Promote pawn to",
            14,
            common.TEXT,
            center=(panel.centerx, panel.top + 25),
            bold=True,
        )

        mouse_pos = view.mouse()
        colour = self.board.turn
        tile_radius = view.u(10)
        for piece_type, rect in self.get_promotion_rects().items():
            hovered = rect.collidepoint(mouse_pos)
            tile_col = effects.lighter(common.SURFACE_LIGHT, 0.14) if hovered else common.SURFACE_LIGHT
            tile_px = view.rect(rect)
            grad = effects.vertical_gradient(
                tile_px.size,
                effects.lighter(tile_col, 0.06),
                effects.darker(tile_col, 0.08),
                radius=tile_radius,
            )
            surface.blit(grad, tile_px.topleft)
            border_col = pal["accent"] if hovered else common.BORDER
            pygame.draw.rect(surface, border_col, tile_px, width=view.u(2 if hovered else 1), border_radius=tile_radius)
            draw_piece(surface, chess.Piece(piece_type, colour), rect.center, size=rect.width - 8)

    def draw_board(self, surface):
        """Draw the tournament board, captured trays, highlights, pieces, and picker."""
        pal = _chess_palette()
        surface.blit(_get_board_surface(), view.rect(common.BOARD_AREA).topleft)
        self._draw_captured_trays(surface, pal)
        self._draw_square_markers(surface, pal)
        self._draw_pieces(surface)
        self._draw_legal_highlights(surface, pal)
        self._draw_promotion_picker(surface, pal)
