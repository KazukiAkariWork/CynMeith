from __future__ import annotations

from cynmeith import Board, BoardSimulation, MoveManager
from cynmeith.core.move_effects import EffectPresets
from cynmeith.utils import Coord, Move


class ExistManager(MoveManager):
    """
    Exist move resolver.

    Supported actions:
    - PLACE: spend one reserve piece to place on an empty square
    - MOVE: move an on-board piece one square in any direction
    - JUMP: jump one allied piece over an adjacent allied piece to the
      symmetric empty square beyond it
    - END_TURN: finish a one-action non-capture turn

    Current rule interpretation:
    - simulate first, capture second, validate resulting board last
    - PLACE and MOVE capture only when the arrival at the destination raises
      an adjacent enemy from exactly 2 adjacent pieces to exactly 3
    - JUMP captures only by lines through the landing square that contain
      exactly 3 pieces: the jumper, one other ally, and one enemy
    - captures are marked from the temporary post-action board, removed
      simultaneously, and only then are global restrictions re-validated
    """

    def resolve_move(self, move: Move) -> Move | None:
        action_type = self._normalize_action_type(move.move_type)

        if action_type == "END_TURN":
            return self._resolve_end_turn(move)
        if action_type == "PLACE":
            return self._resolve_place(move)
        if action_type == "MOVE":
            return self._resolve_move_existing(move)
        if action_type == "JUMP":
            return self._resolve_jump(move)

        return None

    def _resolve_end_turn(self, move: Move) -> Move | None:
        """Resolve the synthetic action used to manually end a 1-action turn."""
        side = self._extract_side(move)
        if side is None:
            return None

        extra = self._build_extra_info(move)
        extra["move_actor"] = False
        extra["actor_piece"] = self._create_actor_piece(side)
        return Move(move.start, move.end, "END_TURN", extra)

    def _resolve_place(self, move: Move) -> Move | None:
        """
        Resolve a reserve placement.

        Approach:
        1. Simulate the newly placed piece.
        2. Detect captures on the temporary position.
        3. Remove captured enemy pieces.
        4. Re-check full board legality after captures.
        """
        side = self._extract_side(move)
        if side is None:
            return None
        if not self.board.is_in_bounds(move.end) or not self.board.is_empty(move.end):
            return None

        simulation = BoardSimulation(self.board)
        placed_piece = simulation.factory.create_piece(
            "X" if side else "x",
            move.end,
        )
        if placed_piece is None:
            return None
        simulation._set_at(move.end, placed_piece)

        captured_positions = self._find_adjacency_captures(
            self.board,
            simulation,
            move.end,
            side,
        )
        if captured_positions:
            self._remove_positions(simulation, captured_positions)

        # All global restrictions are checked only on the post-capture board.
        if not self._board_obeys_restrictions(simulation):
            return None

        extra = self._build_extra_info(move)
        extra["move_actor"] = False
        extra["actor_piece"] = self._create_actor_piece(side)

        effects = [
            *EffectPresets.drop("X", side=side, position=move.end),
            *EffectPresets.captures(*captured_positions),
        ]
        extra["effects"] = effects
        return Move(move.start, move.end, "PLACE", extra)

    def _resolve_move_existing(self, move: Move) -> Move | None:
        """
        Resolve a normal adjacent move for an on-board Exist piece.

        Approach:
        - simulate the moved piece first
        - derive adjacency captures by comparing the pre-action board with the
          temporary post-move board
        - apply captures in simulation before the final legality check
        """
        if not self.board.is_in_bounds(move.start) or not self.board.is_in_bounds(move.end):
            return None

        piece = self.board.at(move.start)
        if piece is None or piece.symbol.upper() != "X":
            return None
        if not self.board.is_empty(move.end):
            return None
        if piece.position.chebyshev_to(move.end) != 1:
            return None

        simulation = BoardSimulation(self.board)
        actor = simulation.at(move.start)
        if actor is None:
            return None
        simulation._apply_move(move, actor)

        captured_positions = self._find_adjacency_captures(
            self.board,
            simulation,
            move.end,
            piece.side,
        )
        if captured_positions:
            self._remove_positions(simulation, captured_positions)

        if not self._board_obeys_restrictions(simulation):
            return None

        extra = self._build_extra_info(move)
        extra["effects"] = EffectPresets.captures(*captured_positions)
        return Move(move.start, move.end, "MOVE", extra)

    def _resolve_jump(self, move: Move) -> Move | None:
        """
        Resolve a jump over an adjacent allied piece.

        The jumping piece moves two squares in any straight or diagonal
        direction. The midpoint must contain an allied piece, and the landing
        square must be empty. Jumps capture by making a line through the
        landing square contain exactly the jumper, one other ally, and one
        enemy.
        """
        if not self.board.is_in_bounds(move.start) or not self.board.is_in_bounds(move.end):
            return None

        piece = self.board.at(move.start)
        if piece is None or piece.symbol.upper() != "X":
            return None
        if not self.board.is_empty(move.end):
            return None
        if not self._is_valid_jump_geometry(move.start, move.end):
            return None

        midpoint = self._jump_midpoint(move.start, move.end)
        jumped_piece = self.board.at(midpoint)
        if jumped_piece is None or jumped_piece.side != piece.side:
            return None

        simulation = BoardSimulation(self.board)
        actor = simulation.at(move.start)
        if actor is None:
            return None
        simulation._apply_move(move, actor)

        captured_positions = self._find_jump_line_captures(
            simulation,
            move.end,
            piece.side,
        )
        if captured_positions:
            self._remove_positions(simulation, captured_positions)

        if not self._board_obeys_restrictions(simulation):
            return None

        extra = self._build_extra_info(move)
        extra["effects"] = EffectPresets.captures(*captured_positions)
        return Move(move.start, move.end, "JUMP", extra)

    def _find_jump_line_captures(
        self,
        board: Board | BoardSimulation,
        destination: Coord,
        moving_side: bool,
    ) -> list[Coord]:
        """
        Return enemy positions captured by the jump line-capture rule.

        A line through the landing square captures when the temporary board
        contains exactly 3 pieces on that full row, column, or diagonal:
        the jumper at destination, one other allied piece, and one enemy.
        """
        captured: list[Coord] = []
        destination_piece = board.at(destination)
        if destination_piece is None or destination_piece.side != moving_side:
            return captured

        for line_start, line_end, criteria in self._iter_lines_through_position(
            board, destination
        ):
            occupied = [
                (position, piece)
                for position, piece in board.iter_enumerate_line(
                    line_start, line_end, criteria
                )
                if piece is not None
            ]
            if len(occupied) != 3:
                continue

            allies = [
                (position, piece)
                for position, piece in occupied
                if piece.side == moving_side
            ]
            enemies = [
                (position, piece)
                for position, piece in occupied
                if piece.side != moving_side
            ]

            if len(allies) != 2 or len(enemies) != 1:
                continue
            if not any(position == destination for position, _piece in allies):
                continue

            captured.append(enemies[0][0])

        return self._merge_unique_positions(captured)

    def _find_adjacency_captures(
        self,
        before_board: Board | BoardSimulation,
        after_board: BoardSimulation,
        destination: Coord,
        moving_side: bool,
    ) -> list[Coord]:
        """
        Return enemy positions captured by PLACE or MOVE adjacency pressure.

        Only enemies adjacent to the destination can be captured, and only if
        the arrival at the destination raises their adjacent-piece count from
        exactly 2 to exactly 3.
        """
        captured: list[Coord] = []
        for position in self._iter_adjacent_positions(after_board, destination):
            piece = after_board.at(position)
            if piece is None or piece.side == moving_side:
                continue
            before_count = self._count_adjacent_pieces(before_board, position)
            after_count = self._count_adjacent_pieces(after_board, position)
            if before_count == 2 and after_count == 3:
                captured.append(position)
        return captured

    def _board_obeys_restrictions(self, board: Board | BoardSimulation) -> bool:
        """Check that both global restrictions hold on the given board state."""
        return self._obeys_line_restrictions(board) and self._obeys_tile_restrictions(
            board
        )

    def _obeys_line_restrictions(self, board: Board | BoardSimulation) -> bool:
        """No row, column, or diagonal may contain more than 2 pieces."""
        for position, piece in board.iter_enumerate():
            if piece is None:
                continue
            if any(count > 2 for count in board.count_pieces_from(position).values()):
                return False

        return True

    def _obeys_tile_restrictions(self, board: Board | BoardSimulation) -> bool:
        """Each occupied square must have tile occupancy <= 3."""
        for position, piece in board.iter_enumerate():
            if piece is None:
                continue
            if self._count_adjacent_pieces(board, position) > 2:
                return False
        return True

    @staticmethod
    def _count_adjacent_pieces(
        board: Board | BoardSimulation,
        position: Coord,
    ) -> int:
        """Count occupied adjacent squares around a position."""
        count = 0
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                neighbor = position + Coord(dr, dc)
                if board.is_in_bounds(neighbor) and board.at(neighbor) is not None:
                    count += 1
        return count

    @staticmethod
    def _iter_adjacent_positions(
        board: Board | BoardSimulation,
        position: Coord,
    ) -> list[Coord]:
        """Return in-bounds adjacent positions around a square."""
        positions: list[Coord] = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                neighbor = position + Coord(dr, dc)
                if board.is_in_bounds(neighbor):
                    positions.append(neighbor)
        return positions

    @staticmethod
    def _remove_positions(board: BoardSimulation, positions: list[Coord]) -> None:
        """Remove captured pieces from a simulated board state."""
        for position in positions:
            board._set_at(position, None)

    @staticmethod
    def _merge_unique_positions(*groups: list[Coord]) -> list[Coord]:
        """Preserve first-seen order while de-duplicating capture positions."""
        merged: list[Coord] = []
        for group in groups:
            for position in group:
                if position not in merged:
                    merged.append(position)
        return merged

    @staticmethod
    def _is_valid_jump_geometry(start: Coord, end: Coord) -> bool:
        delta = end - start
        return (
            max(abs(delta.r), abs(delta.c)) == 2
            and delta.r % 2 == 0
            and delta.c % 2 == 0
            and (delta.r == 0 or delta.c == 0 or abs(delta.r) == abs(delta.c))
        )

    @staticmethod
    def _jump_midpoint(start: Coord, end: Coord) -> Coord:
        return Coord((start.r + end.r) // 2, (start.c + end.c) // 2)

    @staticmethod
    def _iter_lines_through_position(
        board: Board | BoardSimulation,
        position: Coord,
    ) -> list[tuple[Coord, Coord, object]]:
        """
        Build the 4 maximal straight lines that pass through a position:
        row, column, main diagonal, anti-diagonal.
        """
        s = position.r + position.c
        return [
            (
                Coord(position.r, 0),
                Coord(position.r, board.width - 1),
                Coord.is_horizontal,
            ),
            (
                Coord(0, position.c),
                Coord(board.height - 1, position.c),
                Coord.is_vertical,
            ),
            (
                Coord(
                    max(position.r - position.c, 0),
                    max(position.c - position.r, 0),
                ),
                Coord(
                    min(
                        position.r + (board.width - position.c - 1),
                        board.height - 1,
                    ),
                    min(
                        position.c + (board.height - position.r - 1),
                        board.width - 1,
                    ),
                ),
                Coord.is_diagonal,
            ),
            (
                Coord(max(0, s - board.width + 1), min(s, board.width - 1)),
                Coord(min(s, board.height - 1), max(0, s - board.height + 1)),
                Coord.is_diagonal,
            ),
        ]

    def _create_actor_piece(self, side: bool):
        """Create a synthetic actor for non-standard actions like PLACE/END_TURN."""
        return self.board.factory.create_piece("X" if side else "x", Coord.null())

    def _extract_side(self, move: Move) -> bool | None:
        """Read the explicit side used by PLACE/END_TURN synthetic moves."""
        extra = self._build_extra_info(move)
        side = extra.get("side")
        return side if isinstance(side, bool) else None

    @staticmethod
    def _normalize_action_type(move_type: str) -> str:
        normalized = move_type.strip().upper()
        return normalized or "MOVE"
