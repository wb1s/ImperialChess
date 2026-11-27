from __future__ import annotations

import copy
from dataclasses import dataclass
from enum import Enum
from typing import Optional

Pos = tuple[int, int]


class Color(Enum):
    WHITE = "WHITE"
    BLACK = "BLACK"

    @property
    def opposite(self) -> Color:
        return Color.BLACK if self == Color.WHITE else Color.WHITE

    @property
    def label(self) -> str:
        return "White" if self == Color.WHITE else "Black"

    @property
    def forward_dir(self) -> int:
        return 1 if self == Color.WHITE else -1

    @property
    def enemy_back_rank(self) -> int:
        return 8 if self == Color.WHITE else 0


class PieceType(Enum):
    CONSUL = "CONSUL"
    LEGATE = "LEGATE"
    CENTURION = "CENTURION"
    PRAETOR = "PRAETOR"
    KNIGHT = "KNIGHT"
    LEGIONARY = "LEGIONARY"

    @property
    def name_en(self) -> str:
        return {
            PieceType.CONSUL: "Consul",
            PieceType.LEGATE: "Legate",
            PieceType.CENTURION: "Centurion",
            PieceType.PRAETOR: "Praetor",
            PieceType.KNIGHT: "Knight",
            PieceType.LEGIONARY: "Legionary",
        }[self]

    @property
    def short_code(self) -> str:
        return {
            PieceType.CONSUL: "C",
            PieceType.LEGATE: "Lg",
            PieceType.CENTURION: "Cn",
            PieceType.PRAETOR: "Pr",
            PieceType.KNIGHT: "Kn",
            PieceType.LEGIONARY: "Le",
        }[self]

    @property
    def move_desc(self) -> str:
        return {
            PieceType.CONSUL: "Moves 1 square in any direction (8 directions).",
            PieceType.LEGATE: "Slides any number of squares diagonally (cannot jump).",
            PieceType.CENTURION: "Moves 1 square orthogonally (up, down, left, or right).",
            PieceType.PRAETOR: "Moves 1 square diagonally in any direction OR slides any number of squares left or right (cannot jump).",
            PieceType.KNIGHT: "Moves 1 square backward, left, or right, OR slides any number of squares forward, forward-left, or forward-right. Turns around upon reaching the forward edge.",
            PieceType.LEGIONARY: "Moves and captures 1 square onto any of the 3 squares directly in front. Reaching the enemy back rank strips 1 order from the enemy Consul.",
        }[self]

    @property
    def pass_desc(self) -> str:
        return {
            PieceType.CONSUL: "Passes orders to any friendly piece within a 7×7 square (range 3).",
            PieceType.LEGATE: "Passes orders to a friendly Knight, Centurion, or Legionary within a 5×5 square (range 2).",
            PieceType.CENTURION: "Passes orders only to a friendly Legionary within a 3×3 square (range 1).",
            PieceType.PRAETOR: "Cannot pass orders — must execute a move.",
            PieceType.KNIGHT: "Cannot pass orders — must execute a move.",
            PieceType.LEGIONARY: "Cannot pass orders — must execute a move.",
        }[self]


@dataclass
class Piece:
    color: Color
    piece_type: PieceType
    direction: int = 0
    scored: bool = False


@dataclass
class MoveRecord:
    turn_number: int
    color: Color
    chain_desc: str
    origin: Pos
    dest: Pos
    piece_type: PieceType
    captured: Optional[PieceType]
    stole_order: bool
    summary: str


@dataclass
class MoveResult:
    record: MoveRecord
    captured: Optional[Piece]
    stole_order: bool
    winner: Optional[Color]
    win_reason: Optional[str]


class ImperialChessEngine:
    BOARD_SIZE = 9
    FILES = "abcdefghi"

    def __init__(self) -> None:
        self.board: list[list[Optional[Piece]]] = []
        self.max_orders: dict[Color, int] = {}
        self.current_turn: Color = Color.WHITE
        self.orders_left: int = 3
        self.turn_number: int = 1
        self.order_chain: list[Pos] = []
        self.winner: Optional[Color] = None
        self.win_reason: Optional[str] = None
        self.move_history: list[MoveRecord] = []
        self._undo_stack: list[dict] = []
        self.reset()

    def reset(self) -> None:
        self.board = [[None for _ in range(self.BOARD_SIZE)] for _ in range(self.BOARD_SIZE)]
        for color in (Color.WHITE, Color.BLACK):
            back_row = 0 if color == Color.WHITE else 8
            mid_row = 1 if color == Color.WHITE else 7
            front_row = 2 if color == Color.WHITE else 6
            direction = color.forward_dir

            back_layout = {
                2: PieceType.LEGATE,
                3: PieceType.PRAETOR,
                4: PieceType.CONSUL,
                5: PieceType.PRAETOR,
                6: PieceType.LEGATE,
            }
            for col, ptype in back_layout.items():
                self.board[back_row][col] = Piece(color=color, piece_type=ptype)

            mid_layout = {
                0: PieceType.KNIGHT,
                1: PieceType.CENTURION,
                3: PieceType.KNIGHT,
                4: PieceType.CENTURION,
                5: PieceType.KNIGHT,
                7: PieceType.CENTURION,
                8: PieceType.KNIGHT,
            }
            for col, ptype in mid_layout.items():
                d = direction if ptype == PieceType.KNIGHT else 0
                self.board[mid_row][col] = Piece(color=color, piece_type=ptype, direction=d)

            for col in range(self.BOARD_SIZE):
                self.board[front_row][col] = Piece(color=color, piece_type=PieceType.LEGIONARY)

        self.max_orders = {Color.WHITE: 3, Color.BLACK: 3}
        self.current_turn = Color.WHITE
        self.orders_left = self.max_orders[Color.WHITE]
        self.turn_number = 1
        consul_pos = self.find_consul(Color.WHITE)
        self.order_chain = [consul_pos] if consul_pos is not None else []
        self.winner = None
        self.win_reason = None
        self.move_history = []
        self._undo_stack = []

    @classmethod
    def in_bounds(cls, r: int, c: int) -> bool:
        return 0 <= r < cls.BOARD_SIZE and 0 <= c < cls.BOARD_SIZE

    @classmethod
    def pos_to_alg(cls, r: int, c: int) -> str:
        return f"{cls.FILES[c]}{r + 1}"

    def find_consul(self, color: Color) -> Optional[Pos]:
        for r in range(self.BOARD_SIZE):
            for c in range(self.BOARD_SIZE):
                piece = self.board[r][c]
                if piece is not None and piece.color == color and piece.piece_type == PieceType.CONSUL:
                    return (r, c)
        return None

    @property
    def active_pos(self) -> Optional[Pos]:
        return self.order_chain[-1] if self.order_chain else None

    @property
    def active_piece(self) -> Optional[Piece]:
        pos = self.active_pos
        if pos is None:
            return None
        return self.board[pos[0]][pos[1]]

    @staticmethod
    def get_command_range(piece_type: PieceType) -> int:
        if piece_type == PieceType.CONSUL:
            return 3
        if piece_type == PieceType.LEGATE:
            return 2
        if piece_type == PieceType.CENTURION:
            return 1
        return 0

    def _collect_slide(
        self, r: int, c: int, color: Color, directions: tuple[tuple[int, int], ...]
    ) -> list[Pos]:
        moves: list[Pos] = []
        for dr, dc in directions:
            nr, nc = r + dr, c + dc
            while self.in_bounds(nr, nc):
                target = self.board[nr][nc]
                if target is None:
                    moves.append((nr, nc))
                else:
                    if target.color != color:
                        moves.append((nr, nc))
                    break
                nr += dr
                nc += dc
        return moves

    def _collect_steps(
        self, r: int, c: int, color: Color, offsets: tuple[tuple[int, int], ...]
    ) -> list[Pos]:
        moves: list[Pos] = []
        for dr, dc in offsets:
            nr, nc = r + dr, c + dc
            if self.in_bounds(nr, nc):
                target = self.board[nr][nc]
                if target is None or target.color != color:
                    moves.append((nr, nc))
        return moves

    def get_legal_moves(self, r: int, c: int) -> list[Pos]:
        if not self.in_bounds(r, c):
            return []
        piece = self.board[r][c]
        if piece is None:
            return []

        ptype = piece.piece_type

        if ptype == PieceType.CONSUL:
            return self._collect_steps(
                r,
                c,
                piece.color,
                ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)),
            )

        if ptype == PieceType.LEGATE:
            return self._collect_slide(r, c, piece.color, ((-1, -1), (-1, 1), (1, -1), (1, 1)))

        if ptype == PieceType.CENTURION:
            return self._collect_steps(r, c, piece.color, ((-1, 0), (1, 0), (0, -1), (0, 1)))

        if ptype == PieceType.PRAETOR:
            diag_steps = self._collect_steps(
                r, c, piece.color, ((-1, -1), (-1, 1), (1, -1), (1, 1))
            )
            horiz_slides = self._collect_slide(r, c, piece.color, ((0, -1), (0, 1)))
            return diag_steps + horiz_slides

        if ptype == PieceType.KNIGHT:
            d = piece.direction if piece.direction != 0 else piece.color.forward_dir
            single_steps = self._collect_steps(
                r, c, piece.color, ((-d, 0), (0, -1), (0, 1))
            )
            forward_slides = self._collect_slide(
                r, c, piece.color, ((d, -1), (d, 0), (d, 1))
            )
            return single_steps + forward_slides

        if ptype == PieceType.LEGIONARY:
            dr = piece.color.forward_dir
            return self._collect_steps(r, c, piece.color, ((dr, -1), (dr, 0), (dr, 1)))

        return []

    def get_raw_pass_targets(self, r: int, c: int) -> list[Pos]:
        if not self.in_bounds(r, c):
            return []
        piece = self.board[r][c]
        if piece is None:
            return []

        cmd_range = self.get_command_range(piece.piece_type)
        if cmd_range == 0:
            return []

        allowed_types: set[PieceType]
        if piece.piece_type == PieceType.CONSUL:
            allowed_types = {
                PieceType.LEGATE,
                PieceType.CENTURION,
                PieceType.PRAETOR,
                PieceType.KNIGHT,
                PieceType.LEGIONARY,
            }
        elif piece.piece_type == PieceType.LEGATE:
            allowed_types = {
                PieceType.KNIGHT,
                PieceType.CENTURION,
                PieceType.LEGIONARY,
            }
        elif piece.piece_type == PieceType.CENTURION:
            allowed_types = {PieceType.LEGIONARY}
        else:
            return []

        targets: list[Pos] = []
        for nr in range(max(0, r - cmd_range), min(self.BOARD_SIZE, r + cmd_range + 1)):
            for nc in range(max(0, c - cmd_range), min(self.BOARD_SIZE, c + cmd_range + 1)):
                if nr == r and nc == c:
                    continue
                target = self.board[nr][nc]
                if (
                    target is not None
                    and target.color == piece.color
                    and target.piece_type in allowed_types
                ):
                    targets.append((nr, nc))
        return targets

    def can_piece_act(self, r: int, c: int, _visited: Optional[set[Pos]] = None) -> bool:
        if not self.in_bounds(r, c) or self.board[r][c] is None:
            return False
        visited = set(_visited) if _visited is not None else set()
        if (r, c) in visited:
            return False
        visited.add((r, c))

        if self.get_legal_moves(r, c):
            return True
        for tr, tc in self.get_raw_pass_targets(r, c):
            if self.can_piece_act(tr, tc, visited):
                return True
        return False

    def get_pass_targets(self, r: int, c: int) -> list[Pos]:
        return [pos for pos in self.get_raw_pass_targets(r, c) if self.can_piece_act(*pos)]

    def pass_order(self, target: Pos) -> bool:
        if self.winner is not None or self.orders_left <= 0:
            return False
        pos = self.active_pos
        if pos is None:
            return False
        if target not in self.get_pass_targets(*pos):
            return False
        self.order_chain.append(target)
        return True

    def step_back_chain(self, to_index: Optional[int] = None) -> bool:
        if len(self.order_chain) <= 1:
            return False
        if to_index is None:
            self.order_chain.pop()
            return True
        if 0 <= to_index < len(self.order_chain) - 1:
            self.order_chain = self.order_chain[: to_index + 1]
            return True
        return False

    def _snapshot(self) -> dict:
        return {
            "board": copy.deepcopy(self.board),
            "max_orders": dict(self.max_orders),
            "current_turn": self.current_turn,
            "orders_left": self.orders_left,
            "turn_number": self.turn_number,
            "order_chain": list(self.order_chain),
            "winner": self.winner,
            "win_reason": self.win_reason,
            "move_history": list(self.move_history),
        }

    def _restore(self, snap: dict) -> None:
        self.board = snap["board"]
        self.max_orders = snap["max_orders"]
        self.current_turn = snap["current_turn"]
        self.orders_left = snap["orders_left"]
        self.turn_number = snap["turn_number"]
        self.order_chain = snap["order_chain"]
        self.winner = snap["winner"]
        self.win_reason = snap["win_reason"]
        self.move_history = snap["move_history"]

    def execute_move(self, dest: Pos) -> MoveResult:
        if self.winner is not None:
            raise ValueError("The game has already ended.")
        if self.orders_left <= 0 or self.active_pos is None:
            raise ValueError("No orders available to execute.")

        origin = self.active_pos
        piece = self.board[origin[0]][origin[1]]
        if piece is None or piece.color != self.current_turn:
            raise ValueError("No active piece for the current player.")
        if dest not in self.get_legal_moves(*origin):
            raise ValueError(f"Illegal move from {origin} to {dest}.")

        self._undo_stack.append(self._snapshot())

        chain_parts = []
        for pos in self.order_chain:
            p = self.board[pos[0]][pos[1]]
            label = p.piece_type.name_en if p is not None else "?"
            chain_parts.append(f"{label}({self.pos_to_alg(*pos)})")
        chain_desc = " → ".join(chain_parts)

        captured = self.board[dest[0]][dest[1]]
        self.board[dest[0]][dest[1]] = piece
        self.board[origin[0]][origin[1]] = None

        if piece.piece_type == PieceType.KNIGHT:
            if (piece.direction == 1 and dest[0] == self.BOARD_SIZE - 1) or (
                piece.direction == -1 and dest[0] == 0
            ):
                piece.direction *= -1

        stole_order = False
        enemy = self.current_turn.opposite
        if (
            piece.piece_type == PieceType.LEGIONARY
            and dest[0] == self.current_turn.enemy_back_rank
            and not piece.scored
        ):
            piece.scored = True
            stole_order = True
            self.max_orders[enemy] = max(0, self.max_orders[enemy] - 1)

        if captured is not None and captured.piece_type == PieceType.CONSUL:
            self.winner = self.current_turn
            self.win_reason = f"{self.current_turn.label} captured the enemy Consul!"
        elif self.max_orders[enemy] == 0:
            self.winner = self.current_turn
            self.win_reason = (
                f"{self.current_turn.label} stripped all 3 orders from the enemy Consul!"
            )

        move_str = f"{self.pos_to_alg(*origin)}→{self.pos_to_alg(*dest)}"
        extras = []
        if captured is not None:
            extras.append(f"captured {captured.piece_type.name_en}")
        if stole_order:
            extras.append("order stripped!")
        extra_str = f" [{', '.join(extras)}]" if extras else ""
        summary = f"{self.turn_number}. [{self.current_turn.label}] {chain_desc}: {move_str}{extra_str}"

        record = MoveRecord(
            turn_number=self.turn_number,
            color=self.current_turn,
            chain_desc=chain_desc,
            origin=origin,
            dest=dest,
            piece_type=piece.piece_type,
            captured=captured.piece_type if captured is not None else None,
            stole_order=stole_order,
            summary=summary,
        )
        self.move_history.append(record)

        self.orders_left -= 1
        if self.winner is None:
            if self.orders_left <= 0:
                self._switch_turn()
            else:
                consul_pos = self.find_consul(self.current_turn)
                self.order_chain = [consul_pos] if consul_pos is not None else []
        else:
            self.order_chain = []

        return MoveResult(
            record=record,
            captured=captured,
            stole_order=stole_order,
            winner=self.winner,
            win_reason=self.win_reason,
        )

    def apply_remote_move(self, chain: list[Pos], dest: Pos) -> MoveResult:
        if self.winner is not None:
            raise ValueError("The game has already ended.")
        if self.orders_left <= 0:
            raise ValueError("No orders available for remote move.")
        if not chain:
            raise ValueError("Remote command chain cannot be empty.")

        consul_pos = self.find_consul(self.current_turn)
        if consul_pos is None or tuple(chain[0]) != consul_pos:
            raise ValueError("Remote command chain must start at the active player's Consul.")

        saved_chain = list(self.order_chain)
        self.order_chain = [consul_pos]
        try:
            for step in chain[1:]:
                if not self.pass_order(tuple(step)):
                    raise ValueError(f"Invalid remote pass step: {step}")
            return self.execute_move(tuple(dest))
        except Exception:
            self.order_chain = saved_chain
            raise

    def apply_remote_end_turn(self) -> None:
        self.end_turn()

    def _switch_turn(self) -> None:
        if self.current_turn == Color.BLACK:
            self.turn_number += 1
        self.current_turn = self.current_turn.opposite
        self.orders_left = self.max_orders[self.current_turn]
        consul_pos = self.find_consul(self.current_turn)
        self.order_chain = [consul_pos] if consul_pos is not None else []

    def end_turn(self) -> None:
        if self.winner is not None:
            return
        self._undo_stack.append(self._snapshot())
        self._switch_turn()

    def undo_move(self) -> bool:
        if not self._undo_stack:
            return False
        snap = self._undo_stack.pop()
        self._restore(snap)
        return True
