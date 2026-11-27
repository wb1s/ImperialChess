from __future__ import annotations

import json
import queue
import socket
import threading
from typing import Optional

from engine import Color


def get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.5)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip:
                return ip
    except OSError:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip:
            return ip
    except OSError:
        pass
    return "127.0.0.1"


class NetworkSession:
    def __init__(self) -> None:
        self.incoming_queue: queue.Queue[dict] = queue.Queue()
        self._server_sock: Optional[socket.socket] = None
        self._client_sock: Optional[socket.socket] = None
        self._send_lock = threading.Lock()
        self._stop_event = threading.Event()
        self.is_host: bool = False
        self.connected: bool = False
        self.bound_port: int = 0
        self.host_color: Optional[Color] = None
        self._thread: Optional[threading.Thread] = None

    def host(self, port: int, host_color: Color) -> None:
        self._stop_event.clear()
        self.is_host = True
        self.connected = False
        self.host_color = host_color

        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", port))
        srv.listen(1)
        srv.settimeout(0.5)
        self._server_sock = srv
        self.bound_port = srv.getsockname()[1]

        self._thread = threading.Thread(
            target=self._host_worker, args=(host_color,), daemon=True
        )
        self._thread.start()

    def _host_worker(self, host_color: Color) -> None:
        assert self._server_sock is not None
        client_sock: Optional[socket.socket] = None
        peer_str = ""
        try:
            while not self._stop_event.is_set():
                try:
                    conn, addr = self._server_sock.accept()
                    client_sock = conn
                    peer_str = f"{addr[0]}:{addr[1]}"
                    break
                except socket.timeout:
                    continue
        except OSError as exc:
            if not self._stop_event.is_set():
                self.incoming_queue.put({"type": "_error", "message": f"Host error: {exc}"})
            return
        finally:
            try:
                self._server_sock.close()
            except OSError:
                pass
            self._server_sock = None

        if client_sock is None or self._stop_event.is_set():
            if client_sock is not None:
                try:
                    client_sock.close()
                except OSError:
                    pass
            return

        client_sock.settimeout(0.5)
        self._client_sock = client_sock
        self.connected = True

        if not self.send({"type": "hello", "host_color": host_color.value}):
            if not self._stop_event.is_set():
                self.incoming_queue.put(
                    {"type": "_disconnected", "reason": "Failed to complete handshake."}
                )
            return

        self.incoming_queue.put(
            {"type": "_connected", "local_color": host_color.value, "peer": peer_str}
        )
        self._recv_loop(client_sock, expect_hello=False)

    def connect(self, host_ip: str, port: int, timeout: float = 8.0) -> None:
        self._stop_event.clear()
        self.is_host = False
        self.connected = False
        self.host_color = None
        self._thread = threading.Thread(
            target=self._client_worker, args=(host_ip, port, timeout), daemon=True
        )
        self._thread.start()

    def _client_worker(self, host_ip: str, port: int, timeout: float) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            sock.connect((host_ip, port))
        except OSError as exc:
            try:
                sock.close()
            except OSError:
                pass
            if not self._stop_event.is_set():
                self.incoming_queue.put(
                    {"type": "_error", "message": f"Could not connect to {host_ip}:{port} ({exc})."}
                )
            return

        if self._stop_event.is_set():
            try:
                sock.close()
            except OSError:
                pass
            return

        sock.settimeout(0.5)
        self._client_sock = sock
        self._recv_loop(sock, expect_hello=True, peer_str=f"{host_ip}:{port}")

    def _recv_loop(
        self, sock: socket.socket, expect_hello: bool, peer_str: str = ""
    ) -> None:
        buffer = b""
        waiting_hello = expect_hello
        try:
            while not self._stop_event.is_set():
                try:
                    chunk = sock.recv(4096)
                except socket.timeout:
                    continue
                except OSError as exc:
                    if not self._stop_event.is_set():
                        self.incoming_queue.put(
                            {"type": "_disconnected", "reason": f"Connection lost ({exc})."}
                        )
                    return

                if not chunk:
                    if not self._stop_event.is_set():
                        msg = (
                            "Host closed the connection before handshake."
                            if waiting_hello
                            else "Opponent disconnected."
                        )
                        self.incoming_queue.put({"type": "_disconnected", "reason": msg})
                    return

                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    raw = line.decode("utf-8", errors="replace").strip()
                    if not raw:
                        continue
                    try:
                        payload = json.loads(raw)
                    except json.JSONDecodeError:
                        continue

                    msg_type = payload.get("type")
                    if waiting_hello and msg_type == "hello":
                        waiting_hello = False
                        host_color = Color(payload["host_color"])
                        self.host_color = host_color
                        self.connected = True
                        self.incoming_queue.put(
                            {
                                "type": "_connected",
                                "local_color": host_color.opposite.value,
                                "peer": peer_str,
                            }
                        )
                        continue

                    if msg_type == "disconnect":
                        if not self._stop_event.is_set():
                            self.incoming_queue.put(
                                {"type": "_disconnected", "reason": "Opponent left the game."}
                            )
                        return

                    self.incoming_queue.put(payload)
        finally:
            self.connected = False

    def send(self, payload: dict) -> bool:
        sock = self._client_sock
        if sock is None:
            return False
        data = (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")
        with self._send_lock:
            try:
                sock.sendall(data)
                return True
            except OSError:
                return False

    def poll_all(self) -> list[dict]:
        items: list[dict] = []
        while True:
            try:
                items.append(self.incoming_queue.get_nowait())
            except queue.Empty:
                break
        return items

    def close(self, send_disconnect: bool = True) -> None:
        if send_disconnect and self.connected and not self._stop_event.is_set():
            self.send({"type": "disconnect"})
        self._stop_event.set()
        self.connected = False

        if self._server_sock is not None:
            try:
                self._server_sock.close()
            except OSError:
                pass
            self._server_sock = None

        if self._client_sock is not None:
            try:
                self._client_sock.close()
            except OSError:
                pass
            self._client_sock = None
