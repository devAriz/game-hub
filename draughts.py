"""English Draughts (Checkers) for Game Hub.

Part 1: Board setup, move rules, win/draw checks, and minimax AI.
Part 2: Game(BaseGame) for mouse input, step-by-step animation, and drawing.
"""

import pygame
import common
import sounds

# ============================================================================
# Part 1: Rules and AI (no pygame drawing, easy to test without a window)
# ============================================================================

BOARD_SIZE = 8
SQUARE_SIZE = common.BOARD_AREA.width // BOARD_SIZE  # 600 // 8 = 75 design units

# Piece codes stored in the 8x8 board list.
EMPTY = 0
P1_MAN = 1    # Player 1 (bottom, dark pieces, moves up toward row 0)
P1_KING = 2
P2_MAN = 3    # Player 2 / Computer (top, light pieces, moves down toward row 7)
P2_KING = 4

# 40 moves by each player (80 half-moves) without a capture or man moving is a draw.
DRAW_MOVE_LIMIT = 40
DRAW_PLY_LIMIT = DRAW_MOVE_LIMIT * 2

# AI search settings.
EASY_DEPTH = 2
HARD_DEPTH = 7
AI_TIME_LIMIT = 2.0
WIN_SCORE = 100000
INF = 1000000

# Diagonal step directions: (row_change, col_change).
UP_DIRS = ((-1, -1), (-1, 1))
DOWN_DIRS = ((1, -1), (1, 1))
ALL_DIRS = ((-1, -1), (-1, 1), (1, -1), (1, 1))


def is_dark_square(row, col):
    """Return True if (row, col) is a playable dark square."""
    return (row + col) % 2 == 1


def in_bounds(row, col):
    """Return True if (row, col) lies on the 8x8 board."""
    return 0 <= row < BOARD_SIZE and 0 <= col < BOARD_SIZE


def piece_owner(piece):
    """Return 0 for Player 1 pieces, 1 for Player 2 pieces, or None if empty."""
    if piece in (P1_MAN, P1_KING):
        return 0
    if piece in (P2_MAN, P2_KING):
        return 1
    return None


def is_king(piece):
    """Return True if piece is a king."""
    return piece in (P1_KING, P2_KING)


def move_directions(piece):
    """Return the allowed diagonal directions for a piece."""
    if piece == P1_MAN:
        return UP_DIRS
    if piece == P2_MAN:
        return DOWN_DIRS
    if piece in (P1_KING, P2_KING):
        return ALL_DIRS
    return ()


def create_board():
    """Build the starting 8x8 draughts board on dark squares only."""
    board = [[EMPTY for _ in range(BOARD_SIZE)] for _ in range(BOARD_SIZE)]
    for row in range(3):
        for col in range(BOARD_SIZE):
            if is_dark_square(row, col):
                board[row][col] = P2_MAN
    for row in range(5, 8):
        for col in range(BOARD_SIZE):
            if is_dark_square(row, col):
                board[row][col] = P1_MAN
    return board


def copy_board(board):
    """Return an independent copy of an 8x8 board."""
    return [row[:] for row in board]


def count_pieces(board, player):
    """Count how many pieces player (0 or 1) has left on the board."""
    total = 0
    for row in board:
        for piece in row:
            if piece_owner(piece) == player:
                total += 1
    return total


def position_key(board, player):
    """Return a hashable key for repetition checking (board plus side to move)."""
    return (tuple(tuple(row) for row in board), player)


def is_capture_move(move):
    """Return True if move jumps over at least one opponent piece."""
    return len(move) >= 2 and abs(move[1][0] - move[0][0]) == 2


def _is_crowning_row(piece, row):
    """Return True if a man reaching row gets promoted to a king."""
    return (piece == P1_MAN and row == 0) or (piece == P2_MAN and row == BOARD_SIZE - 1)


def _find_captures_from(board, row, col, piece, start_pos, jumped):
    """Recursively find all complete capture paths starting from (row, col).

    A move is a list of visited squares [(r0, c0), (r1, c1), ...].
    Multi-jumps must continue until no further jump is possible, a piece cannot
    be jumped twice, and a man that reaches its crowning row stops immediately.
    """
    owner = piece_owner(piece)
    opponent = 1 - owner
    paths = []

    for dr, dc in move_directions(piece):
        mid_r, mid_c = row + dr, col + dc
        end_r, end_c = row + 2 * dr, col + 2 * dc

        if not in_bounds(end_r, end_c):
            continue
        if (mid_r, mid_c) in jumped:
            continue
        if piece_owner(board[mid_r][mid_c]) != opponent:
            continue

        # The landing square must be empty (or the piece's own original square).
        landing = board[end_r][end_c]
        if landing != EMPTY and (end_r, end_c) != start_pos:
            continue

        # If a man lands on its last row, it is crowned and the turn stops here.
        if _is_crowning_row(piece, end_r):
            paths.append([(row, col), (end_r, end_c)])
            continue

        # Otherwise look for further jumps from the new square.
        next_jumped = jumped | {(mid_r, mid_c)}
        more_paths = _find_captures_from(board, end_r, end_c, piece, start_pos, next_jumped)
        if more_paths:
            for tail in more_paths:
                paths.append([(row, col)] + tail)
        else:
            paths.append([(row, col), (end_r, end_c)])

    return paths


def _find_simple_moves_from(board, row, col, piece):
    """Find all non-capturing one-step diagonal moves for the piece at (row, col)."""
    moves = []
    for dr, dc in move_directions(piece):
        nr, nc = row + dr, col + dc
        if in_bounds(nr, nc) and board[nr][nc] == EMPTY:
            moves.append([(row, col), (nr, nc)])
    return moves


def get_legal_moves(board, player):
    """Return all legal moves for player (0 or 1).

    If any capture is available, only capture moves are returned.
    Each move is a list of visited squares [(r0, c0), (r1, c1), ...].
    """
    captures = []
    simple_moves = []

    for row in range(BOARD_SIZE):
        for col in range(BOARD_SIZE):
            piece = board[row][col]
            if piece_owner(piece) != player:
                continue

            piece_captures = _find_captures_from(board, row, col, piece, (row, col), frozenset())
            if piece_captures:
                captures.extend(piece_captures)
            elif not captures:
                simple_moves.extend(_find_simple_moves_from(board, row, col, piece))

    return captures if captures else simple_moves


def apply_move(board, move):
    """Return a new board after applying a legal move (list of visited squares)."""
    new_board = copy_board(board)
    start_r, start_c = move[0]
    piece = new_board[start_r][start_c]
    new_board[start_r][start_c] = EMPTY

    # Remove every jumped piece along the path.
    for i in range(len(move) - 1):
        r1, c1 = move[i]
        r2, c2 = move[i + 1]
        if abs(r2 - r1) == 2:
            new_board[(r1 + r2) // 2][(c1 + c2) // 2] = EMPTY

    end_r, end_c = move[-1]
    if piece == P1_MAN and end_r == 0:
        piece = P1_KING
    elif piece == P2_MAN and end_r == BOARD_SIZE - 1:
        piece = P2_KING

    new_board[end_r][end_c] = piece
    return new_board


def get_winner(board, player_to_move):
    """Return the winning player (0 or 1) if player_to_move has lost, else None.

    A player loses if they have no pieces left or no legal moves on their turn.
    """
    if count_pieces(board, player_to_move) == 0:
        return 1 - player_to_move
    if not get_legal_moves(board, player_to_move):
        return 1 - player_to_move
    return None


def is_draw(position_counts, key, no_progress_plies):
    """Return True if the game is drawn by threefold repetition or 40-move rule."""
    if position_counts is not None and position_counts.get(key, 0) >= 3:
        return True
    if no_progress_plies >= DRAW_PLY_LIMIT:
        return True
    return False


def check_game_result(board, player_to_move, position_counts=None, no_progress_plies=0):
    """Check whether the game has ended for player_to_move.

    Returns ("win", winner), ("draw", None), or (None, None) if still playing.
    """
    winner = get_winner(board, player_to_move)
    if winner is not None:
        return ("win", winner)
    key = position_key(board, player_to_move)
    if is_draw(position_counts, key, no_progress_plies):
        return ("draw", None)
    return (None, None)


# --- AI evaluation and alpha-beta search ---

def evaluate_board(board, ai_player):
    """Score the board from ai_player's viewpoint.

    Counts men, kings, forward advancement, central squares, and back-row defence.
    """
    score = 0
    for row in range(BOARD_SIZE):
        for col in range(BOARD_SIZE):
            piece = board[row][col]
            if piece == EMPTY:
                continue

            owner = piece_owner(piece)
            if is_king(piece):
                value = 180
            else:
                # Base man value plus forward progress toward crowning.
                advance = (BOARD_SIZE - 1 - row) if owner == 0 else row
                value = 100 + advance * 4
                # Bonus for keeping a man guarding the home back row.
                if (owner == 0 and row == BOARD_SIZE - 1) or (owner == 1 and row == 0):
                    value += 12

            # Bonus for controlling the central 4x4 region of the board.
            if 2 <= row <= 5 and 2 <= col <= 5:
                value += 10

            if owner == ai_player:
                score += value
            else:
                score -= value
    return score


def order_moves(board, moves):
    """Order moves so captures, longer jumps, crownings, and centre moves are tried first."""
    def move_priority(move):
        capture_count = (len(move) - 1) if is_capture_move(move) else 0
        piece = board[move[0][0]][move[0][1]]
        end_r, end_c = move[-1]
        crowns = 1 if _is_crowning_row(piece, end_r) else 0
        centre = 1 if (2 <= end_r <= 5 and 2 <= end_c <= 5) else 0
        return (capture_count, crowns, centre)

    return sorted(moves, key=move_priority, reverse=True)


def alpha_beta(board, depth, alpha, beta, maximizing, ai_player, stop=None):
    """Minimax search with alpha-beta pruning.

    Calls stop() at every node and raises SearchStopped if time runs out
    or the search is cancelled.
    """
    if stop is not None and stop():
        raise common.SearchStopped()

    turn = ai_player if maximizing else (1 - ai_player)
    moves = get_legal_moves(board, turn)

    # Terminal state: side to move has no legal moves, so they lose.
    if not moves:
        return (-WIN_SCORE - depth) if maximizing else (WIN_SCORE + depth)

    if depth == 0:
        return evaluate_board(board, ai_player)

    ordered = order_moves(board, moves)

    if maximizing:
        best_score = -INF
        for move in ordered:
            next_board = apply_move(board, move)
            score = alpha_beta(next_board, depth - 1, alpha, beta, False, ai_player, stop)
            if score > best_score:
                best_score = score
            if best_score > alpha:
                alpha = best_score
            if beta <= alpha:
                break
        return best_score

    best_score = INF
    for move in ordered:
        next_board = apply_move(board, move)
        score = alpha_beta(next_board, depth - 1, alpha, beta, True, ai_player, stop)
        if score < best_score:
            best_score = score
        if best_score < beta:
            beta = best_score
        if beta <= alpha:
            break
    return best_score


def choose_ai_move(board, ai_player, difficulty, stop=None):
    """Choose a legal move using iterative-deepening alpha-beta on a board copy."""
    work_board = copy_board(board)
    moves = get_legal_moves(work_board, ai_player)
    if not moves:
        return None

    ordered = order_moves(work_board, moves)
    best_move = ordered[0]  # Always have a legal fallback move ready.
    if len(ordered) == 1:
        return best_move

    max_depth = EASY_DEPTH if difficulty == common.EASY else HARD_DEPTH

    for depth in range(1, max_depth + 1):
        # Try the previous depth's best move first to improve pruning.
        if best_move in ordered:
            ordered = [best_move] + [m for m in ordered if m != best_move]

        try:
            iter_best_move = ordered[0]
            iter_best_score = -INF
            alpha = -INF

            for move in ordered:
                if stop is not None and stop():
                    raise common.SearchStopped()
                next_board = apply_move(work_board, move)
                score = alpha_beta(next_board, depth - 1, alpha, INF, False, ai_player, stop)
                if score > iter_best_score:
                    iter_best_score = score
                    iter_best_move = move
                if score > alpha:
                    alpha = score

            best_move = iter_best_move
            # Stop early if a forced win has already been found.
            if iter_best_score >= WIN_SCORE:
                break
        except common.SearchStopped:
            # Keep the best move from the last completed depth.
            break

    return best_move


# ============================================================================
# Part 2: Pygame UI and Game(BaseGame)
# ============================================================================

import math
import effects
import motion
import view

# Animation durations (kept brisk and within one third of the original timings).
STEP_ANIM_TIME = 0.20
CAPTURE_FADE_TIME = 0.22
PIECE_RADIUS = 25

# Caches for pre-rendered board, pieces, crown, and soft markers (rebuilt per theme/size).
_BOARD_CACHE = {}
_PIECE_CACHE = {}
_CROWN_CACHE = {}
_SHADOW_CACHE = {}
_CACHE_VIEW = None


def _sync_cache_scale():
    """Drop cached pictures when the window size or scale changes so memory stays bounded."""
    global _CACHE_VIEW
    current_view = (view.size, view.scale)
    if _CACHE_VIEW != current_view:
        _BOARD_CACHE.clear()
        _PIECE_CACHE.clear()
        _CROWN_CACHE.clear()
        _SHADOW_CACHE.clear()
        _CACHE_VIEW = current_view


def _draughts_palette():
    """Return theme-aware board and marker colours read fresh at draw time."""
    accent = (255, 107, 74)  # Terracotta accent from theme.GAME_INFO["draughts"]
    if common.CURRENT_THEME == "contrast":
        return {
            "light_sq": (214, 222, 234),
            "dark_sq": (24, 30, 44),
            "seam": (96, 112, 140),
            "trim": effects.lighter(accent, 0.20),
            "last_fill": (255, 226, 72, 46),
            "last_edge": common.HIGHLIGHT,
            "select_fill": (255, 226, 72, 54),
            "select_edge": common.HIGHLIGHT,
            "legal": common.LEGAL_MOVE,
            "forced": effects.lighter(accent, 0.16),
            "win_ring": common.HIGHLIGHT,
        }
    return {
        "light_sq": (166, 176, 192),
        "dark_sq": (36, 44, 62),
        "seam": (24, 30, 44),
        "trim": effects.mix(common.BORDER, accent, 0.42),
        "last_fill": (232, 196, 106, 36),
        "last_edge": (232, 196, 106),
        "select_fill": (250, 204, 21, 44),
        "select_edge": common.HIGHLIGHT,
        "legal": common.LEGAL_MOVE,
        "forced": accent,
        "win_ring": (232, 196, 106),
    }


def _build_tile(tile_size, base_colour, is_dark):
    """Build one light or dark slate tile of exact pixel size tile_size."""
    tw, th = tile_size
    if is_dark:
        tile = effects.vertical_gradient(
            tile_size,
            effects.lighter(base_colour, 0.06),
            effects.darker(base_colour, 0.07),
        ).copy()
    else:
        tile = effects.vertical_gradient(
            tile_size,
            effects.lighter(base_colour, 0.05),
            effects.darker(base_colour, 0.05),
        ).copy()

    thin = view.u(1)
    # Subtle stone/slate horizontal grain lines (low contrast so board stays calm).
    for y in range(6, SQUARE_SIZE, 11):
        py = view.u(y)
        if py >= th:
            continue
        if is_dark:
            shade = effects.lighter(base_colour, 0.04) if (y // 11) % 2 == 0 else effects.darker(base_colour, 0.04)
        else:
            shade = effects.darker(base_colour, 0.03) if (y // 11) % 2 == 0 else effects.lighter(base_colour, 0.03)
        pygame.draw.line(tile, shade, (0, py), (tw - 1, py), thin)

    # Fine bevel edge on each tile: light catch on top-left, quiet shadow on bottom-right.
    if is_dark:
        pygame.draw.line(tile, effects.darker(base_colour, 0.25), (0, 0), (tw - 1, 0), thin)
        pygame.draw.line(tile, effects.darker(base_colour, 0.20), (0, 0), (0, th - 1), thin)
        pygame.draw.line(tile, effects.lighter(base_colour, 0.10), (0, th - 1), (tw - 1, th - 1), thin)
    else:
        pygame.draw.line(tile, effects.lighter(base_colour, 0.14), (0, 0), (tw - 1, 0), thin)
        pygame.draw.line(tile, effects.lighter(base_colour, 0.10), (0, 0), (0, th - 1), thin)
    return tile


def _build_board_surface(theme_name):
    """Pre-render the fine slate draughts board once per theme and window size."""
    pal = _draughts_palette()
    board_px = view.rect(common.BOARD_AREA)
    board_surf = pygame.Surface(board_px.size, pygame.SRCALPHA)

    light_base = pal["light_sq"]
    dark_base = pal["dark_sq"]

    # Build reusable tiles per pixel size (edges are rounded so neighbouring squares always touch).
    tiles = {}
    for row in range(BOARD_SIZE):
        for col in range(BOARD_SIZE):
            sq_design = (
                common.BOARD_AREA.left + col * SQUARE_SIZE,
                common.BOARD_AREA.top + row * SQUARE_SIZE,
                SQUARE_SIZE,
                SQUARE_SIZE,
            )
            sq_px = view.rect(sq_design).move(-board_px.left, -board_px.top)
            dark = is_dark_square(row, col)
            tile_key = (dark, sq_px.size)
            tile = tiles.get(tile_key)
            if tile is None:
                tile = _build_tile(sq_px.size, dark_base if dark else light_base, dark)
                tiles[tile_key] = tile
            board_surf.blit(tile, sq_px.topleft)

    # Crisp tile seams in High Contrast mode for extra readability.
    if theme_name == "contrast":
        thin = view.u(1)
        for i in range(1, BOARD_SIZE):
            sx = view.at((common.BOARD_AREA.left + i * SQUARE_SIZE, common.BOARD_AREA.top))[0] - board_px.left
            sy = view.at((common.BOARD_AREA.left, common.BOARD_AREA.top + i * SQUARE_SIZE))[1] - board_px.top
            pygame.draw.line(board_surf, pal["seam"], (sx, 0), (sx, board_px.height), thin)
            pygame.draw.line(board_surf, pal["seam"], (0, sy), (board_px.width, sy), thin)

    # Clip the board cleanly to rounded corners matching BaseGame's outer frame.
    radius = view.u(10)
    mask = effects.vertical_gradient(board_px.size, (255, 255, 255), (255, 255, 255), radius=radius)
    board_surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)

    # Subtle outer frame border tinted gently with the game's terracotta accent.
    pygame.draw.rect(
        board_surf,
        pal["trim"],
        (0, 0, board_px.width, board_px.height),
        width=view.u(2),
        border_radius=radius,
    )
    return board_surf


def _get_board_surface():
    """Return the cached board surface for the active theme and window size."""
    _sync_cache_scale()
    key = common.CURRENT_THEME
    surf = _BOARD_CACHE.get(key)
    if surf is None:
        surf = _build_board_surface(common.CURRENT_THEME)
        _BOARD_CACHE[key] = surf
    return surf


def _get_crown_surface():
    """Build and cache a 4x supersampled antique-gold crown for king pieces."""
    _sync_cache_scale()
    key = common.CURRENT_THEME
    cached = _CROWN_CACHE.get(key)
    if cached is not None:
        return cached

    out_w, out_h = view.u(34), view.u(24)
    scale = 4 * view.scale
    big_w, big_h = out_w * 4, out_h * 4
    big = pygame.Surface((big_w, big_h), pygame.SRCALPHA)
    cx = big_w // 2
    cy = big_h // 2 + view.u(4)

    gold = (242, 206, 114) if common.CURRENT_THEME != "contrast" else (255, 224, 92)
    gold_light = effects.lighter(gold, 0.32)
    gold_dark = effects.darker(gold, 0.34)
    outline = (34, 24, 12)

    def pt(dx, dy):
        return (int(round(cx + dx * scale)), int(round(cy + dy * scale)))

    # Three-peak imperial crown silhouette.
    body_pts = [
        pt(-11.5, 5.5),
        pt(-13.5, -5.5),
        pt(-5.5, 0.0),
        pt(0.0, -8.5),
        pt(5.5, 0.0),
        pt(13.5, -5.5),
        pt(11.5, 5.5),
    ]
    # Soft shadow behind crown so it sits crisply on both P1 and P2 pieces.
    sh_dx, sh_dy = view.u(4), view.u(6)
    shadow_pts = [(x + sh_dx, y + sh_dy) for x, y in body_pts]
    pygame.draw.polygon(big, (0, 0, 0, 120), shadow_pts)

    pygame.draw.polygon(big, gold, body_pts)

    # Top-left bright sheen on the left half of the crown, shaded right half.
    left_sheen = [pt(-11.5, 5.5), pt(-13.5, -5.5), pt(-5.5, 0.0), pt(0.0, -8.5), pt(0.0, 5.5)]
    right_shade = [pt(0.0, -8.5), pt(5.5, 0.0), pt(13.5, -5.5), pt(11.5, 5.5), pt(0.0, 5.5)]
    pygame.draw.polygon(big, gold_light, left_sheen)
    pygame.draw.polygon(big, effects.mix(gold, gold_dark, 0.45), right_shade)
    body_outline_w = max(1, int(round(scale)) + view.u(2))
    pygame.draw.polygon(big, outline, body_pts, width=body_outline_w)

    # Crown band at the bottom.
    band_tl = pt(-11.5, 4.5)
    band = pygame.Rect(band_tl[0], band_tl[1], max(1, int(23 * scale)), max(1, int(4.2 * scale)))
    band_rad = max(1, int(round(2 * scale)))
    band_outline_w = max(1, int(round(scale)) + view.u(1))
    pygame.draw.rect(big, gold_dark, band, border_radius=band_rad)
    pygame.draw.rect(big, outline, band, width=band_outline_w, border_radius=band_rad)

    # Three tiny finial pearls at the tips.
    pearl_r = max(1, int(2.3 * scale))
    pearl_w = max(1, int(round(scale)))
    for px, py in ((-13.5, -6.5), (0.0, -9.5), (13.5, -6.5)):
        pygame.draw.circle(big, gold_light, pt(px, py), pearl_r)
        pygame.draw.circle(big, outline, pt(px, py), pearl_r, width=pearl_w)

    crown = pygame.transform.smoothscale(big, (out_w, out_h))
    _CROWN_CACHE[key] = crown
    return crown


def _draw_side_wall(target, center, radius, base_colour, thickness):
    """Draw a shaded cylindrical checker edge with subtle grip flutes (pixel units)."""
    cx, cy = center
    # Stack shaded horizontal slices to form a smooth 3D checker rim wall.
    for dy in range(thickness, 0, -1):
        shade_t = 0.34 + 0.14 * (dy / max(1, thickness))
        rim_col = effects.darker(base_colour, shade_t)
        pygame.draw.aacircle(target, rim_col, (cx, cy + dy), radius)

    # Subtle vertical knurling/fluting highlights along the front curved rim.
    thin = view.u(1)
    flute_hi = (*effects.lighter(base_colour, 0.14), 90)
    flute_lo = (*effects.darker(base_colour, 0.56), 115)
    for angle_deg in range(20, 165, 16):
        rad = math.radians(angle_deg)
        fx = int(round(cx + math.cos(rad) * (radius - thin)))
        fy = int(round(cy + math.sin(rad) * (radius * 0.92)))
        col = flute_hi if angle_deg > 95 else flute_lo
        pygame.draw.line(target, col, (fx, fy), (fx, fy + thickness - 1), thin)


def _draw_piece_emblem(target, center, owner, base_colour):
    """Engrave a subtle player-specific center motif (distinct shape, not just colour)."""
    cx, cy = center
    hi = (*effects.lighter(base_colour, 0.42), 140)
    lo = (*effects.darker(base_colour, 0.45), 140)
    thin = view.u(1)
    bold = view.u(2)

    if owner == 0:
        # Player 1: crisp engraved diamond star inside the center dish.
        r = view.u(7)
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        pts_hi = [(x - thin, y - thin) for x, y in pts]
        pygame.draw.polygon(target, hi, pts_hi, width=thin)
        pygame.draw.polygon(target, lo, pts, width=bold)
    else:
        # Player 2: crisp engraved concentric circle & center dot.
        r = view.u(6)
        pygame.draw.aacircle(target, hi, (cx - thin, cy - thin), r, width=thin)
        pygame.draw.aacircle(target, lo, (cx, cy), r, width=bold)
        pygame.draw.aacircle(target, hi, (cx, cy), bold)


def _get_ground_shadow(radius):
    """Return a cached soft ground shadow used beneath lifted pieces (radius in pixels)."""
    _sync_cache_scale()
    rad = int(radius)
    key = rad
    cached = _SHADOW_CACHE.get(key)
    if cached is not None:
        return cached

    size = rad * 3
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    center = size // 2
    pygame.draw.circle(surf, (0, 0, 0, 125), (center, center), rad)
    blur = max(view.u(3), rad // 5)
    for _ in range(2):
        surf = pygame.transform.box_blur(surf, blur, repeat_edge_pixels=False)
    _SHADOW_CACHE[key] = surf
    return surf


def _get_piece_surface(piece):
    """Build and cache a dimensional ridged man or double-height king Surface."""
    _sync_cache_scale()
    owner = piece_owner(piece)
    base_col = common.P1_COLOUR if owner == 0 else common.P2_COLOUR
    # Slightly richer tone in midnight so discs feel like satin-glazed stones.
    if common.CURRENT_THEME != "contrast":
        disc_col = effects.darker(base_col, 0.12 if owner == 0 else 0.08)
    else:
        disc_col = base_col

    key = (common.CURRENT_THEME, piece, disc_col)
    cached = _PIECE_CACHE.get(key)
    if cached is not None:
        return cached

    # Canvas has extra headroom so double-height kings never clip.
    width, height = view.u(80), view.u(88)
    cx, cy = view.u(40), view.u(48)
    radius = view.u(PIECE_RADIUS)
    thickness = view.u(5)
    canvas = pygame.Surface((width, height), pygame.SRCALPHA)

    if not is_king(piece):
        _draw_side_wall(canvas, (cx, cy), radius, disc_col, thickness=thickness)
        top_disc = effects.disc(radius, disc_col, rings=True)
        canvas.blit(top_disc, top_disc.get_rect(center=(cx, cy)))
        _draw_piece_emblem(canvas, (cx, cy), owner, disc_col)
    else:
        # Double-height stacked king: bottom checker + shadow seam + upper checker + crown.
        lower_y = cy + view.u(3)
        upper_y = cy - view.u(5)
        upper_radius = view.u(PIECE_RADIUS - 1)
        _draw_side_wall(canvas, (cx, lower_y), radius, disc_col, thickness=thickness)
        lower_disc = effects.disc(radius, disc_col, rings=True)
        canvas.blit(lower_disc, lower_disc.get_rect(center=(cx, lower_y)))

        # Crisp separation shadow between the two stacked checkers.
        seam_shadow = _get_ground_shadow(view.u(PIECE_RADIUS - 2))
        seam_copy = seam_shadow.copy()
        seam_copy.set_alpha(150)
        canvas.blit(seam_copy, seam_copy.get_rect(center=(cx + view.u(1), upper_y + view.u(4))))

        _draw_side_wall(canvas, (cx, upper_y), upper_radius, disc_col, thickness=thickness)
        upper_disc = effects.disc(upper_radius, disc_col, rings=True)
        canvas.blit(upper_disc, upper_disc.get_rect(center=(cx, upper_y)))

        crown = _get_crown_surface()
        canvas.blit(crown, crown.get_rect(center=(cx, upper_y - view.u(1))))

    # Anchor offset (cx, cy) stored alongside the surface for exact square centering.
    result = (canvas, (cx, cy))
    _PIECE_CACHE[key] = result
    return result


def _draw_corner_brackets(surface, rect, colour, arm=11, width=2):
    """Draw four clean L-shaped corner brackets inside a design rect."""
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


def _draw_arrow_segment(surface, start, end, colour, width=4):
    """Draw a smooth anti-aliased jump segment with a clear directional arrowhead."""
    x1, y1 = start
    x2, y2 = end
    dx = x2 - x1
    dy = y2 - y1
    dist = math.hypot(dx, dy)
    if dist < 12:
        return
    ux, uy = dx / dist, dy / dist

    # Shorten ends so the arrow flows cleanly between piece centers and target glyphs.
    p1 = (x1 + ux * 22, y1 + uy * 22)
    p2 = (x2 - ux * 24, y2 - uy * 24)
    effects.rounded_line(surface, colour, view.pt(p1), view.pt(p2), view.u(width))

    # Crisp triangle arrowhead pointing toward the landing square.
    tip = (x2 - ux * 17, y2 - uy * 17)
    base_x = tip[0] - ux * 10
    base_y = tip[1] - uy * 10
    perp_x, perp_y = -uy * 6.0, ux * 6.0
    head = [
        view.at(tip),
        view.at((base_x + perp_x, base_y + perp_y)),
        view.at((base_x - perp_x, base_y - perp_y)),
    ]
    pygame.draw.polygon(surface, colour[:3], head)


class Game(common.BaseGame):
    """English Draughts game screen."""

    TITLE = "Draughts"
    HAS_DIFFICULTY = True

    def new_round(self):
        """Reset the board, draw trackers, selection, and animations."""
        self.board = create_board()
        self.no_progress_plies = 0
        self.position_counts = {position_key(self.board, 0): 1}

        self.turn_moves = get_legal_moves(self.board, 0)
        self.selected = None
        self.active_moves = []
        self.step_index = 0
        self.locked_multi_jump = False
        self.last_move_squares = []

        # Animation fields for sliding a piece one step at a time.
        self.anim_queue = []
        self.anim_piece = EMPTY
        self.anim_from = None
        self.anim_to = None
        self.anim_tween = None
        self.anim_move_was_man = False
        self.anim_move_was_capture = False
        self.anim_end_turn = False

        # Non-blocking shrink-and-fade visuals for captured pieces.
        self.fading_captures = []
        self._fx_time = 0.0
        self._sq_overlay = None

        self._update_status_message()

    # --- Coordinate helpers ---

    def _square_rect(self, row, col):
        """Return the design-space pygame.Rect for board square (row, col)."""
        x = common.BOARD_AREA.left + col * SQUARE_SIZE
        y = common.BOARD_AREA.top + row * SQUARE_SIZE
        return pygame.Rect(x, y, SQUARE_SIZE, SQUARE_SIZE)

    def _square_center(self, square):
        """Return the (x, y) design-space center of (row, col)."""
        row, col = square
        return self._square_rect(row, col).center

    def _pos_to_square(self, pos):
        """Convert a mouse (x, y) position to (row, col), or None if outside board."""
        if not common.BOARD_AREA.collidepoint(pos):
            return None
        col = (pos[0] - common.BOARD_AREA.left) // SQUARE_SIZE
        row = (pos[1] - common.BOARD_AREA.top) // SQUARE_SIZE
        if in_bounds(row, col):
            return (row, col)
        return None

    def keyboard_targets(self):
        """Return playable dark-square centers row by row for keyboard play."""
        if self.over or self.is_ai_turn():
            return []
        return [
            [self._square_center((row, col)) for col in range(BOARD_SIZE) if is_dark_square(row, col)]
            for row in range(BOARD_SIZE)
        ]

    # --- Turn and move helpers ---

    def _is_animating(self):
        """Return True while a piece is sliding between squares."""
        return self.anim_tween is not None

    def _forced_capture_active(self):
        """Return True if the current player must make a capture."""
        return bool(self.turn_moves) and is_capture_move(self.turn_moves[0])

    def _movable_squares(self):
        """Return the set of squares holding pieces that can legally move now."""
        if self.over or self.is_ai_turn() or self._is_animating():
            return set()
        if self.locked_multi_jump and self.selected is not None:
            return {self.selected}
        return {move[0] for move in self.turn_moves}

    def _current_target_map(self):
        """Map each clickable next square to the active moves going through it."""
        targets = {}
        if self.selected is None:
            return targets
        next_idx = self.step_index + 1
        for move in self.active_moves:
            if len(move) > next_idx:
                sq = move[next_idx]
                targets.setdefault(sq, []).append(move)
        return targets

    def _update_status_message(self):
        """Set a clear helper message in the side panel for the current state."""
        if self.over:
            return
        if self.is_ai_turn():
            self.message = ""
        elif self.locked_multi_jump:
            self.message = "Multi-jump! Continue jumping with this piece."
        elif self._forced_capture_active():
            self.message = "Forced capture! You must jump."
        else:
            self.message = "Select a highlighted piece to move."

    # --- Input handling ---

    def handle_board_event(self, event):
        """Handle mouse clicks on the draughts board."""
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        if self.over or self.is_ai_turn() or self.ai.busy or self._is_animating():
            return

        square = self._pos_to_square(event.pos)
        if square is None:
            return

        # 1. If a piece is selected and the click hits one of its legal targets, move there.
        targets = self._current_target_map()
        if self.selected is not None and square in targets:
            self._take_human_step(square, targets[square])
            return

        # 2. During a multi-jump, the player must stay on the same piece.
        if self.locked_multi_jump:
            return

        # 3. Otherwise select a movable piece, or deselect.
        if square == self.selected:
            self.selected = None
            self.active_moves = []
            self.step_index = 0
            return

        matching = [move for move in self.turn_moves if move[0] == square]
        if matching:
            self.selected = square
            self.active_moves = matching
            self.step_index = 0
            sounds.play("click")
        else:
            self.selected = None
            self.active_moves = []
            self.step_index = 0

    def _take_human_step(self, target_square, matching_moves):
        """Animate one human step (normal move or single hop of a multi-jump)."""
        start_square = self.selected
        if self.step_index == 0:
            piece = self.board[start_square[0]][start_square[1]]
            self.anim_move_was_man = not is_king(piece)
            self.anim_move_was_capture = abs(target_square[0] - start_square[0]) == 2
            self.last_move_squares = [start_square, target_square]
        else:
            self.last_move_squares = [self.last_move_squares[0], target_square]

        self.active_moves = matching_moves
        self.step_index += 1
        has_more_jumps = len(self.active_moves[0]) > self.step_index + 1

        if has_more_jumps:
            self.selected = target_square
            self.locked_multi_jump = True
        else:
            self.selected = None
            self.active_moves = []
            self.step_index = 0
            self.locked_multi_jump = False

        self._start_animation([(start_square, target_square)], end_turn=not has_more_jumps)

    def _play_ai_move(self, move):
        """Start animating all steps of a move chosen by the AI."""
        start_square = move[0]
        piece = self.board[start_square[0]][start_square[1]]
        self.anim_move_was_man = not is_king(piece)
        self.anim_move_was_capture = is_capture_move(move)
        self.last_move_squares = [move[0], move[-1]]

        steps = [(move[i], move[i + 1]) for i in range(len(move) - 1)]
        self._start_animation(steps, end_turn=True)

    # --- Animation and turn completion ---

    def _start_animation(self, steps, end_turn):
        """Begin animating a list of (from_square, to_square) hops."""
        self.anim_queue = list(steps)
        self.anim_end_turn = end_turn
        self._begin_next_anim_step()

    def _begin_next_anim_step(self):
        """Lift the moving piece off its square and create the Tween for the next hop."""
        start_sq, end_sq = self.anim_queue.pop(0)
        self.anim_from = start_sq
        self.anim_to = end_sq
        self.anim_piece = self.board[start_sq[0]][start_sq[1]]
        self.board[start_sq[0]][start_sq[1]] = EMPTY
        self.anim_tween = common.Tween(
            self._square_center(start_sq),
            self._square_center(end_sq),
            STEP_ANIM_TIME,
        )

    def _finish_anim_step(self):
        """Land the animated piece, remove any jumped piece, and continue or end turn."""
        r1, c1 = self.anim_from
        r2, c2 = self.anim_to

        # Remove the captured piece and start a non-blocking shrink-and-fade effect.
        if abs(r2 - r1) == 2:
            mid_r, mid_c = (r1 + r2) // 2, (c1 + c2) // 2
            captured = self.board[mid_r][mid_c]
            self.board[mid_r][mid_c] = EMPTY
            if captured != EMPTY and not motion.is_reduced():
                self.fading_captures.append([captured, self._square_center((mid_r, mid_c)), 0.0])
            sounds.play("capture")
        else:
            sounds.play("move")

        # Promote a man that reaches the opponent's back row.
        piece = self.anim_piece
        if piece == P1_MAN and r2 == 0:
            piece = P1_KING
        elif piece == P2_MAN and r2 == BOARD_SIZE - 1:
            piece = P2_KING
        self.board[r2][c2] = piece

        self.anim_tween = None
        self.anim_piece = EMPTY
        self.anim_from = None
        self.anim_to = None

        if self.anim_queue:
            self._begin_next_anim_step()
        elif self.anim_end_turn:
            self._complete_turn()
        else:
            self._update_status_message()

    def _complete_turn(self):
        """Switch to the next player and check for wins or draws."""
        if self.anim_move_was_man or self.anim_move_was_capture:
            self.no_progress_plies = 0
        else:
            self.no_progress_plies += 1

        self.current = 1 - self.current
        self.selected = None
        self.active_moves = []
        self.step_index = 0
        self.locked_multi_jump = False

        key = position_key(self.board, self.current)
        self.position_counts[key] = self.position_counts.get(key, 0) + 1
        self.turn_moves = get_legal_moves(self.board, self.current)

        # Check win conditions first, then draw rules.
        if count_pieces(self.board, self.current) == 0:
            self.message = "All opponent pieces captured."
            self.finish(1 - self.current)
            return
        if not self.turn_moves:
            self.message = f"{self.names[self.current]} has no legal moves."
            self.finish(1 - self.current)
            return
        if self.position_counts[key] >= 3:
            self.message = "Draw by threefold repetition."
            self.finish(None)
            return
        if self.no_progress_plies >= DRAW_PLY_LIMIT:
            self.message = "Draw by 40-move rule."
            self.finish(None)
            return

        self._update_status_message()

    def update_game(self, dt):
        """Advance piece animations, fading captures, or background AI search."""
        self._fx_time += max(0.0, dt)

        # Update non-blocking shrinking capture visuals even after the round ends.
        if self.fading_captures:
            if motion.is_reduced():
                self.fading_captures.clear()
            else:
                still_fading = []
                for entry in self.fading_captures:
                    entry[2] += dt
                    if entry[2] < CAPTURE_FADE_TIME:
                        still_fading.append(entry)
                self.fading_captures = still_fading

        if self.over:
            return

        if self._is_animating():
            self.anim_tween.update(dt)
            if self.anim_tween.done:
                self._finish_anim_step()
            return

        if self.is_ai_turn():
            if not self.ai.busy:
                self.message = ""
                self.ai.start(
                    choose_ai_move,
                    copy_board(self.board),
                    self.current,
                    self.difficulty,
                    time_limit=AI_TIME_LIMIT,
                )
                return

            move = self.ai.poll()
            if move is not None:
                self._play_ai_move(move)

    # --- Drawing helpers ---

    def _fill_square_tint(self, surface, rect, rgba):
        """Blit a soft translucent tint over one design square without reallocating unnecessarily."""
        px = view.rect(rect)
        if self._sq_overlay is None or self._sq_overlay.get_size() != px.size:
            self._sq_overlay = pygame.Surface(px.size, pygame.SRCALPHA)
        self._sq_overlay.fill(rgba)
        surface.blit(self._sq_overlay, px.topleft)

    def _draw_piece(self, surface, piece, center, lift=0.0, scale=1.0, alpha=255):
        """Draw a cached ridged checker (or double-height king) at a design center."""
        cx, cy = float(center[0]), float(center[1])
        sprite, (ax, ay) = _get_piece_surface(piece)

        # When lifted during travel or selection, keep a soft ground shadow on the board.
        if lift > 0.5:
            shadow = _get_ground_shadow(view.u(PIECE_RADIUS + int(lift * 0.18)))
            shadow_alpha = max(45, int(135 - lift * 2.5))
            shadow_copy = shadow.copy()
            shadow_copy.set_alpha(shadow_alpha)
            sh_x, sh_y = view.pt((cx + lift * 0.28, cy + 5 + lift * 0.25))
            surface.blit(shadow_copy, shadow_copy.get_rect(center=(int(sh_x), int(sh_y))))

        draw_y = cy - lift
        if abs(scale - 1.0) > 0.01 or alpha < 255:
            min_side = view.u(4)
            w = max(min_side, int(round(sprite.get_width() * scale)))
            h = max(min_side, int(round(sprite.get_height() * scale)))
            scaled = pygame.transform.smoothscale(sprite, (w, h))
            if alpha < 255:
                scaled.set_alpha(max(0, min(255, int(alpha))))
            px, py = view.pt((cx, draw_y))
            sx = int(round(px - ax * scale))
            sy = int(round(py - ay * scale))
            surface.blit(scaled, (sx, sy))
        else:
            bx, by = view.at((cx, draw_y))
            surface.blit(sprite, (bx - ax, by - ay))

    def _draw_jump_paths(self, surface, pal):
        """Draw visible multi-jump arrows, waypoints, and jumped-piece markers."""
        if self.over or self._is_animating() or self.selected is None:
            return
        if not self.active_moves or not is_capture_move(self.active_moves[0]):
            return

        drawn_segments = set()
        later_waypoints = set()
        jumped_enemies = set()

        for move in self.active_moves:
            for idx in range(self.step_index, len(move) - 1):
                a, b = move[idx], move[idx + 1]
                if (a, b) not in drawn_segments:
                    drawn_segments.add((a, b))
                    is_next = idx == self.step_index
                    seg_col = (*pal["forced"], 220 if is_next else 130)
                    _draw_arrow_segment(
                        surface,
                        self._square_center(a),
                        self._square_center(b),
                        seg_col,
                        width=4 if is_next else 3,
                    )
                if abs(b[0] - a[0]) == 2:
                    jumped_enemies.add(((a[0] + b[0]) // 2, (a[1] + b[1]) // 2))
                if idx > self.step_index:
                    later_waypoints.add(b)

        # Mark enemy pieces along the jump path with a crisp diamond reticle.
        line_w = view.u(2)
        for sq in jumped_enemies:
            cx, cy = view.at(self._square_center(sq))
            r = view.u(16)
            diamond = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
            pygame.draw.polygon(surface, pal["forced"], diamond, width=line_w)

        # Mark subsequent multi-jump landing squares as smaller hollow waypoints.
        for sq in later_waypoints:
            center = view.at(self._square_center(sq))
            pygame.draw.aacircle(surface, pal["forced"], center, view.u(9), width=line_w)

    def _draw_forced_capture_hints(self, surface, pal, movable):
        """When a capture is forced and no piece is selected yet, mark jumpable enemies."""
        if self.over or self._is_animating() or not self._forced_capture_active():
            return
        if self.selected is not None:
            return

        enemies = set()
        for move in self.turn_moves:
            if len(move) >= 2 and abs(move[1][0] - move[0][0]) == 2:
                enemies.add(((move[0][0] + move[1][0]) // 2, (move[0][1] + move[1][1]) // 2))

        for sq in enemies:
            rect = self._square_rect(sq[0], sq[1]).inflate(-10, -10)
            _draw_corner_brackets(surface, rect, pal["forced"], arm=9, width=2)

    def _draw_target_markers(self, surface, pal, targets, forced, hover_sq):
        """Draw shape-distinct markers for quiet moves (dot) vs captures (diamond ring)."""
        line_w = view.u(2)
        for target_sq in targets:
            rect = self._square_rect(target_sq[0], target_sq[1])
            cx, cy = view.at(rect.center)
            is_hovered = target_sq == hover_sq

            if forced:
                col = pal["forced"]
                tint = (*col, 52 if is_hovered else 32)
                self._fill_square_tint(surface, rect, tint)
                _draw_corner_brackets(surface, rect.inflate(-10, -10), col, arm=12, width=3 if is_hovered else 2)
                # Distinct diamond target glyph for captures (never colour alone).
                r = view.u(11 if is_hovered else 9)
                diamond = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
                pygame.draw.polygon(surface, col, diamond)
                pygame.draw.polygon(surface, common.BG, diamond, width=line_w)
            else:
                col = pal["legal"]
                if is_hovered:
                    self._fill_square_tint(surface, rect, (*col, 34))
                # Soft halo ring + crisp central dot for quiet diagonal steps.
                dot_r = 10 if is_hovered else 8
                pygame.draw.aacircle(surface, col, (cx, cy), view.u(dot_r + 6), width=line_w)
                pygame.draw.aacircle(surface, common.BG, (cx, cy), view.u(dot_r + 2))
                pygame.draw.aacircle(surface, col, (cx, cy), view.u(dot_r))

    def _draw_piece_hints(self, surface, pal, movable, forced, hover_sq):
        """Gently hint movable pieces (and clearly flag forced captures or winners)."""
        pulse = 0.72 if motion.is_reduced() else (0.55 + 0.45 * math.sin(self._fx_time * 3.8))
        halo_r = view.u(36)
        ring_r = view.u(31)
        thin = view.u(1)
        bold = view.u(2)

        for row in range(BOARD_SIZE):
            for col in range(BOARD_SIZE):
                piece = self.board[row][col]
                if piece == EMPTY:
                    continue
                sq = (row, col)
                center = self._square_center(sq)
                center_px = view.at(center)

                # Highlight winning pieces on game over with a golden ring + diamond pip.
                if self.over and self.winner is not None and piece_owner(piece) == self.winner:
                    halo = effects.glow(halo_r, pal["win_ring"], alpha=78)
                    surface.blit(halo, halo.get_rect(center=center_px))
                    pygame.draw.aacircle(surface, pal["win_ring"], center_px, ring_r, width=bold)
                    bx, by = view.at((center[0] + 22, center[1] - 22))
                    rx, ry = view.u(5), view.u(6)
                    star = [(bx, by - ry), (bx + rx, by), (bx, by + ry), (bx - rx, by)]
                    pygame.draw.polygon(surface, pal["win_ring"], star)
                    pygame.draw.polygon(surface, common.BG, star, width=thin)
                    continue

                if sq not in movable or sq == self.selected:
                    continue

                is_hovered = sq == hover_sq
                if forced:
                    # Forced capture: warm terracotta glow (quantized alpha for cache hits) + corner brackets.
                    raw_alpha = 96 if is_hovered else (56 + 34 * pulse)
                    glow_alpha = int(round(raw_alpha / 16.0)) * 16
                    halo = effects.glow(halo_r, pal["forced"], alpha=glow_alpha)
                    surface.blit(halo, halo.get_rect(center=center_px))
                    rect = self._square_rect(row, col).inflate(-8, -8)
                    _draw_corner_brackets(surface, rect, pal["forced"], arm=10, width=2)
                else:
                    # Quiet gentle hint: subtle thin ring under movable pieces.
                    ring_col = pal["legal"] if is_hovered else effects.mix(common.MUTED, pal["legal"], 0.45 + 0.25 * pulse)
                    pygame.draw.aacircle(surface, ring_col, center_px, ring_r, width=bold if is_hovered else thin)

    def draw_board(self, surface):
        """Draw the fine slate board, highlights, jump paths, pieces, and animations."""
        pal = _draughts_palette()
        movable = self._movable_squares()
        targets = {} if (self.over or self._is_animating()) else self._current_target_map()
        forced = self._forced_capture_active()
        hover_sq = None if (self.over or self.is_ai_turn() or self._is_animating()) else self._pos_to_square(view.mouse())

        # 1. Blit cached fine slate board surface.
        surface.blit(_get_board_surface(), view.rect(common.BOARD_AREA).topleft)

        # 2. Last move marker (subtle warm wash + tiny bottom-right wedge so it never collides with capture brackets).
        for idx, sq in enumerate(self.last_move_squares):
            rect = self._square_rect(sq[0], sq[1])
            self._fill_square_tint(surface, rect, pal["last_fill"])
            if idx == len(self.last_move_squares) - 1:
                px = view.rect(rect)
                inset = view.u(3)
                leg = view.u(10)
                r_x, b_y = px.right - inset, px.bottom - inset
                wedge = [(r_x, b_y), (r_x - leg, b_y), (r_x, b_y - leg)]
                pygame.draw.polygon(surface, pal["last_edge"], wedge)

        # 3. Selected square subtle highlight and corner brackets.
        if not self.over and self.selected is not None:
            sel_rect = self._square_rect(self.selected[0], self.selected[1])
            self._fill_square_tint(surface, sel_rect, pal["select_fill"])
            _draw_corner_brackets(surface, sel_rect.inflate(-6, -6), pal["select_edge"], arm=12, width=3)

        # 4. Gentle under-piece hints for movable pieces, forced captures, and winners.
        self._draw_piece_hints(surface, pal, movable, forced, hover_sq)

        # 5. Legal target markers on empty destination squares.
        self._draw_target_markers(surface, pal, targets, forced, hover_sq)

        # 6. Shrinking & fading captured pieces.
        for cap_piece, cap_center, elapsed in self.fading_captures:
            t = motion.ease_out(elapsed / CAPTURE_FADE_TIME)
            self._draw_piece(
                surface,
                cap_piece,
                cap_center,
                scale=1.0 - 0.55 * t,
                alpha=int(255 * (1.0 - t)),
            )

        # 7. Stationary pieces (selected piece lifts slightly unless reduced motion).
        for row in range(BOARD_SIZE):
            for col in range(BOARD_SIZE):
                piece = self.board[row][col]
                if piece == EMPTY:
                    continue
                sq = (row, col)
                lift = 4.0 if (sq == self.selected and not self.over and not motion.is_reduced()) else 0.0
                self._draw_piece(surface, piece, self._square_center(sq), lift=lift)

        # 8. Visible jump paths and forced-capture enemy markers on top of pieces.
        self._draw_forced_capture_hints(surface, pal, movable)
        self._draw_jump_paths(surface, pal)

        # 9. Moving piece in flight: smooth lift arc, subtle scale, and soft settle.
        if self._is_animating() and self.anim_piece != EMPTY:
            raw_t = min(1.0, self.anim_tween.elapsed / max(1e-6, self.anim_tween.duration))
            is_jump = self.anim_from is not None and self.anim_to is not None and abs(self.anim_to[0] - self.anim_from[0]) == 2
            if motion.is_reduced():
                lift = 0.0
                scale = 1.0
            else:
                arc = math.sin(math.pi * raw_t)
                lift = arc * (22.0 if is_jump else 10.0)
                scale = 1.0 + 0.07 * arc
            self._draw_piece(surface, self.anim_piece, self.anim_tween.value, lift=lift, scale=scale)
