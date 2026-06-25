import tkinter as tk

import pytest

from cynmeith import GameOutcome
from cynmeith.core.move_effects import RemovePieceEffect
from cynmeith.utils import Coord
from examples.exist.game import build_game_spec


def _put(game, row: int, col: int, side: bool = True) -> None:
    position = Coord(row, col)
    symbol = "X" if side else "x"
    game.board.set_at(position, game.board.factory.create_piece(symbol, position))


def test_exist_place_consumes_reserve_and_requires_end_turn_after_one_action() -> None:
    game = build_game_spec().create_game()

    assert game.can_move(Coord.null(), Coord(3, 3), "PLACE")
    game.move(Coord.null(), Coord(3, 3), "PLACE")

    placed_piece = game.board.at(Coord(3, 3))
    assert placed_piece is not None
    assert placed_piece.get_symbol_with_side() == "X"
    assert game.reserves.get_count(True) == 7
    assert game.current_side is True

    assert not game.can_move(Coord.null(), Coord(4, 4), "PLACE")
    assert game.can_move(Coord.null(), Coord.null(), "END_TURN")

    game.end_turn()
    assert game.current_side is False


def test_exist_place_capture_uses_adjacency_increase() -> None:
    game = build_game_spec().create_game()
    game.board.clear()

    _put(game, 3, 3, False)
    _put(game, 2, 2, True)
    _put(game, 2, 4, True)

    assert game.can_move(Coord.null(), Coord(4, 3), "PLACE")
    game.move(Coord.null(), Coord(4, 3), "PLACE")

    assert game.board.at(Coord(3, 3)) is None
    assert game.board.at(Coord(4, 3)) is not None
    assert game.reserves.get_count(True) == 6
    assert game.current_side is False


def test_exist_move_capture_uses_arrival_increase() -> None:
    game = build_game_spec().create_game()
    game.board.clear()

    _put(game, 3, 3, False)
    _put(game, 2, 2, True)
    _put(game, 2, 4, True)
    _put(game, 5, 3, True)

    assert game.can_move(Coord(5, 3), Coord(4, 3), "MOVE")
    game.move(Coord(5, 3), Coord(4, 3), "MOVE")

    assert game.board.at(Coord(3, 3)) is None
    assert game.board.at(Coord(4, 3)) is not None
    assert game.reserves.get_count(True) == 6
    assert game.current_side is False


def test_exist_preview_place_returns_capture_effects_without_mutation() -> None:
    game = build_game_spec().create_game()
    game.board.clear()

    _put(game, 3, 3, False)
    _put(game, 2, 2, True)
    _put(game, 2, 4, True)
    reserve_before = game.reserves.snapshot()
    current_side = game.current_side
    history_before = len(game.board.history.move_stack)

    preview = game.preview_move(Coord.null(), Coord(4, 3), "PLACE")

    effects = preview.extra_info["effects"] if preview.extra_info else []
    captured = [
        effect.position for effect in effects if isinstance(effect, RemovePieceEffect)
    ]
    assert preview.move_type == "PLACE"
    assert captured == [Coord(3, 3)]
    assert game.board.at(Coord(3, 3)) is not None
    assert game.board.at(Coord(4, 3)) is None
    assert game.reserves.snapshot() == reserve_before
    assert game.current_side == current_side
    assert len(game.board.history.move_stack) == history_before


def test_exist_preview_jump_returns_capture_effects_without_mutation() -> None:
    game = build_game_spec().create_game()
    game.board.clear()

    _put(game, 1, 1, True)
    _put(game, 2, 2, True)
    _put(game, 3, 0, True)
    _put(game, 3, 7, False)
    reserve_before = game.reserves.snapshot()
    current_side = game.current_side
    history_before = len(game.board.history.move_stack)

    preview = game.preview_move(Coord(1, 1), Coord(3, 3), "JUMP")

    effects = preview.extra_info["effects"] if preview.extra_info else []
    captured = [
        effect.position for effect in effects if isinstance(effect, RemovePieceEffect)
    ]
    assert preview.move_type == "JUMP"
    assert captured == [Coord(3, 7)]
    assert game.board.at(Coord(1, 1)) is not None
    assert game.board.at(Coord(3, 3)) is None
    assert game.board.at(Coord(3, 7)) is not None
    assert game.reserves.snapshot() == reserve_before
    assert game.current_side == current_side
    assert len(game.board.history.move_stack) == history_before


def test_exist_move_between_adjacent_squares_does_not_capture() -> None:
    game = build_game_spec().create_game()
    game.board.clear()

    _put(game, 3, 3, False)
    _put(game, 2, 2, True)
    _put(game, 4, 4, True)

    assert game.can_move(Coord(2, 2), Coord(2, 3), "MOVE")
    game.move(Coord(2, 2), Coord(2, 3), "MOVE")

    assert game.board.at(Coord(3, 3)) is not None
    assert game.board.at(Coord(2, 3)) is not None
    assert game.current_side is True


def test_exist_place_may_temporarily_break_line_rule_if_capture_fixes_it() -> None:
    game = build_game_spec().create_game()
    game.board.clear()

    _put(game, 3, 3, False)
    _put(game, 2, 2, True)
    _put(game, 4, 2, True)
    _put(game, 3, 5, True)

    assert game.can_move(Coord.null(), Coord(3, 4), "PLACE")
    game.move(Coord.null(), Coord(3, 4), "PLACE")

    assert game.board.at(Coord(3, 3)) is None
    assert game.board.at(Coord(3, 4)) is not None
    assert game.board.at(Coord(3, 5)) is not None


def test_exist_adjacency_restriction_allows_two_neighbors_but_not_three() -> None:
    game = build_game_spec().create_game()
    game.board.clear()

    _put(game, 2, 3, True)
    _put(game, 4, 4, True)

    assert game.can_move(Coord.null(), Coord(3, 4), "PLACE")

    _put(game, 3, 5, True)
    assert not game.can_move(Coord.null(), Coord(3, 4), "PLACE")


def test_exist_move_may_enter_full_line_when_capture_fixes_final_state() -> None:
    game = build_game_spec().create_game()
    game.board.clear()

    _put(game, 3, 3, False)
    _put(game, 2, 2, True)
    _put(game, 4, 2, True)
    _put(game, 3, 5, True)
    _put(game, 2, 5, True)

    assert game.can_move(Coord(2, 5), Coord(3, 4), "MOVE")
    game.move(Coord(2, 5), Coord(3, 4), "MOVE")

    assert game.board.at(Coord(3, 3)) is None
    assert game.board.at(Coord(3, 4)) is not None
    assert game.board.at(Coord(3, 5)) is not None


def test_exist_jump_line_capture_uses_three_piece_landing_line() -> None:
    game = build_game_spec().create_game()
    game.board.clear()

    _put(game, 1, 1, True)
    _put(game, 2, 2, True)
    _put(game, 3, 0, True)
    _put(game, 3, 7, False)

    assert game.can_move(Coord(1, 1), Coord(3, 3), "JUMP")
    game.move(Coord(1, 1), Coord(3, 3), "JUMP")

    assert game.board.at(Coord(3, 7)) is None
    assert game.board.at(Coord(3, 3)) is not None
    assert game.board.at(Coord(2, 2)) is not None
    assert game.reserves.get_count(True) == 6
    assert game.current_side is False


def test_exist_animation_plan_uses_place_spawn_side_and_jump_midpoint() -> None:
    spec = build_game_spec()
    try:
        app = spec.app_class(spec)
    except tk.TclError as exc:
        pytest.skip(f"Tk unavailable for animation-plan test: {exc}")

    try:
        app.withdraw()
        app.game.board.clear()
        place_preview = app.game.preview_move(Coord.null(), Coord(4, 3), "PLACE")
        place_plan = app._build_action_animation_plan(
            place_preview,
            {True: 8, False: 8},
            {True: 7, False: 8},
        )
        assert place_plan.spawn_origin is not None
        assert place_plan.spawn_origin[0] < app.board_canvas.board_center(place_plan.end)[0]

        _put(app.game, 1, 1, True)
        _put(app.game, 2, 2, True)
        _put(app.game, 3, 0, True)
        _put(app.game, 3, 7, False)
        jump_preview = app.game.preview_move(Coord(1, 1), Coord(3, 3), "JUMP")
        jump_plan = app._build_action_animation_plan(
            jump_preview,
            {True: 8, False: 8},
            {True: 9, False: 8},
        )
        assert jump_plan.jump_midpoint == Coord(2, 2)
    finally:
        app.destroy()


def test_exist_animation_hidden_positions_match_action_type() -> None:
    spec = build_game_spec()
    try:
        app = spec.app_class(spec)
    except tk.TclError as exc:
        pytest.skip(f"Tk unavailable for animation visibility test: {exc}")

    try:
        app.withdraw()

        place_plan = app._build_action_animation_plan(
            app.game.preview_move(Coord.null(), Coord(4, 3), "PLACE"),
            {True: 8, False: 8},
            {True: 7, False: 8},
        )
        assert app._animation_hidden_positions(place_plan, "travel") == [Coord(4, 3)]

        app.game.board.clear()
        _put(app.game, 1, 1, True)
        _put(app.game, 2, 2, True)
        _put(app.game, 3, 0, True)
        _put(app.game, 3, 7, False)
        jump_plan = app._build_action_animation_plan(
            app.game.preview_move(Coord(1, 1), Coord(3, 3), "JUMP"),
            {True: 8, False: 8},
            {True: 9, False: 8},
        )
        assert app._animation_hidden_positions(jump_plan, "travel") == [
            Coord(1, 1),
            Coord(3, 3),
        ]
        assert app._animation_hidden_positions(jump_plan, "capture") == [Coord(3, 7)]

        app.game.board.clear()
        _put(app.game, 5, 3, True)
        move_plan = app._build_action_animation_plan(
            app.game.preview_move(Coord(5, 3), Coord(4, 3), "MOVE"),
            {True: 8, False: 8},
            {True: 8, False: 8},
        )
        assert app._animation_hidden_positions(move_plan, "travel") == [
            Coord(5, 3),
            Coord(4, 3),
        ]
    finally:
        app.destroy()


def test_exist_animation_reserve_counts_stay_on_before_until_final_phase() -> None:
    spec = build_game_spec()
    try:
        app = spec.app_class(spec)
    except tk.TclError as exc:
        pytest.skip(f"Tk unavailable for reserve sequencing test: {exc}")

    try:
        app.withdraw()
        app.game.board.clear()
        _put(app.game, 3, 3, False)
        _put(app.game, 2, 2, True)
        _put(app.game, 2, 4, True)
        plan = app._build_action_animation_plan(
            app.game.preview_move(Coord.null(), Coord(4, 3), "PLACE"),
            {True: 8, False: 8},
            {True: 8, False: 7},
        )
        assert app._reserve_counts_for_phase(plan, "travel") == {True: 8, False: 8}
        assert app._reserve_counts_for_phase(plan, "landing") == {True: 8, False: 8}
        assert app._reserve_counts_for_phase(plan, "capture") == {True: 8, False: 8}
        assert app._reserve_counts_for_phase(plan, "reserve") == {True: 8, False: 7}
    finally:
        app.destroy()


def test_exist_jump_does_not_capture_by_adjacency_pressure() -> None:
    game = build_game_spec().create_game()
    game.board.clear()

    _put(game, 1, 3, True)
    _put(game, 2, 3, True)
    _put(game, 4, 4, False)
    _put(game, 4, 5, True)
    _put(game, 5, 4, True)

    assert not game.can_move(Coord(1, 3), Coord(3, 3), "JUMP")


def test_exist_second_action_cannot_capture() -> None:
    game = build_game_spec().create_game()
    game.board.clear()

    _put(game, 3, 3, False)
    _put(game, 2, 2, True)
    _put(game, 4, 2, True)
    _put(game, 7, 0, True)

    assert game.can_move(Coord(7, 0), Coord(7, 1), "MOVE")
    game.move(Coord(7, 0), Coord(7, 1), "MOVE")

    assert game.current_side is True
    assert not game.can_move(Coord.null(), Coord(3, 4), "PLACE")


def test_exist_undo_and_redo_restore_reserves() -> None:
    game = build_game_spec().create_game()

    game.move(Coord.null(), Coord(2, 2), "PLACE")
    game.end_turn()

    assert game.current_side is False
    assert game.reserves.get_count(True) == 7

    game.undo_move()
    assert game.current_side is True
    assert game.reserves.get_count(True) == 7

    game.undo_move()
    assert game.board.at(Coord(2, 2)) is None
    assert game.reserves.get_count(True) == 8

    game.redo_move()
    game.redo_move()
    assert game.board.at(Coord(2, 2)) is not None
    assert game.current_side is False
    assert game.reserves.get_count(True) == 7


def test_exist_harmony_triggers_after_first_action_on_legal_16_piece_board() -> None:
    game = build_game_spec().create_game()
    game.board.clear()

    legal_full_board = [
        Coord(0, 0),
        Coord(0, 1),
        Coord(1, 0),
        Coord(1, 3),
        Coord(2, 2),
        Coord(2, 5),
        Coord(3, 6),
        Coord(3, 7),
        Coord(4, 1),
        Coord(4, 3),
        Coord(5, 6),
        Coord(5, 7),
        Coord(6, 2),
        Coord(6, 4),
        Coord(7, 4),
        Coord(7, 5),
    ]
    missing = legal_full_board[14]

    for index, position in enumerate(legal_full_board):
        if position == missing:
            continue
        _put(game, position.r, position.c, side=index % 2 == 0)

    assert game.can_move(Coord.null(), missing, "PLACE")
    game.move(Coord.null(), missing, "PLACE")

    assert game.outcome == GameOutcome(
        None,
        "draw",
        "Harmony: all 16 pieces are on the board.",
    )
    assert game.turn_policy.snapshot().actions_this_turn == 1
