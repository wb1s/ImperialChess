import unittest
from collections import Counter

from engine import Color, ImperialChessEngine, Piece, PieceType


def empty_engine() -> ImperialChessEngine:
    eng = ImperialChessEngine()
    eng.board = [[None for _ in range(eng.BOARD_SIZE)] for _ in range(eng.BOARD_SIZE)]
    eng.order_chain = []
    eng.move_history = []
    eng._undo_stack = []
    eng.winner = None
    eng.win_reason = None
    return eng


class TestImperialChessEngine(unittest.TestCase):
    def test_initial_setup_counts_and_positions(self) -> None:
        eng = ImperialChessEngine()
        self.assertEqual(eng.BOARD_SIZE, 9)
        self.assertEqual(eng.current_turn, Color.WHITE)
        self.assertEqual(eng.orders_left, 3)
        self.assertEqual(eng.order_chain, [(0, 4)])

        for color, back, mid, front in (
            (Color.WHITE, 0, 1, 2),
            (Color.BLACK, 8, 7, 6),
        ):
            counts = Counter()
            for r in (back, mid, front):
                for c in range(9):
                    p = eng.board[r][c]
                    if p is not None:
                        self.assertEqual(p.color, color)
                        counts[p.piece_type] += 1
            self.assertEqual(counts[PieceType.CONSUL], 1)
            self.assertEqual(counts[PieceType.PRAETOR], 2)
            self.assertEqual(counts[PieceType.LEGATE], 2)
            self.assertEqual(counts[PieceType.CENTURION], 3)
            self.assertEqual(counts[PieceType.KNIGHT], 4)
            self.assertEqual(counts[PieceType.LEGIONARY], 9)

            self.assertEqual(eng.board[back][4].piece_type, PieceType.CONSUL)
            self.assertEqual(eng.board[mid][3].piece_type, PieceType.KNIGHT)
            self.assertEqual(eng.board[mid][5].piece_type, PieceType.KNIGHT)
            for c in range(9):
                self.assertEqual(eng.board[front][c].piece_type, PieceType.LEGIONARY)

        for r in range(3, 6):
            for c in range(9):
                self.assertIsNone(eng.board[r][c])

    def test_consul_movement_and_capture(self) -> None:
        eng = empty_engine()
        eng.board[4][4] = Piece(Color.WHITE, PieceType.CONSUL)
        eng.board[4][5] = Piece(Color.WHITE, PieceType.LEGIONARY)
        eng.board[5][5] = Piece(Color.BLACK, PieceType.LEGIONARY)

        moves = set(eng.get_legal_moves(4, 4))
        expected = {(3, 3), (3, 4), (3, 5), (4, 3), (5, 3), (5, 4), (5, 5)}
        self.assertEqual(moves, expected)

    def test_legate_diagonal_and_blocking(self) -> None:
        eng = empty_engine()
        eng.board[4][4] = Piece(Color.WHITE, PieceType.LEGATE)
        eng.board[6][6] = Piece(Color.WHITE, PieceType.LEGIONARY)
        eng.board[2][6] = Piece(Color.BLACK, PieceType.LEGIONARY)

        moves = set(eng.get_legal_moves(4, 4))
        self.assertIn((5, 5), moves)
        self.assertNotIn((6, 6), moves)
        self.assertNotIn((7, 7), moves)
        self.assertIn((2, 6), moves)
        self.assertNotIn((1, 7), moves)
        self.assertIn((0, 0), moves)
        self.assertIn((8, 0), moves)

    def test_centurion_orthogonal_only(self) -> None:
        eng = empty_engine()
        eng.board[4][4] = Piece(Color.WHITE, PieceType.CENTURION)
        eng.board[4][3] = Piece(Color.WHITE, PieceType.LEGIONARY)
        eng.board[5][4] = Piece(Color.BLACK, PieceType.LEGIONARY)

        moves = set(eng.get_legal_moves(4, 4))
        self.assertEqual(moves, {(3, 4), (5, 4), (4, 5)})

    def test_praetor_diagonal_one_step_and_horizontal_slide(self) -> None:
        eng = empty_engine()
        eng.board[4][4] = Piece(Color.WHITE, PieceType.PRAETOR)
        eng.board[4][2] = Piece(Color.WHITE, PieceType.LEGIONARY)  # blocks left past col 2
        eng.board[4][7] = Piece(Color.BLACK, PieceType.LEGIONARY)  # capturable right, blocks col 8
        eng.board[5][5] = Piece(Color.WHITE, PieceType.LEGIONARY)  # friendly diag blocked
        eng.board[3][3] = Piece(Color.BLACK, PieceType.LEGIONARY)  # enemy diag capturable

        moves = set(eng.get_legal_moves(4, 4))
        expected = {
            (3, 3), (3, 5), (5, 3),          # 1-step diagonals (except (5,5) friendly)
            (4, 3),                           # left slide before friendly (4,2)
            (4, 5), (4, 6), (4, 7),           # right slide up to enemy (4,7)
        }
        self.assertEqual(moves, expected)
        # Old knight jumps and vertical 1-steps must NOT be legal
        self.assertNotIn((2, 3), moves)
        self.assertNotIn((5, 4), moves)
        self.assertNotIn((3, 4), moves)
        self.assertNotIn((4, 8), moves)

    def test_knight_forward_slides_backward_side_steps_and_turnaround(self) -> None:
        eng = empty_engine()
        eng.board[3][4] = Piece(Color.WHITE, PieceType.KNIGHT, direction=1)
        eng.board[6][4] = Piece(Color.BLACK, PieceType.LEGIONARY)   # forward ray blocks at 6
        eng.board[5][2] = Piece(Color.WHITE, PieceType.LEGIONARY)   # forward-left blocked before 5,2
        eng.board[3][5] = Piece(Color.WHITE, PieceType.LEGIONARY)   # right 1-step blocked

        moves = set(eng.get_legal_moves(3, 4))
        expected = {
            (2, 4), (3, 3),                               # 1-step back & left (right blocked)
            (4, 4), (5, 4), (6, 4),                       # forward slide
            (4, 3),                                       # forward-left before (5,2)
            (4, 5), (5, 6), (6, 7), (7, 8),               # forward-right slide to edge
        }
        self.assertEqual(moves, expected)
        # Cannot slide backward or sideways more than 1
        self.assertNotIn((1, 4), moves)
        self.assertNotIn((3, 2), moves)

        # Stepping backward onto rear edge (row 0) while facing +1 MUST NOT flip direction
        eng2 = empty_engine()
        eng2.board[0][4] = Piece(Color.WHITE, PieceType.CONSUL)
        eng2.board[8][8] = Piece(Color.BLACK, PieceType.CONSUL)
        eng2.board[1][3] = Piece(Color.WHITE, PieceType.KNIGHT, direction=1)
        eng2.order_chain = [(0, 4)]
        self.assertTrue(eng2.pass_order((1, 3)))
        eng2.execute_move((0, 3))
        self.assertEqual(eng2.board[0][3].direction, 1)

        # Reaching forward edge (row 8) while facing +1 MUST flip direction to -1
        eng2.order_chain = [(0, 4)]
        eng2.board[2][5] = Piece(Color.WHITE, PieceType.KNIGHT, direction=1)
        self.assertTrue(eng2.pass_order((2, 5)))
        eng2.execute_move((8, 5))
        self.assertEqual(eng2.board[8][5].direction, -1)

        # Now facing -1: forward is downward, backward is upward (row+1)
        down_moves = set(eng2.get_legal_moves(8, 5))
        self.assertIn((0, 5), down_moves)   # forward slide toward row 0
        self.assertIn((5, 2), down_moves)   # forward-left (-1, -1)
        self.assertIn((5, 8), down_moves)   # forward-right (-1, +1)
        self.assertIn((8, 4), down_moves)   # side 1-step
        self.assertIn((8, 6), down_moves)   # side 1-step

    def test_legionary_moves_and_captures(self) -> None:
        eng = empty_engine()
        eng.board[3][4] = Piece(Color.WHITE, PieceType.LEGIONARY)
        eng.board[4][3] = Piece(Color.BLACK, PieceType.CENTURION)
        eng.board[4][4] = Piece(Color.BLACK, PieceType.CENTURION)
        eng.board[4][5] = Piece(Color.WHITE, PieceType.CENTURION)
        self.assertEqual(set(eng.get_legal_moves(3, 4)), {(4, 3), (4, 4)})

        eng.board[6][4] = Piece(Color.BLACK, PieceType.LEGIONARY)
        self.assertEqual(set(eng.get_legal_moves(6, 4)), {(5, 3), (5, 4), (5, 5)})

    def test_passing_rules_and_ranges(self) -> None:
        eng = empty_engine()
        eng.board[4][4] = Piece(Color.WHITE, PieceType.CONSUL)
        eng.board[2][2] = Piece(Color.WHITE, PieceType.LEGATE)
        eng.board[2][4] = Piece(Color.WHITE, PieceType.PRAETOR)
        eng.board[1][4] = Piece(Color.WHITE, PieceType.CENTURION)   # dist 3 from Consul (in 7x7 range)
        eng.board[8][4] = Piece(Color.WHITE, PieceType.CENTURION)   # dist 4 from Consul (out of range)
        eng.board[3][3] = Piece(Color.WHITE, PieceType.CENTURION)
        eng.board[3][5] = Piece(Color.WHITE, PieceType.KNIGHT, direction=1)
        eng.board[4][2] = Piece(Color.WHITE, PieceType.LEGIONARY)
        eng.board[6][6] = Piece(Color.WHITE, PieceType.LEGATE)

        consul_targets = set(eng.get_pass_targets(4, 4))
        self.assertEqual(consul_targets, {(1, 4), (2, 2), (2, 4), (3, 3), (3, 5), (4, 2), (6, 6)})
        self.assertNotIn((8, 4), consul_targets)

        eng.board[0][0] = Piece(Color.WHITE, PieceType.LEGATE)
        legate_targets = set(eng.get_pass_targets(2, 2))
        self.assertEqual(legate_targets, {(1, 4), (3, 3), (4, 2)})
        self.assertNotIn((4, 4), legate_targets)
        self.assertNotIn((2, 4), legate_targets)
        self.assertNotIn((0, 0), legate_targets)

        eng.board[2][3] = Piece(Color.WHITE, PieceType.KNIGHT, direction=1)
        cent_targets = set(eng.get_pass_targets(3, 3))
        self.assertEqual(cent_targets, {(4, 2)})

        self.assertEqual(eng.get_pass_targets(2, 4), [])
        self.assertEqual(eng.get_pass_targets(3, 5), [])
        self.assertEqual(eng.get_pass_targets(4, 2), [])

    def test_three_hop_chain_and_turn_flow(self) -> None:
        eng = empty_engine()
        eng.board[0][4] = Piece(Color.WHITE, PieceType.CONSUL)
        eng.board[8][4] = Piece(Color.BLACK, PieceType.CONSUL)
        eng.board[2][2] = Piece(Color.WHITE, PieceType.LEGATE)
        eng.board[3][3] = Piece(Color.WHITE, PieceType.CENTURION)
        eng.board[4][4] = Piece(Color.WHITE, PieceType.LEGIONARY)
        eng.order_chain = [(0, 4)]

        self.assertTrue(eng.pass_order((2, 2)))
        self.assertTrue(eng.pass_order((3, 3)))
        self.assertTrue(eng.pass_order((4, 4)))
        self.assertEqual(eng.orders_left, 3)

        eng.execute_move((5, 4))
        self.assertIsNone(eng.board[4][4])
        self.assertEqual(eng.board[5][4].piece_type, PieceType.LEGIONARY)
        self.assertEqual(eng.current_turn, Color.WHITE)
        self.assertEqual(eng.orders_left, 2)
        self.assertEqual(eng.order_chain, [(0, 4)])

        eng.execute_move((1, 4))
        self.assertEqual(eng.orders_left, 1)
        self.assertEqual(eng.order_chain, [(1, 4)])
        eng.execute_move((1, 5))
        self.assertEqual(eng.current_turn, Color.BLACK)
        self.assertEqual(eng.orders_left, 3)
        self.assertEqual(eng.order_chain, [(8, 4)])

    def test_step_back_chain_and_undo(self) -> None:
        eng = ImperialChessEngine()
        self.assertTrue(eng.pass_order((0, 2)))
        self.assertTrue(eng.pass_order((1, 1)))
        self.assertEqual(len(eng.order_chain), 3)
        self.assertTrue(eng.step_back_chain(0))
        self.assertEqual(eng.order_chain, [(0, 4)])

        self.assertTrue(eng.pass_order((1, 4)))
        self.assertTrue(eng.pass_order((2, 4)))
        eng.execute_move((3, 4))
        self.assertEqual(eng.orders_left, 2)
        self.assertEqual(len(eng.move_history), 1)
        self.assertIn("Consul(e1) → Centurion(e2) → Legionary(e3)", eng.move_history[0].summary)

        self.assertTrue(eng.undo_move())
        self.assertEqual(eng.orders_left, 3)
        self.assertEqual(len(eng.move_history), 0)
        self.assertEqual(eng.board[2][4].piece_type, PieceType.LEGIONARY)
        self.assertIsNone(eng.board[3][4])

    def test_legionary_steals_orders_and_wins_on_third(self) -> None:
        eng = empty_engine()
        eng.board[6][4] = Piece(Color.WHITE, PieceType.CONSUL)
        eng.board[8][8] = Piece(Color.BLACK, PieceType.CONSUL)
        eng.board[7][3] = Piece(Color.WHITE, PieceType.LEGIONARY)
        eng.board[7][4] = Piece(Color.WHITE, PieceType.LEGIONARY)
        eng.board[7][5] = Piece(Color.WHITE, PieceType.LEGIONARY)
        eng.order_chain = [(6, 4)]

        eng.pass_order((7, 3))
        res1 = eng.execute_move((8, 3))
        self.assertTrue(res1.stole_order)
        self.assertEqual(eng.max_orders[Color.BLACK], 2)
        self.assertIsNone(eng.winner)

        eng.end_turn()
        self.assertEqual(eng.current_turn, Color.BLACK)
        self.assertEqual(eng.orders_left, 2)

        eng.execute_move((8, 7))
        eng.execute_move((8, 6))
        self.assertEqual(eng.current_turn, Color.WHITE)

        eng.pass_order((7, 4))
        res2 = eng.execute_move((8, 4))
        self.assertTrue(res2.stole_order)
        self.assertEqual(eng.max_orders[Color.BLACK], 1)

        eng.pass_order((7, 5))
        res3 = eng.execute_move((8, 5))
        self.assertTrue(res3.stole_order)
        self.assertEqual(eng.max_orders[Color.BLACK], 0)
        self.assertEqual(eng.winner, Color.WHITE)

    def test_capturing_consul_wins_immediately(self) -> None:
        eng = empty_engine()
        eng.board[4][4] = Piece(Color.WHITE, PieceType.CONSUL)
        eng.board[5][5] = Piece(Color.BLACK, PieceType.CONSUL)
        eng.order_chain = [(4, 4)]
        res = eng.execute_move((5, 5))
        self.assertEqual(res.winner, Color.WHITE)
        self.assertEqual(eng.winner, Color.WHITE)

    def test_remote_move_validation_and_replay(self) -> None:
        eng = ImperialChessEngine()
        res = eng.apply_remote_move([(0, 4), (1, 4), (2, 4)], (3, 4))
        self.assertEqual(res.record.dest, (3, 4))
        self.assertEqual(eng.orders_left, 2)
        with self.assertRaises(ValueError):
            eng.apply_remote_move([(0, 0)], (1, 0))  # not Consul


class TestGuiSmoke(unittest.TestCase):
    def test_menu_rules_online_and_game_views(self) -> None:
        import tkinter as tk
        from gui import ImperialChessApp

        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable: {exc}")
            return

        try:
            root.withdraw()
            app = ImperialChessApp(root)
            self.assertEqual(app.current_view, "menu")
            self.assertEqual(app.menu_local_btn.cget("text"), "1. Local")
            self.assertEqual(app.menu_online_btn.cget("text"), "2. Online")
            self.assertEqual(app.menu_rules_btn.cget("text"), "3. Rules")

            app.show_rules()
            self.assertEqual(app.current_view, "rules")

            app.show_online_lobby()
            self.assertEqual(app.current_view, "online_lobby")

            app.show_game(mode="local")
            self.assertEqual(app.current_view, "game")
            self.assertFalse(hasattr(app, "hover_label"))

            self.assertTrue(app.engine.pass_order((1, 4)))
            self.assertTrue(app.engine.pass_order((2, 4)))
            app.engine.execute_move((3, 4))
            app.redraw()
            self.assertEqual(app.history_list.size(), 1)
            self.assertEqual(app.engine.orders_left, 2)

            # Verify coordinate round-trip for both unflipped and flipped boards
            for flipped in (False, True):
                app.flipped = flipped
                for r in (0, 4, 8):
                    for c in (0, 4, 8):
                        x1, y1, x2, y2 = app._board_to_canvas_rect(r, c)
                        pos = app._canvas_to_board_pos((x1 + x2) // 2, (y1 + y2) // 2)
                        self.assertEqual(pos, (r, c))
        finally:
            app._close_network(send_disconnect=False)
            root.destroy()


if __name__ == "__main__":
    unittest.main()
