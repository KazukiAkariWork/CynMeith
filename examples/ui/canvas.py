import tkinter as tk
from dataclasses import dataclass, field
from typing import Final

from cynmeith import Board
from cynmeith.core.piece import Piece
from cynmeith.utils import Coord

from .spec import BoardTheme
from .widgets import APP_BG, MUTED_TEXT


BOARD_SHADOW: Final = "#07090c"
BOARD_EDGE: Final = "#27313a"
GRID_LINE: Final = "#1f2a32"
PIECE_SHADOW: Final = "#050608"
INVALID_MARK: Final = "#c2410c"
JUMP_MARK: Final = "#7f67be"
HOVER_MARK: Final = "#f8fafc"
MOVE_RING: Final = "#1f2937"


@dataclass(frozen=True)
class CanvasPieceOverlay:
    symbol: str
    side: bool
    center_x: float
    center_y: float
    scale: float = 1.0
    lift_y: float = 0.0
    outline_color: str | None = None
    shadow_scale: float = 1.0


@dataclass(frozen=True)
class CanvasPulseOverlay:
    center_x: float
    center_y: float
    radius: float
    width: float
    color: str


@dataclass(frozen=True)
class BoardCanvasOverlay:
    piece_overlays: list[CanvasPieceOverlay] = field(default_factory=list)
    pulses: list[CanvasPulseOverlay] = field(default_factory=list)


class BoardCanvas(tk.Canvas):
    def __init__(
        self,
        master: tk.Misc,
        board: Board,
        theme: BoardTheme,
        cell_size: int = 60,
        margin: int = 28,
        show_river: bool = False,
    ):
        self.board = board
        self.theme = theme
        self.cell_size = cell_size
        self.margin = margin
        self.show_river = show_river
        self.hover_position: Coord | None = None
        self._last_selected_piece: Piece | None = None
        self._last_valid_moves: list[Coord] = []
        self._last_invalid_moves: list[Coord] = []
        self._last_jump_moves: list[Coord] = []
        self._last_overlay = BoardCanvasOverlay()
        self._last_hidden_positions: list[Coord] = []
        self._last_suppress_hover = False
        super().__init__(
            master,
            width=board.width * cell_size + margin * 2,
            height=board.height * cell_size + margin * 2,
            bg=APP_BG,
            highlightthickness=0,
            cursor="hand2",
        )
        self.bind("<Motion>", self._handle_motion)
        self.bind("<Leave>", self._handle_leave)

    def position_from_event(self, event: tk.Event) -> Coord | None:
        screen_row = (event.y - self.margin) // self.cell_size
        col = (event.x - self.margin) // self.cell_size
        row = self.board.height - 1 - screen_row
        position = Coord(row, col)
        if not self.board.is_in_bounds(position):
            return None
        return position

    def _cell_origin(self, row: int, col: int) -> tuple[int, int, int, int]:
        screen_row = self.board.height - 1 - row
        x0 = self.margin + col * self.cell_size
        y0 = self.margin + screen_row * self.cell_size
        x1 = x0 + self.cell_size
        y1 = y0 + self.cell_size
        return x0, y0, x1, y1

    def _draw_coordinates(self) -> None:
        for col in range(self.board.width):
            label = chr(ord("A") + col) if self.board.width <= 26 else str(col + 1)
            x = self.margin + col * self.cell_size + self.cell_size // 2
            self.create_text(
                x,
                self.margin // 2,
                text=label,
                font=("Segoe UI", 10, "bold"),
                fill=MUTED_TEXT,
            )
            self.create_text(
                x,
                self.margin + self.board.height * self.cell_size + self.margin // 2,
                text=label,
                font=("Segoe UI", 10, "bold"),
                fill=MUTED_TEXT,
            )

        for screen_row in range(self.board.height):
            row = self.board.height - 1 - screen_row
            label = str(row + 1)
            y = self.margin + screen_row * self.cell_size + self.cell_size // 2
            self.create_text(
                self.margin // 2,
                y,
                text=label,
                font=("Segoe UI", 10, "bold"),
                fill=MUTED_TEXT,
            )
            self.create_text(
                self.margin + self.board.width * self.cell_size + self.margin // 2,
                y,
                text=label,
                font=("Segoe UI", 10, "bold"),
                fill=MUTED_TEXT,
            )

    @staticmethod
    def _text_color_for(fill: str) -> str:
        if not fill.startswith("#") or len(fill) != 7:
            return "#f8fafc"

        red = int(fill[1:3], 16)
        green = int(fill[3:5], 16)
        blue = int(fill[5:7], 16)
        luminance = (red * 0.299) + (green * 0.587) + (blue * 0.114)
        return "#111827" if luminance > 150 else "#f8fafc"

    def _draw_board_frame(self) -> None:
        x0 = self.margin - 4
        y0 = self.margin - 4
        x1 = self.margin + self.board.width * self.cell_size + 4
        y1 = self.margin + self.board.height * self.cell_size + 4
        self.create_rectangle(
            x0 + 5,
            y0 + 6,
            x1 + 5,
            y1 + 6,
            fill=BOARD_SHADOW,
            outline="",
        )
        self.create_rectangle(
            x0,
            y0,
            x1,
            y1,
            fill=BOARD_EDGE,
            outline=BOARD_EDGE,
            width=2,
        )

    def _draw_piece(self, piece: Piece, row: int, col: int) -> None:
        fill = (
            self.theme.piece_color_true if piece.side else self.theme.piece_color_false
        )
        text_fill = self._text_color_for(fill)
        x0, y0, x1, y1 = self._cell_origin(row, col)
        padding = 10

        self.create_oval(
            x0 + padding + 2,
            y0 + padding + 3,
            x1 - padding + 2,
            y1 - padding + 3,
            fill=PIECE_SHADOW,
            outline="",
        )
        self.create_oval(
            x0 + padding - 2,
            y0 + padding - 2,
            x1 - padding + 2,
            y1 - padding + 2,
            fill="",
            outline="#ffffff" if piece.side else "#030712",
            width=2,
        )
        self.create_oval(
            x0 + padding,
            y0 + padding,
            x1 - padding,
            y1 - padding,
            fill=fill,
            outline="#f8fafc" if piece.side else "#111827",
            width=2,
        )
        self.create_text(
            x0 + self.cell_size // 2,
            y0 + self.cell_size // 2,
            text=piece.get_symbol_with_side(),
            font=("Segoe UI", 20, "bold"),
            fill=text_fill,
        )

    def _handle_motion(self, event: tk.Event) -> None:
        position = self.position_from_event(event)
        if position == self.hover_position:
            return
        self.hover_position = position
        self.render(
            self._last_selected_piece,
            self._last_valid_moves,
            self._last_invalid_moves,
            self._last_jump_moves,
            self._last_overlay,
            self._last_hidden_positions,
            self._last_suppress_hover,
        )

    def _handle_leave(self, _event: tk.Event) -> None:
        if self.hover_position is None:
            return
        self.hover_position = None
        self.render(
            self._last_selected_piece,
            self._last_valid_moves,
            self._last_invalid_moves,
            self._last_jump_moves,
            self._last_overlay,
            self._last_hidden_positions,
            self._last_suppress_hover,
        )

    def board_center(self, position: Coord) -> tuple[float, float]:
        x0, y0, x1, y1 = self._cell_origin(position.r, position.c)
        return (x0 + x1) / 2, (y0 + y1) / 2

    def board_edge_x(self, side: bool) -> float:
        board_left = self.margin
        board_right = self.margin + self.board.width * self.cell_size
        offset = self.cell_size * 0.8
        return board_left - offset if side else board_right + offset

    def _draw_piece_at(
        self,
        symbol: str,
        side: bool,
        center_x: float,
        center_y: float,
        scale: float = 1.0,
        lift_y: float = 0.0,
        outline_color: str | None = None,
        shadow_scale: float = 1.0,
    ) -> None:
        fill = self.theme.piece_color_true if side else self.theme.piece_color_false
        text_fill = self._text_color_for(fill)
        radius = max(6.0, (self.cell_size / 2 - 10) * scale)
        shadow_radius = radius * max(1.0, shadow_scale)
        x0 = center_x - radius
        y0 = center_y - radius - lift_y
        x1 = center_x + radius
        y1 = center_y + radius - lift_y

        self.create_oval(
            center_x - shadow_radius + 4,
            center_y - shadow_radius - lift_y + 5,
            center_x + shadow_radius + 4,
            center_y + shadow_radius - lift_y + 5,
            fill=PIECE_SHADOW,
            outline="",
        )
        self.create_oval(
            x0 - 2,
            y0 - 2,
            x1 + 2,
            y1 + 2,
            fill="",
            outline=outline_color or ("#ffffff" if side else "#030712"),
            width=2,
        )
        self.create_oval(
            x0,
            y0,
            x1,
            y1,
            fill=fill,
            outline="#f8fafc" if side else "#111827",
            width=2,
        )
        self.create_text(
            center_x,
            center_y - lift_y,
            text=symbol if side else symbol.lower(),
            font=("Segoe UI", max(8, int(20 * scale)), "bold"),
            fill=text_fill,
        )

    def _draw_overlay(self, overlay: BoardCanvasOverlay) -> None:
        for pulse in overlay.pulses:
            self.create_oval(
                pulse.center_x - pulse.radius,
                pulse.center_y - pulse.radius,
                pulse.center_x + pulse.radius,
                pulse.center_y + pulse.radius,
                outline=pulse.color,
                width=pulse.width,
            )

        for piece in overlay.piece_overlays:
            self._draw_piece_at(
                piece.symbol,
                piece.side,
                piece.center_x,
                piece.center_y,
                scale=piece.scale,
                lift_y=piece.lift_y,
                outline_color=piece.outline_color,
                shadow_scale=piece.shadow_scale,
            )

    def render(
        self,
        selected_piece: Piece | None,
        valid_moves: list[Coord],
        invalid_moves: list[Coord] | None = None,
        jump_moves: list[Coord] | None = None,
        overlay: BoardCanvasOverlay | None = None,
        hidden_positions: list[Coord] | None = None,
        suppress_hover: bool = False,
    ) -> None:
        self._last_selected_piece = selected_piece
        self._last_valid_moves = list(valid_moves)
        self._last_invalid_moves = list(invalid_moves or [])
        self._last_jump_moves = list(jump_moves or [])
        self._last_overlay = overlay or BoardCanvasOverlay()
        self._last_hidden_positions = list(hidden_positions or [])
        self._last_suppress_hover = suppress_hover

        self.delete("all")
        self._draw_board_frame()
        self._draw_coordinates()
        invalid_moves = invalid_moves or []
        jump_moves = jump_moves or []
        overlay = overlay or BoardCanvasOverlay()
        hidden_positions = hidden_positions or []

        for row in range(self.board.height):
            for col in range(self.board.width):
                color = (
                    self.theme.light_color
                    if (row + col) % 2 == 0
                    else self.theme.dark_color
                )
                x0, y0, x1, y1 = self._cell_origin(row, col)
                self.create_rectangle(
                    x0,
                    y0,
                    x1,
                    y1,
                    fill=color,
                    outline=GRID_LINE,
                )

        if self.hover_position is not None and not suppress_hover:
            x0, y0, x1, y1 = self._cell_origin(
                self.hover_position.r,
                self.hover_position.c,
            )
            self.create_rectangle(
                x0 + 3,
                y0 + 3,
                x1 - 3,
                y1 - 3,
                outline=HOVER_MARK,
                width=2,
            )

        if self.show_river and self.board.width == 9 and self.board.height == 10:
            river_y = self.margin + 5 * self.cell_size
            self.create_line(
                self.margin,
                river_y,
                self.margin + self.board.width * self.cell_size,
                river_y,
                fill=self.theme.river_color,
                width=3,
                dash=(10, 6),
            )

        for move in invalid_moves:
            x0, y0, x1, y1 = self._cell_origin(move.r, move.c)
            x0 += 20
            y0 += 20
            x1 -= 20
            y1 -= 20
            self.create_line(x0, y0, x1, y1, fill=INVALID_MARK, width=3)
            self.create_line(x0, y1, x1, y0, fill=INVALID_MARK, width=3)

        for move in valid_moves:
            x0, y0, x1, y1 = self._cell_origin(move.r, move.c)
            x0 += 19
            y0 += 19
            x1 -= 19
            y1 -= 19
            self.create_oval(
                x0,
                y0,
                x1,
                y1,
                fill=self.theme.highlight_color,
                outline=MOVE_RING,
                width=2,
            )

        for move in jump_moves:
            x0, y0, x1, y1 = self._cell_origin(move.r, move.c)
            cx = x0 + self.cell_size // 2
            cy = y0 + self.cell_size // 2
            radius = 13
            self.create_polygon(
                cx,
                cy - radius,
                cx + radius,
                cy,
                cx,
                cy + radius,
                cx - radius,
                cy,
                fill=JUMP_MARK,
                outline="#f8fafc",
                width=2,
            )

        if selected_piece is not None:
            position = selected_piece.position
            x0, y0, x1, y1 = self._cell_origin(position.r, position.c)
            x0 += 4
            y0 += 4
            x1 -= 4
            y1 -= 4
            self.create_rectangle(
                x0, y0, x1, y1, outline=self.theme.selected_color, width=4
            )

        for row in range(self.board.height):
            for col in range(self.board.width):
                piece = self.board.at(Coord(row, col))
                if piece is None:
                    continue
                if Coord(row, col) in hidden_positions:
                    continue
                self._draw_piece(piece, row, col)

        self._draw_overlay(overlay)
