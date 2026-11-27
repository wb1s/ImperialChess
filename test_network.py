import time
import unittest

from engine import Color, ImperialChessEngine
from network import NetworkSession


def wait_for_event(session: NetworkSession, event_type: str, timeout: float = 3.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for msg in session.poll_all():
            if msg.get("type") == event_type:
                return msg
        time.sleep(0.02)
    raise TimeoutError(f"Timed out waiting for {event_type}")


class TestNetworkSession(unittest.TestCase):
    def test_host_client_sync_and_disconnect(self) -> None:
        host = NetworkSession()
        client = NetworkSession()
        try:
            host.host(port=0, host_color=Color.WHITE)
            client.connect("127.0.0.1", host.bound_port, timeout=3.0)

            h_conn = wait_for_event(host, "_connected")
            c_conn = wait_for_event(client, "_connected")
            self.assertEqual(h_conn["local_color"], Color.WHITE.value)
            self.assertEqual(c_conn["local_color"], Color.BLACK.value)

            host_engine = ImperialChessEngine()
            client_engine = ImperialChessEngine()

            # Host (White) passes Consul -> Centurion(e2) -> Legionary(e3) and moves to e4
            chain = [(0, 4), (1, 4), (2, 4)]
            dest = (3, 4)
            host_engine.apply_remote_move(chain, dest)
            self.assertTrue(host.send({"type": "move", "chain": chain, "dest": list(dest)}))

            move_msg = wait_for_event(client, "move")
            client_engine.apply_remote_move(
                [tuple(p) for p in move_msg["chain"]],
                tuple(move_msg["dest"]),
            )
            self.assertEqual(host_engine.orders_left, client_engine.orders_left)
            self.assertEqual(
                host_engine.board[3][4].piece_type,
                client_engine.board[3][4].piece_type,
            )

            # Host ends turn early -> Black's turn on both engines
            host_engine.end_turn()
            self.assertTrue(host.send({"type": "end_turn"}))
            wait_for_event(client, "end_turn")
            client_engine.apply_remote_end_turn()

            self.assertEqual(host_engine.current_turn, Color.BLACK)
            self.assertEqual(client_engine.current_turn, Color.BLACK)
            self.assertEqual(host_engine.orders_left, 3)
            self.assertEqual(client_engine.orders_left, 3)

            # Client closes cleanly -> Host receives disconnect notification
            client.close(send_disconnect=True)
            disc = wait_for_event(host, "_disconnected")
            self.assertIn("reason", disc)
        finally:
            client.close(send_disconnect=False)
            host.close(send_disconnect=False)


if __name__ == "__main__":
    unittest.main()
