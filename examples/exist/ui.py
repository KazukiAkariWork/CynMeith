from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from time import perf_counter

from cynmeith.core.move_effects import RemovePieceEffect
from cynmeith.utils import Coord, InvalidMoveError, MoveHistoryError
from cynmeith.utils.aliases import Move
from examples.ui.app import TkGameApp
from examples.ui.canvas import BoardCanvasOverlay, CanvasPieceOverlay, CanvasPulseOverlay
from examples.ui.spec import GameSpec
from examples.ui.widgets import (
    ACCENT_ACTIVE_BG,
    ACCENT_BG,
    ACCENT_TEXT,
    DISABLED_BG,
    DISABLED_TEXT,
    MUTED_TEXT,
    PANEL_BG,
    PANEL_BORDER,
    TEXT,
    style_button,
)


@dataclass(frozen=True)
class ActionAnimationPlan:
    action_type: str
    side: bool
    symbol: str
    start: Coord
    end: Coord
    spawn_origin: tuple[float, float] | None
    jump_midpoint: Coord | None
    captured_positions: tuple[Coord, ...]
    reserve_before: dict[bool, int]
    reserve_after: dict[bool, int]


class ExistTkGameApp(TkGameApp):
    ANIMATION_TICK_MS = 16
    PLACE_DURATION = 460
    MOVE_DURATION = 360
    JUMP_DURATION = 540
    LANDING_DURATION = 150
    SETTLE_PAUSE_MS = 90
    CAPTURE_DURATION = 200
    RESERVE_FLASH_MS = 240

    def __init__(self, spec: GameSpec):
        self._animation_in_progress = False
        self._reserve_display_override: dict[bool, int] | None = None
        self._active_animation_plan: ActionAnimationPlan | None = None
        self._canvas_overlay = BoardCanvasOverlay()
        self._hidden_positions: list[Coord] = []
        self._default_reserve_label_bg: str | None = None

        super().__init__(spec)

        self.place_mode = False
        self.place_valid_positions: list[Coord] = []
        self.place_invalid_positions: list[Coord] = []
        self.jump_moves: list[Coord] = []
        self.reserves = self.game.reserves
        tk.Label(
            self.header,
            text="Original Animated",
            bg=ACCENT_BG,
            fg=ACCENT_TEXT,
            padx=10,
            pady=4,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="right", padx=(0, 12))
        self.bind("p", lambda _event: self.toggle_place_mode())
        self.bind("P", lambda _event: self.toggle_place_mode())
        self.bind("<Return>", lambda _event: self.end_turn())
        self.bind("<Escape>", lambda _event: self._cancel_current_action())

        self.reserve_frame = tk.Frame(
            self.game_frame,
            bg=PANEL_BG,
            highlightbackground=PANEL_BORDER,
            highlightthickness=1,
        )
        self.reserve_frame.pack(
            fill="x",
            padx=20,
            pady=(0, 10),
            before=self.controls,
        )

        self.action_frame = tk.Frame(self.reserve_frame, bg=PANEL_BG)
        self.action_frame.pack(side="left", padx=(12, 8), pady=10)

        self.place_button = tk.Button(
            self.action_frame,
            text="Place",
            command=self.toggle_place_mode,
            width=11,
        )
        style_button(
            self.place_button,
            bg=ACCENT_BG,
            active_bg=ACCENT_ACTIVE_BG,
            fg=ACCENT_TEXT,
        )
        self.place_button.pack(side="left", padx=(0, 6))

        self.end_turn_button = tk.Button(
            self.action_frame,
            text="End Turn",
            command=self.end_turn,
            width=11,
        )
        self._style_end_turn_button(False)
        self.end_turn_button.pack(side="left", padx=(0, 0))

        self.info_frame = tk.Frame(self.reserve_frame, bg=PANEL_BG)
        self.info_frame.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(8, 12),
            pady=10,
        )
        self.info_top = tk.Frame(self.info_frame, bg=PANEL_BG)
        self.info_top.pack(fill="x")
        self.reserve_label = tk.Label(
            self.info_top,
            text="",
            width=27,
            anchor="w",
            bg="#12151a",
            fg=TEXT,
            padx=12,
            pady=8,
            font=("Segoe UI", 10, "bold"),
        )
        self.reserve_label.pack(side="left", padx=(0, 8))

        self.turn_info_label = tk.Label(
            self.info_top,
            text="",
            anchor="w",
            bg="#232b35",
            fg=TEXT,
            padx=12,
            pady=8,
            font=("Segoe UI", 10, "bold"),
        )
        self.turn_info_label.pack(
            side="left",
            fill="x",
            expand=True,
        )

        self.context_label = tk.Label(
            self.info_frame,
            text="",
            anchor="w",
            bg=PANEL_BG,
            fg=MUTED_TEXT,
            padx=2,
            pady=4,
            font=("Segoe UI", 9),
        )
        self.context_label.pack(fill="x", pady=(6, 0))

        self.update_reserve_display()
        self._default_reserve_label_bg = self.reserve_label.cget("bg")

    def _set_place_button_active(self, active: bool) -> None:
        if active:
            style_button(
                self.place_button,
                bg=ACCENT_ACTIVE_BG,
                active_bg=ACCENT_ACTIVE_BG,
                fg=ACCENT_TEXT,
            )
            return

        style_button(
            self.place_button,
            bg=ACCENT_BG,
            active_bg=ACCENT_ACTIVE_BG,
            fg=ACCENT_TEXT,
        )

    def _style_end_turn_button(self, enabled: bool) -> None:
        if enabled:
            self.end_turn_button.config(state="normal", cursor="hand2")
            style_button(
                self.end_turn_button,
                bg="#237c8f",
                active_bg="#2d9bb0",
                fg="#f8fafc",
            )
            return

        self.end_turn_button.unbind("<Enter>")
        self.end_turn_button.unbind("<Leave>")
        self.end_turn_button.config(
            state="disabled",
            bg=DISABLED_BG,
            activebackground=DISABLED_BG,
            fg=DISABLED_TEXT,
            activeforeground=DISABLED_TEXT,
            disabledforeground=DISABLED_TEXT,
            cursor="arrow",
            relief="flat",
            bd=0,
            padx=14,
            pady=8,
            font=("Segoe UI", 10, "bold"),
        )

    def _clear_action_modes(self) -> None:
        self.place_mode = False
        self.place_valid_positions = []
        self.place_invalid_positions = []
        self._set_place_button_active(False)

    def toggle_place_mode(self) -> None:
        if self._animation_in_progress:
            return
        current_side = self.game.current_side
        if current_side is None or not self.reserves.has_pieces(current_side):
            self.set_status("No reserve pieces available for the current player.")
            return

        self.place_mode = not self.place_mode
        self.clear_selection()
        if self.place_mode:
            self._refresh_place_targets()
            self._set_place_button_active(True)
            self.set_status(
                f"Place mode on. {len(self.place_valid_positions)} legal squares."
            )
        else:
            self.place_valid_positions = []
            self.place_invalid_positions = []
            self._set_place_button_active(False)
            self.set_status("Place mode off.")
        self.refresh()

    def _cancel_current_action(self) -> None:
        if self._animation_in_progress:
            return
        self._clear_action_modes()
        self.clear_selection()
        self.set_status("Selection cleared.")
        self.refresh()

    def end_turn(self) -> None:
        if self._animation_in_progress:
            return
        try:
            self.game.end_turn()
        except InvalidMoveError as exc:
            self.set_status(str(exc))
            return

        self._clear_action_modes()
        self.clear_selection()
        self.set_status("Turn ended.")
        self.refresh()

    def update_reserve_display(self) -> None:
        if not hasattr(self, "reserve_label") or not hasattr(self, "turn_info_label"):
            return

        reserve_counts = self._reserve_display_override or self.reserves.snapshot()
        white_count = reserve_counts[True]
        black_count = reserve_counts[False]
        self.reserve_label.config(text=f"White reserve {white_count}   Black {black_count}")

        turn_info = self.game.turn_policy.get_turn_info()
        self._style_end_turn_button(
            bool(turn_info["can_end_turn"]) and not self._animation_in_progress
        )
        current_side = self.game.current_side
        if self._animation_in_progress or current_side is None:
            self.place_button.config(state="disabled")
        elif self.reserves.has_pieces(current_side):
            self.place_button.config(state="normal", cursor="hand2")
        else:
            self.place_button.config(state="disabled", cursor="arrow")

        self.turn_info_label.config(
            text=(
                f"[Original Animated] {turn_info['side']} turn  |  "
                f"{turn_info['actions_used']}/{turn_info['max_actions']} actions"
            )
        )
        self.context_label.config(text=self._build_context_text(turn_info))

    def _build_context_text(self, turn_info: dict[str, object]) -> str:
        if self.game.outcome is not None:
            return self.game.outcome.reason
        if self.place_mode:
            return (
                f"Place active: {len(self.place_valid_positions)} legal, "
                f"{len(self.place_invalid_positions)} blocked"
            )
        if self.selected_piece is not None:
            move_count = len(
                [position for position in self.valid_moves if position not in self.jump_moves]
            )
            return f"Selected {self._format_coord(self.selected_piece.position)}: {move_count} moves, {len(self.jump_moves)} jumps"
        turn_type = str(turn_info["turn_type"])
        can_end = "End Turn available" if turn_info["can_end_turn"] else "End Turn locked"
        return f"{turn_type}. {can_end}."

    def _refresh_place_targets(self) -> None:
        self.place_valid_positions = []
        self.place_invalid_positions = []
        for position in self.board.iter_positions():
            if not self.board.is_empty(position):
                continue
            if self.game.can_move(Coord.null(), position, "PLACE"):
                self.place_valid_positions.append(position)
            else:
                self.place_invalid_positions.append(position)

    def clear_selection(self) -> None:
        super().clear_selection()
        self.jump_moves = []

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
        if piece.side != self.game.current_side:
            self.clear_selection()
            self.set_status("That is not the current player's piece.")
            return

        self.selected_piece = piece
        move_targets = self.game.get_valid_moves(piece) or []
        jump_targets = [
            destination
            for destination in self.board.iter_positions()
            if self.game.can_move(piece.position, destination, "JUMP")
        ]
        self.jump_moves = jump_targets
        self.valid_moves = self._merge_unique_positions(move_targets, jump_targets)
        self.set_status(
            f"Selected {self._format_coord(piece.position)}. "
            f"Moves {len(move_targets)}, jumps {len(jump_targets)}."
        )

    @staticmethod
    def _merge_unique_positions(*groups: list[Coord]) -> list[Coord]:
        merged: list[Coord] = []
        for group in groups:
            for position in group:
                if position not in merged:
                    merged.append(position)
        return merged

    def on_click(self, event: tk.Event) -> None:
        if self._animation_in_progress:
            return
        position = self.board_canvas.position_from_event(event)
        if position is None:
            return

        if self.game.is_over:
            self.clear_selection()
            self.set_status("Game is over.")
            return

        if self.place_mode:
            self.attempt_place(position)
            return

        super().on_click(event)

    def attempt_place(self, position: Coord) -> None:
        if self._animation_in_progress:
            return
        if not self.board.is_empty(position):
            self.set_status("That square is already occupied.")
            return
        if position in self.place_invalid_positions:
            self.set_status(f"{self._format_coord(position)} is blocked for Place.")
            return

        reserve_before = self.reserves.snapshot()
        try:
            resolved_move = self.game.preview_move(Coord.null(), position, "PLACE")
            self.game.move(Coord.null(), position, "PLACE")
        except InvalidMoveError as exc:
            self.set_status(f"Cannot place there: {exc}")
            self._refresh_place_targets()
            self.refresh()
            return
        else:
            self.set_status(f"Placed at {self._format_coord(position)}.")

        reserve_after = self.reserves.snapshot()
        plan = self._build_action_animation_plan(
            resolved_move,
            reserve_before,
            reserve_after,
        )
        self._clear_action_modes()
        self.clear_selection()
        self._start_action_animation(plan)

    def move_selected_piece(self, position: Coord) -> None:
        if self._animation_in_progress:
            return
        if self.selected_piece is None:
            return

        action_type = "JUMP" if position in self.jump_moves else "MOVE"
        reserve_before = self.reserves.snapshot()
        try:
            resolved_move = self.game.preview_move(
                self.selected_piece.position,
                position,
                action_type,
            )
            self.game.move(self.selected_piece.position, position, action_type)
        except InvalidMoveError as exc:
            self.set_status(str(exc))
        else:
            verb = "Jumped" if action_type == "JUMP" else "Moved"
            self.set_status(f"{verb} to {self._format_coord(position)}.")
            reserve_after = self.reserves.snapshot()
            plan = self._build_action_animation_plan(
                resolved_move,
                reserve_before,
                reserve_after,
            )
            self._clear_action_modes()
            self.clear_selection()
            self._start_action_animation(plan)
            return

        self._clear_action_modes()
        self.clear_selection()
        self.refresh()

    def reset_board(self) -> None:
        if self._animation_in_progress:
            return
        self._clear_action_modes()
        super().reset_board()
        self.update_reserve_display()

    def undo_move(self) -> None:
        if self._animation_in_progress:
            return
        try:
            self.game.undo_move()
        except MoveHistoryError as exc:
            self.set_status(str(exc))
            return

        self._clear_action_modes()
        self.clear_selection()
        self.set_status("Move undone.")
        self.refresh()

    def redo_move(self) -> None:
        if self._animation_in_progress:
            return
        try:
            self.game.redo_move()
        except MoveHistoryError as exc:
            self.set_status(str(exc))
            return

        self._clear_action_modes()
        self.clear_selection()
        self.set_status("Move redone.")
        self.refresh()

    def refresh(self) -> None:
        if not hasattr(self, "place_mode"):
            super().refresh()
            return

        if hasattr(self, "reserves"):
            self.update_reserve_display()

        if self.place_mode:
            self.board_canvas.render(
                self.selected_piece,
                self.place_valid_positions,
                self.place_invalid_positions,
                overlay=self._canvas_overlay,
                hidden_positions=self._hidden_positions,
                suppress_hover=self._animation_in_progress,
            )
            return

        move_targets = [
            position for position in self.valid_moves if position not in self.jump_moves
        ]
        self.board_canvas.render(
            self.selected_piece,
            move_targets,
            jump_moves=self.jump_moves,
            overlay=self._canvas_overlay,
            hidden_positions=self._hidden_positions,
            suppress_hover=self._animation_in_progress,
        )

    @staticmethod
    def _format_side(side: bool) -> str:
        return "White" if side else "Black"

    @staticmethod
    def _format_coord(position: Coord) -> str:
        if not position:
            return "--"
        return f"{chr(ord('A') + position.c)}{position.r + 1}"

    def show_menu(self) -> None:
        if self._animation_in_progress:
            return
        super().show_menu()

    @staticmethod
    def _ease_out(t: float) -> float:
        return 1 - ((1 - t) ** 3)

    @staticmethod
    def _ease_in_out(t: float) -> float:
        return 4 * t * t * t if t < 0.5 else 1 - (((-2 * t + 2) ** 3) / 2)

    @staticmethod
    def _lerp(start: float, end: float, progress: float) -> float:
        return start + (end - start) * progress

    @staticmethod
    def _extract_captured_positions(move: Move) -> tuple[Coord, ...]:
        if not isinstance(move.extra_info, dict):
            return ()
        effects = move.extra_info.get("effects")
        if not isinstance(effects, list):
            return ()
        return tuple(
            effect.position
            for effect in effects
            if isinstance(effect, RemovePieceEffect)
        )

    @staticmethod
    def _jump_midpoint(start: Coord, end: Coord) -> Coord | None:
        delta = end - start
        if max(abs(delta.r), abs(delta.c)) != 2:
            return None
        return Coord((start.r + end.r) // 2, (start.c + end.c) // 2)

    def _build_action_animation_plan(
        self,
        resolved_move: Move,
        reserve_before: dict[bool, int],
        reserve_after: dict[bool, int],
    ) -> ActionAnimationPlan:
        action_type = resolved_move.move_type.upper()
        side = self.game.current_side if action_type == "END_TURN" else True
        symbol = "X"

        actor_piece = None
        if isinstance(resolved_move.extra_info, dict):
            actor_piece = resolved_move.extra_info.get("actor_piece")
        if actor_piece is not None:
            side = actor_piece.side
            symbol = actor_piece.symbol.upper()
        elif action_type in {"MOVE", "JUMP"}:
            current_piece = self.board.at(resolved_move.end)
            if current_piece is not None:
                side = current_piece.side
                symbol = current_piece.symbol.upper()

        spawn_origin = None
        if action_type == "PLACE":
            target_x, target_y = self.board_canvas.board_center(resolved_move.end)
            spawn_origin = (self.board_canvas.board_edge_x(side), target_y)

        return ActionAnimationPlan(
            action_type=action_type,
            side=side,
            symbol=symbol,
            start=resolved_move.start,
            end=resolved_move.end,
            spawn_origin=spawn_origin,
            jump_midpoint=self._jump_midpoint(resolved_move.start, resolved_move.end),
            captured_positions=self._extract_captured_positions(resolved_move),
            reserve_before=dict(reserve_before),
            reserve_after=dict(reserve_after),
        )

    @staticmethod
    def _animation_hidden_positions(
        plan: ActionAnimationPlan,
        phase: str,
    ) -> list[Coord]:
        if phase == "travel":
            if plan.action_type == "PLACE":
                return [plan.end]
            return [plan.start, plan.end]
        if phase == "capture":
            return list(plan.captured_positions)
        return []

    @staticmethod
    def _reserve_counts_for_phase(
        plan: ActionAnimationPlan,
        phase: str,
    ) -> dict[bool, int]:
        if phase in {"travel", "landing", "capture"}:
            return dict(plan.reserve_before)
        return dict(plan.reserve_after)

    def _set_action_controls_enabled(self, enabled: bool) -> None:
        self.set_controls_enabled(enabled)
        state = "normal" if enabled else "disabled"
        cursor = "hand2" if enabled else "arrow"
        self.place_button.config(state=state, cursor=cursor)
        if enabled:
            self.update_reserve_display()
        else:
            self.end_turn_button.config(state="disabled", cursor="arrow")

    def _start_action_animation(self, plan: ActionAnimationPlan) -> None:
        self._animation_in_progress = True
        self._active_animation_plan = plan
        self._reserve_display_override = self._reserve_counts_for_phase(plan, "travel")
        self._set_action_controls_enabled(False)
        self._play_travel_animation(plan)

    def _play_travel_animation(self, plan: ActionAnimationPlan) -> None:
        end_x, end_y = self.board_canvas.board_center(plan.end)
        start_x, start_y = (
            plan.spawn_origin
            if plan.action_type == "PLACE" and plan.spawn_origin is not None
            else self.board_canvas.board_center(plan.start)
        )
        duration = {
            "PLACE": self.PLACE_DURATION,
            "MOVE": self.MOVE_DURATION,
            "JUMP": self.JUMP_DURATION,
        }.get(plan.action_type, self.MOVE_DURATION)
        easing = self._ease_out if plan.action_type == "PLACE" else self._ease_in_out
        started_at = perf_counter()

        def tick() -> None:
            elapsed_ms = (perf_counter() - started_at) * 1000
            raw_progress = min(1.0, elapsed_ms / duration)
            progress = easing(raw_progress)
            center_x = self._lerp(start_x, end_x, progress)
            center_y = self._lerp(start_y, end_y, progress)

            arc_height = 0.0
            if plan.action_type == "PLACE":
                arc_height = self.board_canvas.cell_size * 0.55
            elif plan.action_type == "JUMP":
                arc_height = self.board_canvas.cell_size * 1.15

            overlay_y = center_y - (4 * arc_height * progress * (1 - progress))
            halo_radius = (self.board_canvas.cell_size * 0.22) + (
                self.board_canvas.cell_size * 0.18 * progress
            )
            scale = 1.18 if plan.action_type == "MOVE" else 1.24
            self._reserve_display_override = self._reserve_counts_for_phase(plan, "travel")
            self._hidden_positions = self._animation_hidden_positions(plan, "travel")
            self._canvas_overlay = BoardCanvasOverlay(
                pulses=[
                    CanvasPulseOverlay(
                        center_x=center_x,
                        center_y=overlay_y,
                        radius=halo_radius,
                        width=3,
                        color="#f6d47e" if plan.side else "#7dd3fc",
                    )
                ],
                piece_overlays=[
                    CanvasPieceOverlay(
                        symbol=plan.symbol,
                        side=plan.side,
                        center_x=center_x,
                        center_y=overlay_y,
                        scale=scale,
                        outline_color="#fff6d5" if plan.side else "#dbeafe",
                        shadow_scale=1.35,
                    )
                ]
            )
            self.refresh()

            if raw_progress < 1.0:
                self.after(self.ANIMATION_TICK_MS, tick)
                return

            self._play_landing_pulse(plan)

        tick()

    def _play_landing_pulse(self, plan: ActionAnimationPlan) -> None:
        center_x, center_y = self.board_canvas.board_center(plan.end)
        started_at = perf_counter()

        def tick() -> None:
            elapsed_ms = (perf_counter() - started_at) * 1000
            progress = min(1.0, elapsed_ms / self.LANDING_DURATION)
            radius = 14 + (self.board_canvas.cell_size * 0.34 * progress)
            width = max(2.0, 6.0 - (progress * 3.0))
            self._reserve_display_override = self._reserve_counts_for_phase(plan, "landing")
            self._hidden_positions = []
            self._canvas_overlay = BoardCanvasOverlay(
                pulses=[
                    CanvasPulseOverlay(
                        center_x=center_x,
                        center_y=center_y,
                        radius=radius,
                        width=width,
                        color=self.board_canvas.theme.selected_color,
                    )
                ]
            )
            self.refresh()

            if progress < 1.0:
                self.after(self.ANIMATION_TICK_MS, tick)
                return

            self.after(self.SETTLE_PAUSE_MS, lambda: self._play_capture_animation(plan))

        tick()

    def _play_capture_animation(self, plan: ActionAnimationPlan) -> None:
        if not plan.captured_positions:
            self._finalize_action_animation(plan)
            return

        started_at = perf_counter()

        def tick() -> None:
            elapsed_ms = (perf_counter() - started_at) * 1000
            progress = min(1.0, elapsed_ms / self.CAPTURE_DURATION)
            scale = max(0.08, 1 - (0.92 * progress))
            lift_y = self.board_canvas.cell_size * 0.34 * progress
            overlays: list[CanvasPieceOverlay] = []
            for position in plan.captured_positions:
                center_x, center_y = self.board_canvas.board_center(position)
                overlays.append(
                    CanvasPieceOverlay(
                        symbol="X",
                        side=not plan.side,
                        center_x=center_x,
                        center_y=center_y,
                        scale=scale,
                        lift_y=lift_y,
                        outline_color="#fca5a5",
                        shadow_scale=1.25,
                    )
                )

            self._reserve_display_override = self._reserve_counts_for_phase(plan, "capture")
            self._canvas_overlay = BoardCanvasOverlay(piece_overlays=overlays)
            self._hidden_positions = self._animation_hidden_positions(plan, "capture")
            self.refresh()

            if progress < 1.0:
                self.after(self.ANIMATION_TICK_MS, tick)
                return

            self._finalize_action_animation(plan)

        tick()

    def _finalize_action_animation(self, plan: ActionAnimationPlan) -> None:
        self._reserve_display_override = self._reserve_counts_for_phase(plan, "reserve")
        self._canvas_overlay = BoardCanvasOverlay()
        self._hidden_positions = []
        self.update_reserve_display()
        self.refresh()
        self._flash_reserve_label()

    def _flash_reserve_label(self) -> None:
        flash_bg = "#4f6f2f"
        default_bg = self._default_reserve_label_bg or "#12151a"
        default_fg = self.reserve_label.cget("fg")
        self.reserve_label.config(bg=flash_bg, fg="#fff8d8")

        def finish() -> None:
            self.reserve_label.config(bg=default_bg, fg=default_fg)
            self._animation_in_progress = False
            self._reserve_display_override = None
            self._active_animation_plan = None
            self._canvas_overlay = BoardCanvasOverlay()
            self._hidden_positions = []
            self._set_action_controls_enabled(True)
            self.refresh()

        self.after(self.RESERVE_FLASH_MS, finish)
