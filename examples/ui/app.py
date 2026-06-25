import tkinter as tk
from tkinter import simpledialog

from cynmeith import Game
from cynmeith.core.piece import Piece
from cynmeith.utils import Coord, InvalidMoveError, MoveHistoryError

from .canvas import BoardCanvas
from .spec import GameSpec
from .widgets import (
    ACCENT_ACTIVE_BG,
    ACCENT_BG,
    ACCENT_TEXT,
    APP_BG,
    MUTED_TEXT,
    PANEL_BG,
    PANEL_BORDER,
    TEXT,
    ControlBar,
    StatusBar,
    style_button,
)


class TkGameApp(tk.Tk):
    def __init__(self, spec: GameSpec):
        super().__init__()

        self.spec = spec
        self.title(spec.title)
        self.configure(bg=APP_BG)
        self.minsize(640, 760)
        self.game: Game = spec.create_game()
        self.board = self.game.board
        self.selected_piece: Piece | None = None
        self.valid_moves = []
        self._has_started = False

        self.game_frame = tk.Frame(self, bg=APP_BG)
        self._build_game_view()

        self.menu_frame = tk.Frame(self, bg=APP_BG)
        self._build_main_menu()

        self.bind("<Control-z>", lambda _event: self.undo_move())
        self.bind("<Control-y>", lambda _event: self.redo_move())
        self.bind("<Control-r>", lambda _event: self.reset_board())

        self.refresh()
        self.set_status(spec.status_hint)
        self.show_menu()

    def _build_game_view(self) -> None:
        self.header = tk.Frame(self.game_frame, bg=APP_BG)
        self.header.pack(fill="x", padx=22, pady=(18, 8))

        tk.Label(
            self.header,
            text=self.spec.title,
            bg=APP_BG,
            fg=TEXT,
            font=("Segoe UI", 22, "bold"),
        ).pack(side="left")

        tk.Label(
            self.header,
            text=f"{self.board.width} x {self.board.height}",
            bg=APP_BG,
            fg=MUTED_TEXT,
            font=("Segoe UI", 10, "bold"),
        ).pack(side="right")

        self.board_canvas = BoardCanvas(
            self.game_frame,
            self.board,
            self.spec.theme,
            show_river=self.spec.show_river,
        )
        self.board_canvas.pack(padx=20, pady=(0, 14))
        self.board_canvas.bind("<Button-1>", self.on_click)

        self.controls = ControlBar(
            self.game_frame,
            self.undo_move,
            self.redo_move,
            self.reset_board,
            self.show_menu,
        )
        self.controls.pack(fill="x", padx=20, pady=(0, 10))

        self.status_bar = StatusBar(self.game_frame, self.spec.status_hint)
        self.status_bar.pack(fill="x", padx=20, pady=(0, 18))

    def _build_main_menu(self) -> None:
        shell = tk.Frame(self.menu_frame, bg=APP_BG)
        shell.pack(expand=True, padx=36, pady=28)

        preview = tk.Canvas(
            shell,
            width=300,
            height=230,
            bg=APP_BG,
            highlightthickness=0,
        )
        preview.pack(pady=(0, 18))
        self._draw_menu_preview(preview)

        tk.Label(
            shell,
            text=self.spec.title,
            bg=APP_BG,
            fg=TEXT,
            font=("Segoe UI", 34, "bold"),
        ).pack()

        tk.Label(
            shell,
            text=self.spec.menu_subtitle,
            bg=APP_BG,
            fg=MUTED_TEXT,
            font=("Segoe UI", 12),
            wraplength=520,
            justify="center",
        ).pack(pady=(8, 22))

        button_row = tk.Frame(shell, bg=APP_BG)
        button_row.pack()

        self.play_button = tk.Button(
            button_row,
            text="Play",
            command=lambda: self.start_game(reset=False),
            width=14,
        )
        style_button(
            self.play_button,
            bg=ACCENT_BG,
            active_bg=ACCENT_ACTIVE_BG,
            fg=ACCENT_TEXT,
        )
        self.play_button.pack(side="left", padx=6)

        self.new_game_button = tk.Button(
            button_row,
            text="New Game",
            command=lambda: self.start_game(reset=True),
            width=14,
        )
        style_button(self.new_game_button)
        self.new_game_button.pack(side="left", padx=6)

        self.rules_button = tk.Button(
            button_row,
            text="Rules",
            command=self._toggle_rules,
            width=14,
        )
        style_button(self.rules_button)
        self.rules_button.pack(side="left", padx=6)

        quit_button = tk.Button(button_row, text="Quit", command=self.destroy, width=14)
        style_button(quit_button)
        quit_button.pack(side="left", padx=6)

        self.rules_panel = tk.Frame(
            shell,
            bg=PANEL_BG,
            highlightbackground=PANEL_BORDER,
            highlightthickness=1,
        )

        rules = self.spec.rules_summary or (self.spec.status_hint,)
        for rule in rules:
            tk.Label(
                self.rules_panel,
                text=rule,
                bg=PANEL_BG,
                fg=TEXT,
                anchor="w",
                justify="left",
                wraplength=500,
                padx=16,
                pady=5,
                font=("Segoe UI", 10),
            ).pack(fill="x")

    def _draw_menu_preview(self, canvas: tk.Canvas) -> None:
        canvas_width = 300
        cell_size = min(24, 190 // max(self.board.width, self.board.height))
        board_width = cell_size * self.board.width
        board_height = cell_size * self.board.height
        origin_x = (canvas_width - board_width) // 2
        origin_y = 16

        canvas.create_rectangle(
            origin_x + 6,
            origin_y + 8,
            origin_x + board_width + 6,
            origin_y + board_height + 8,
            fill="#07090c",
            outline="",
        )
        canvas.create_rectangle(
            origin_x - 4,
            origin_y - 4,
            origin_x + board_width + 4,
            origin_y + board_height + 4,
            fill="#27313a",
            outline="#27313a",
        )

        for row in range(self.board.height):
            for col in range(self.board.width):
                color = (
                    self.spec.theme.light_color
                    if (row + col) % 2 == 0
                    else self.spec.theme.dark_color
                )
                x0 = origin_x + col * cell_size
                y0 = origin_y + row * cell_size
                canvas.create_rectangle(
                    x0,
                    y0,
                    x0 + cell_size,
                    y0 + cell_size,
                    fill=color,
                    outline="#1f2a32",
                )

        stones = (
            (1, 2, True),
            (2, 5, False),
            (4, 3, False),
            (5, 6, True),
        )
        for row, col, side in stones:
            fill = (
                self.spec.theme.piece_color_true
                if side
                else self.spec.theme.piece_color_false
            )
            x0 = origin_x + col * cell_size + 4
            y0 = origin_y + row * cell_size + 4
            x1 = x0 + cell_size - 8
            y1 = y0 + cell_size - 8
            canvas.create_oval(x0 + 2, y0 + 3, x1 + 2, y1 + 3, fill="#050608")
            canvas.create_oval(x0, y0, x1, y1, fill=fill, outline="")

    def show_menu(self) -> None:
        self.game_frame.pack_forget()
        self.play_button.config(text="Resume" if self._has_started else "Play")
        self.menu_frame.pack(fill="both", expand=True)

    def start_game(self, reset: bool = False) -> None:
        if reset:
            self.reset_board()

        self._has_started = True
        self.menu_frame.pack_forget()
        self.game_frame.pack(fill="both", expand=True)
        self.refresh()

    def _toggle_rules(self) -> None:
        if self.rules_panel.winfo_ismapped():
            self.rules_panel.pack_forget()
            self.rules_button.config(text="Rules")
            return

        self.rules_panel.pack(fill="x", pady=(18, 0))
        self.rules_button.config(text="Hide Rules")

    def refresh(self) -> None:
        self.board_canvas.render(self.selected_piece, self.valid_moves)

    def set_controls_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        cursor = "hand2" if enabled else "arrow"

        for button in (
            self.controls.undo_button,
            self.controls.redo_button,
            self.controls.reset_button,
        ):
            button.config(state=state, cursor=cursor)

        if self.controls.menu_button is not None:
            self.controls.menu_button.config(state=state, cursor=cursor)

    def clear_selection(self) -> None:
        self.selected_piece = None
        self.valid_moves = []

    def reset_board(self) -> None:
        self.game.reset()
        self.clear_selection()
        self.set_status("Board reset.")
        self.refresh()

    def undo_move(self) -> None:
        try:
            self.game.undo_move()
        except MoveHistoryError as exc:
            self.set_status(str(exc))
            return
        self.clear_selection()
        self.set_status("Move undone.")
        self.refresh()

    def redo_move(self) -> None:
        try:
            self.game.redo_move()
        except MoveHistoryError as exc:
            self.set_status(str(exc))
            return
        self.clear_selection()
        self.set_status("Move redone.")
        self.refresh()

    def select_piece(self, position: Coord) -> None:
        if self.game.is_over:
            self.clear_selection()
            self.set_status("Game is over.")
            return
        piece = self.board.at(position)
        if piece is None:
            self.clear_selection()
            self.set_status("Empty square.")
            return

        self.selected_piece = piece
        self.valid_moves = self.game.get_valid_moves(piece) or []
        self.set_status(f"Selected {piece.__class__.__name__} at {piece.position}.")

    def move_selected_piece(self, position: Coord) -> None:
        if self.selected_piece is None:
            return
        move_type = ""
        extra_info: dict[str, object] | None = None
        if self._needs_promotion(position):
            promotion_symbol = self._prompt_promotion_symbol()
            if promotion_symbol is None:
                self.set_status("Promotion cancelled.")
                self.clear_selection()
                return
            move_type = "PROMOTE"
            extra_info = {"promotion": promotion_symbol}
        try:
            self.game.move(
                self.selected_piece.position, position, move_type, extra_info
            )
        except InvalidMoveError as exc:
            self.set_status(str(exc))
        else:
            self.set_status(f"Moved to {position}.")
        self.clear_selection()

    def _needs_promotion(self, position: Coord) -> bool:
        if self.selected_piece is None:
            return False
        if self.selected_piece.__class__.__name__ != "Pawn":
            return False
        if not self.spec.promotion_choices:
            return False
        if self.selected_piece.side:
            return position.r == self.board.height - 1
        return position.r == 0

    def _prompt_promotion_symbol(self) -> str | None:
        if not self.spec.promotion_choices:
            return None

        response = simpledialog.askstring(
            "Promotion",
            f"{self.spec.promotion_prompt} ({'/'.join(self.spec.promotion_choices)})",
            parent=self,
        )
        if response is None:
            return None

        symbol = response.strip().upper()
        if symbol not in self.spec.promotion_choices:
            self.set_status(f"Invalid promotion piece: {response}")
            return None

        return symbol

    def on_click(self, event: tk.Event) -> None:
        position = self.board_canvas.position_from_event(event)
        if position is None:
            return

        clicked_piece = self.board.at(position)

        if self.selected_piece is None:
            self.select_piece(position)
        elif position in self.valid_moves:
            self.move_selected_piece(position)
        elif clicked_piece is None:
            self.clear_selection()
            self.set_status("Selection cleared.")
        else:
            self.select_piece(position)

        self.refresh()

    def set_status(self, message: str) -> None:
        summary = self._build_status_summary()
        text = f"{message} | {summary}" if summary else message
        self.status_bar.set(text)

    @staticmethod
    def _format_side(side: bool) -> str:
        return "First" if side else "Second"

    def _build_status_summary(self) -> str:
        scores = self.game.get_scores()
        parts: list[str] = []

        if self.game.outcome is not None:
            outcome = self.game.outcome
            if outcome.winner is None:
                parts.append(f"Draw: {outcome.reason}")
            else:
                winner = self._format_side(outcome.winner)
                parts.append(f"Winner: {winner} ({outcome.reason})")
        else:
            if self.game.current_side is not None:
                parts.append(f"Turn: {self._format_side(self.game.current_side)}")
            if self.game.current_phase is not None:
                parts.append(f"Phase: {self.game.current_phase}")

        if scores is not None:
            parts.append(f"Score F/S: {scores[True]}/{scores[False]}")

        return " | ".join(parts)
