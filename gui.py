from __future__ import annotations

import random
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

from engine import Color, ImperialChessEngine, Piece, PieceType, Pos
from network import NetworkSession, get_local_ip


class ImperialChessApp:
    SQUARE_SIZE = 68
    MARGIN = 32
    BOARD_PIXELS = SQUARE_SIZE * ImperialChessEngine.BOARD_SIZE
    CANVAS_SIZE = BOARD_PIXELS + 2 * MARGIN

    BG_DARK = "#2E241F"
    PANEL_BG = "#3A2D27"
    HEADER_BG = "#4A2C1D"
    TEXT_LIGHT = "#F5E6C8"
    TEXT_MUTED = "#E0D5C8"

    LIGHT_SQ = "#F3E7D3"
    DARK_SQ = "#C49A6C"
    BORDER_BG = "#4A2C1D"
    BORDER_FG = "#F5E6C8"

    CHAIN_FILL = "#FCE38A"
    ACTIVE_FILL = "#E6B800"
    PASS_OUTLINE = "#1E88E5"
    CAPTURE_RING = "#D32F2F"
    MOVE_DOT = "#2E7D32"

    BTN_PRIMARY = "#6D4C3D"
    BTN_PRIMARY_ACTIVE = "#855E4B"
    BTN_SECONDARY = "#5A463B"
    BTN_SECONDARY_ACTIVE = "#72594B"
    BTN_ACCENT = "#8B3A2B"
    BTN_ACCENT_ACTIVE = "#A64836"
    BTN_INFO = "#3B5E7A"
    BTN_INFO_ACTIVE = "#4B7596"

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Imperial Chess (9×9)")
        self.root.configure(bg=self.BG_DARK)
        self.root.resizable(False, False)

        self.engine = ImperialChessEngine()
        self.current_view: str = "menu"
        self.game_mode: str = "local"
        self.local_color: Optional[Color] = None
        self.flipped: bool = False
        self.peer_label: str = ""

        self.network: Optional[NetworkSession] = None
        self.online_disconnected: bool = False
        self.rematch_pending: bool = False
        self._poll_after_id: Optional[str] = None
        self._status_override: Optional[str] = None

        self.container = tk.Frame(self.root, bg=self.BG_DARK)
        self.container.pack(fill=tk.BOTH, expand=True)

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.show_menu()

    def _clear_view(self) -> None:
        self._cancel_poll()
        self.root.unbind("<Escape>")
        for child in self.container.winfo_children():
            child.destroy()

    def _cancel_poll(self) -> None:
        if self._poll_after_id is not None:
            try:
                self.root.after_cancel(self._poll_after_id)
            except tk.TclError:
                pass
            self._poll_after_id = None

    def _close_network(self, send_disconnect: bool = True) -> None:
        self._cancel_poll()
        if self.network is not None:
            self.network.close(send_disconnect=send_disconnect)
            self.network = None
        self.online_disconnected = False
        self.rematch_pending = False

    def on_close(self) -> None:
        self._close_network(send_disconnect=True)
        self.root.destroy()

    # ------------------------------------------------------------------
    # MAIN MENU
    # ------------------------------------------------------------------
    def show_menu(self) -> None:
        self._close_network(send_disconnect=True)
        self._clear_view()
        self.current_view = "menu"

        outer = tk.Frame(self.container, bg=self.BG_DARK, padx=48, pady=42)
        outer.pack(fill=tk.BOTH, expand=True)

        card = tk.Frame(
            outer,
            bg=self.PANEL_BG,
            padx=44,
            pady=34,
            relief=tk.RIDGE,
            bd=3,
            highlightthickness=2,
            highlightbackground="#8C6239",
        )
        card.pack(expand=True)

        tk.Label(
            card,
            text="IMPERIAL CHESS",
            font=("Georgia", 28, "bold"),
            bg=self.PANEL_BG,
            fg="#D4AF37",
        ).pack(pady=(0, 6))

        tk.Label(
            card,
            text="9×9 Field",
            font=("Georgia", 11, "italic"),
            bg=self.PANEL_BG,
            fg=self.TEXT_LIGHT,
        ).pack(pady=(0, 26))

        btn_cfg = {
            "font": ("Georgia", 13, "bold"),
            "fg": "#FFFDF7",
            "width": 22,
            "pady": 10,
            "bd": 2,
            "relief": tk.RAISED,
            "cursor": "hand2",
        }

        self.menu_local_btn = tk.Button(
            card,
            text="1. Local",
            command=lambda: self.show_game(mode="local"),
            bg=self.BTN_PRIMARY,
            activebackground=self.BTN_PRIMARY_ACTIVE,
            **btn_cfg,
        )
        self.menu_local_btn.pack(pady=6)

        self.menu_online_btn = tk.Button(
            card,
            text="2. Online",
            command=self.show_online_lobby,
            bg=self.BTN_INFO,
            activebackground=self.BTN_INFO_ACTIVE,
            **btn_cfg,
        )
        self.menu_online_btn.pack(pady=6)

        self.menu_rules_btn = tk.Button(
            card,
            text="3. Rules",
            command=self.show_rules,
            bg=self.BTN_SECONDARY,
            activebackground=self.BTN_SECONDARY_ACTIVE,
            **btn_cfg,
        )
        self.menu_rules_btn.pack(pady=6)

        self.menu_quit_btn = tk.Button(
            card,
            text="Quit",
            command=self.on_close,
            bg=self.BTN_ACCENT,
            activebackground=self.BTN_ACCENT_ACTIVE,
            **btn_cfg,
        )
        self.menu_quit_btn.pack(pady=(16, 0))

    # ------------------------------------------------------------------
    # RULES VIEW
    # ------------------------------------------------------------------
    def show_rules(self) -> None:
        self._clear_view()
        self.current_view = "rules"

        outer = tk.Frame(self.container, bg=self.BG_DARK, padx=20, pady=18)
        outer.pack(fill=tk.BOTH, expand=True)

        header = tk.Frame(outer, bg=self.HEADER_BG, padx=14, pady=10, relief=tk.RIDGE, bd=2)
        header.pack(fill=tk.X, pady=(0, 12))

        tk.Label(
            header,
            text="RULES OF IMPERIAL CHESS",
            font=("Georgia", 18, "bold"),
            bg=self.HEADER_BG,
            fg="#D4AF37",
        ).pack(side=tk.LEFT)

        tk.Button(
            header,
            text="← Back to Menu",
            command=self.show_menu,
            bg=self.BTN_PRIMARY,
            fg="#FFFDF7",
            activebackground=self.BTN_PRIMARY_ACTIVE,
            font=("Segoe UI", 10, "bold"),
            padx=12,
            pady=4,
        ).pack(side=tk.RIGHT)

        text_frame = tk.Frame(outer, bg=self.PANEL_BG, padx=8, pady=8, relief=tk.RIDGE, bd=2)
        text_frame.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL)
        rules_widget = tk.Text(
            text_frame,
            width=82,
            height=28,
            wrap=tk.WORD,
            yscrollcommand=scrollbar.set,
            bg=self.PANEL_BG,
            fg=self.TEXT_LIGHT,
            font=("Segoe UI", 10),
            padx=14,
            pady=12,
            bd=0,
            highlightthickness=0,
        )
        scrollbar.config(command=rules_widget.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        rules_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        rules_text = (
            "BOARD & STARTING SETUP (9×9)\n"
            "• Files are labeled a–i and ranks 1–9.\n"
            "• White starts on ranks 1–3; Black starts symmetrically on ranks 9–7:\n"
            "  - Back rank (1 / 9): Legate (c, g), Praetor (d, f), Consul (e).\n"
            "  - Middle rank (2 / 8): Knight (a, d, f, i), Centurion (b, e, h).\n"
            "  - Front rank (3 / 7): 9 Legionaries across all files a–i.\n\n"
            "1. CONSUL ORDERS & COMMAND CHAIN\n"
            "• Each player's Consul begins with 3 orders per turn.\n"
            "• Every order starts at your Consul. Passing an order down the chain is FREE; "
            "executing a move consumes 1 order.\n"
            "• Passing ranges use Chebyshev squares centered on the passer; other pieces do not block passing:\n"
            "  - Consul (C): may pass to ANY friendly piece within a 7×7 square (range 3).\n"
            "  - Legate (Lg): may pass an order to a friendly Knight, Centurion, or Legionary "
            "within a 5×5 square (range 2). Cannot pass to Consul, Praetor, or another Legate.\n"
            "  - Centurion (Cn): may pass an order ONLY to a friendly Legionary within a 3×3 square (range 1).\n"
            "  - Praetor (Pr), Knight (Kn), Legionary (Le): cannot pass orders — they must execute a move.\n\n"
            "2. PIECE MOVEMENTS & CAPTURES\n"
            "All pieces capture in the exact same way they move (no jumping over pieces).\n"
            "• Consul (C): Moves 1 square in any of the 8 directions.\n"
            "• Legate (Lg): Slides any number of squares diagonally.\n"
            "• Centurion (Cn): Moves 1 square orthogonally (up, down, left, or right).\n"
            "• Praetor (Pr): Moves 1 square diagonally in any of the 4 diagonal directions, "
            "OR slides any number of squares horizontally left or right.\n"
            "• Knight (Kn): Moves 1 square backward, left, or right (relative to its arrow ▲/▼), "
            "OR slides any number of squares forward, forward-left, or forward-right. "
            "Turns around (flips direction) when landing on the far edge in its forward direction.\n"
            "• Legionary (Le): Moves 1 square onto any of the 3 squares directly in front of it.\n\n"
            "3. VICTORY CONDITIONS\n"
            "• Capture the enemy Consul to win immediately.\n"
            "• When a Legionary reaches the enemy back rank (rank 9 for White, rank 1 for Black) for the "
            "first time (marked ★), it permanently strips 1 order from the enemy Consul. "
            "Stripping all 3 orders wins immediately.\n\n"
            "4. CONTROLS & ONLINE PLAY\n"
            "• Click a blue-outlined friendly piece to pass the active order.\n"
            "• Click a green dot (move) or red ring (capture) to execute the move.\n"
            "• Right-click or press Esc (or 'Step Back Chain') to undo an unspent pass.\n"
            "• In Online mode, the board rotates for Black, order-passing remains private until you move, "
            "and Undo Move is disabled."
        )
        rules_widget.insert("1.0", rules_text)
        rules_widget.config(state=tk.DISABLED)

    # ------------------------------------------------------------------
    # ONLINE LOBBY
    # ------------------------------------------------------------------
    def show_online_lobby(self) -> None:
        self._close_network(send_disconnect=True)
        self._clear_view()
        self.current_view = "online_lobby"

        outer = tk.Frame(self.container, bg=self.BG_DARK, padx=24, pady=20)
        outer.pack(fill=tk.BOTH, expand=True)

        header = tk.Frame(outer, bg=self.HEADER_BG, padx=14, pady=10, relief=tk.RIDGE, bd=2)
        header.pack(fill=tk.X, pady=(0, 14))

        tk.Label(
            header,
            text="ONLINE MULTIPLAYER (TCP)",
            font=("Georgia", 18, "bold"),
            bg=self.HEADER_BG,
            fg="#D4AF37",
        ).pack(side=tk.LEFT)

        tk.Button(
            header,
            text="← Back to Menu",
            command=self.show_menu,
            bg=self.BTN_PRIMARY,
            fg="#FFFDF7",
            activebackground=self.BTN_PRIMARY_ACTIVE,
            font=("Segoe UI", 10, "bold"),
            padx=12,
            pady=4,
        ).pack(side=tk.RIGHT)

        cards = tk.Frame(outer, bg=self.BG_DARK)
        cards.pack(fill=tk.BOTH, expand=True)
        cards.columnconfigure(0, weight=1)
        cards.columnconfigure(1, weight=1)

        # Host card
        host_card = tk.LabelFrame(
            cards,
            text="Host Game",
            font=("Georgia", 13, "bold"),
            bg=self.PANEL_BG,
            fg="#D4AF37",
            padx=18,
            pady=14,
            bd=2,
            relief=tk.RIDGE,
        )
        host_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        local_ip = get_local_ip()
        tk.Label(
            host_card,
            text=f"Your LAN IP: {local_ip}",
            font=("Segoe UI", 10, "bold"),
            bg=self.PANEL_BG,
            fg="#FCE38A",
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            host_card,
            text="Port:",
            font=("Segoe UI", 10),
            bg=self.PANEL_BG,
            fg=self.TEXT_LIGHT,
            anchor="w",
        ).pack(fill=tk.X)
        self.host_port_var = tk.StringVar(value="5555")
        self.host_port_entry = tk.Entry(
            host_card,
            textvariable=self.host_port_var,
            font=("Consolas", 11),
            bg="#261E1A",
            fg="#FFFDF7",
            insertbackground="#FFFDF7",
        )
        self.host_port_entry.pack(fill=tk.X, pady=(2, 12))

        tk.Label(
            host_card,
            text="Host Color:",
            font=("Segoe UI", 10),
            bg=self.PANEL_BG,
            fg=self.TEXT_LIGHT,
            anchor="w",
        ).pack(fill=tk.X)
        self.host_color_var = tk.StringVar(value="WHITE")
        color_row = tk.Frame(host_card, bg=self.PANEL_BG)
        color_row.pack(fill=tk.X, pady=(4, 16))
        self.host_radios: list[tk.Radiobutton] = []
        for label, val in (("White", "WHITE"), ("Black", "BLACK"), ("Random", "RANDOM")):
            rb = tk.Radiobutton(
                color_row,
                text=label,
                variable=self.host_color_var,
                value=val,
                bg=self.PANEL_BG,
                fg=self.TEXT_LIGHT,
                selectcolor="#261E1A",
                activebackground=self.PANEL_BG,
                activeforeground="#D4AF37",
                font=("Segoe UI", 10),
            )
            rb.pack(side=tk.LEFT, padx=(0, 12))
            self.host_radios.append(rb)

        self.host_btn = tk.Button(
            host_card,
            text="Host Game",
            command=self._on_start_host,
            bg=self.BTN_PRIMARY,
            fg="#FFFDF7",
            activebackground=self.BTN_PRIMARY_ACTIVE,
            font=("Georgia", 11, "bold"),
            pady=8,
        )
        self.host_btn.pack(fill=tk.X)

        # Join card
        join_card = tk.LabelFrame(
            cards,
            text="Join Game",
            font=("Georgia", 13, "bold"),
            bg=self.PANEL_BG,
            fg="#D4AF37",
            padx=18,
            pady=14,
            bd=2,
            relief=tk.RIDGE,
        )
        join_card.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        tk.Label(
            join_card,
            text="Host IP Address:",
            font=("Segoe UI", 10),
            bg=self.PANEL_BG,
            fg=self.TEXT_LIGHT,
            anchor="w",
        ).pack(fill=tk.X)
        self.join_ip_var = tk.StringVar(value="127.0.0.1")
        self.join_ip_entry = tk.Entry(
            join_card,
            textvariable=self.join_ip_var,
            font=("Consolas", 11),
            bg="#261E1A",
            fg="#FFFDF7",
            insertbackground="#FFFDF7",
        )
        self.join_ip_entry.pack(fill=tk.X, pady=(2, 12))

        tk.Label(
            join_card,
            text="Port:",
            font=("Segoe UI", 10),
            bg=self.PANEL_BG,
            fg=self.TEXT_LIGHT,
            anchor="w",
        ).pack(fill=tk.X)
        self.join_port_var = tk.StringVar(value="5555")
        self.join_port_entry = tk.Entry(
            join_card,
            textvariable=self.join_port_var,
            font=("Consolas", 11),
            bg="#261E1A",
            fg="#FFFDF7",
            insertbackground="#FFFDF7",
        )
        self.join_port_entry.pack(fill=tk.X, pady=(2, 34))

        self.join_btn = tk.Button(
            join_card,
            text="Connect",
            command=self._on_start_join,
            bg=self.BTN_INFO,
            fg="#FFFDF7",
            activebackground=self.BTN_INFO_ACTIVE,
            font=("Georgia", 11, "bold"),
            pady=8,
        )
        self.join_btn.pack(fill=tk.X)

        bottom = tk.Frame(outer, bg=self.PANEL_BG, padx=14, pady=10, relief=tk.RIDGE, bd=2)
        bottom.pack(fill=tk.X, pady=(14, 0))

        self.lobby_status_label = tk.Label(
            bottom,
            text="Enter connection details to host a match or join a host.",
            font=("Segoe UI", 10),
            bg=self.PANEL_BG,
            fg=self.TEXT_LIGHT,
            anchor="w",
        )
        self.lobby_status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.lobby_cancel_btn = tk.Button(
            bottom,
            text="Cancel",
            command=self._on_cancel_lobby,
            state=tk.DISABLED,
            bg=self.BTN_ACCENT,
            fg="#FFFDF7",
            activebackground=self.BTN_ACCENT_ACTIVE,
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=4,
        )
        self.lobby_cancel_btn.pack(side=tk.RIGHT)

    def _set_lobby_busy(self, busy: bool, status_text: str) -> None:
        if not hasattr(self, "lobby_status_label") or not self.lobby_status_label.winfo_exists():
            return
        state_inputs = tk.DISABLED if busy else tk.NORMAL
        self.host_port_entry.config(state=state_inputs)
        self.join_ip_entry.config(state=state_inputs)
        self.join_port_entry.config(state=state_inputs)
        self.host_btn.config(state=state_inputs)
        self.join_btn.config(state=state_inputs)
        for rb in self.host_radios:
            rb.config(state=state_inputs)
        self.lobby_cancel_btn.config(state=tk.NORMAL if busy else tk.DISABLED)
        self.lobby_status_label.config(text=status_text)

    @staticmethod
    def _parse_port(raw: str) -> Optional[int]:
        try:
            port = int(raw.strip())
        except ValueError:
            return None
        if 1 <= port <= 65535:
            return port
        return None

    def _on_start_host(self) -> None:
        port = self._parse_port(self.host_port_var.get())
        if port is None:
            messagebox.showerror("Invalid Port", "Please enter a port number between 1 and 65535.")
            return

        choice = self.host_color_var.get()
        if choice == "RANDOM":
            host_color = random.choice([Color.WHITE, Color.BLACK])
        else:
            host_color = Color(choice)

        session = NetworkSession()
        try:
            session.host(port=port, host_color=host_color)
        except OSError as exc:
            messagebox.showerror("Host Failed", f"Could not bind port {port}:\n{exc}")
            return

        self.network = session
        self._set_lobby_busy(
            True,
            f"Hosting on {get_local_ip()}:{session.bound_port} as {host_color.label} — waiting for opponent...",
        )
        self._schedule_network_poll()

    def _on_start_join(self) -> None:
        host_ip = self.join_ip_var.get().strip()
        if not host_ip:
            messagebox.showerror("Invalid IP", "Please enter the host IP address.")
            return
        port = self._parse_port(self.join_port_var.get())
        if port is None:
            messagebox.showerror("Invalid Port", "Please enter a port number between 1 and 65535.")
            return

        session = NetworkSession()
        self.network = session
        session.connect(host_ip=host_ip, port=port)
        self._set_lobby_busy(True, f"Connecting to {host_ip}:{port}...")
        self._schedule_network_poll()

    def _on_cancel_lobby(self) -> None:
        self._close_network(send_disconnect=False)
        self._set_lobby_busy(False, "Connection cancelled.")

    # ------------------------------------------------------------------
    # GAME VIEW
    # ------------------------------------------------------------------
    def show_game(
        self,
        mode: str = "local",
        local_color: Optional[Color] = None,
        peer: str = "",
    ) -> None:
        self._clear_view()
        self.current_view = "game"
        self.game_mode = mode
        self.local_color = local_color if mode == "online" else None
        self.flipped = mode == "online" and self.local_color == Color.BLACK
        self.peer_label = peer
        self.online_disconnected = False
        self.rematch_pending = False
        self._status_override = None
        self.engine.reset()

        main_frame = tk.Frame(self.container, bg=self.BG_DARK, padx=12, pady=12)
        main_frame.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            main_frame,
            width=self.CANVAS_SIZE,
            height=self.CANVAS_SIZE,
            bg=self.BORDER_BG,
            highlightthickness=2,
            highlightbackground="#8C6239",
        )
        self.canvas.pack(side=tk.LEFT, padx=(0, 14))

        panel = tk.Frame(main_frame, width=360, bg=self.PANEL_BG, padx=14, pady=12)
        panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        panel.pack_propagate(False)

        self.turn_label = tk.Label(
            panel,
            text="",
            font=("Georgia", 16, "bold"),
            bg=self.HEADER_BG,
            fg=self.TEXT_LIGHT,
            pady=8,
            relief=tk.RIDGE,
            bd=2,
        )
        self.turn_label.pack(fill=tk.X, pady=(0, 8))

        if self.game_mode == "online" and self.local_color is not None:
            role_text = f"ONLINE — You play as {self.local_color.label.upper()}"
            if self.peer_label:
                role_text += f" ({self.peer_label})"
            self.online_banner = tk.Label(
                panel,
                text=role_text,
                font=("Segoe UI", 9, "bold"),
                bg="#3B5E7A",
                fg="#FFFDF7",
                pady=4,
            )
            self.online_banner.pack(fill=tk.X, pady=(0, 8))

        orders_frame = tk.LabelFrame(
            panel,
            text="Consul Orders",
            font=("Segoe UI", 10, "bold"),
            bg=self.PANEL_BG,
            fg=self.TEXT_LIGHT,
            padx=10,
            pady=6,
        )
        orders_frame.pack(fill=tk.X, pady=(0, 8))

        self.white_orders_label = tk.Label(
            orders_frame,
            text="",
            font=("Segoe UI", 11, "bold"),
            bg=self.PANEL_BG,
            fg="#FFFDF7",
            anchor="w",
        )
        self.white_orders_label.pack(fill=tk.X)

        self.black_orders_label = tk.Label(
            orders_frame,
            text="",
            font=("Segoe UI", 11, "bold"),
            bg=self.PANEL_BG,
            fg=self.TEXT_MUTED,
            anchor="w",
            pady=2,
        )
        self.black_orders_label.pack(fill=tk.X)

        chain_frame = tk.LabelFrame(
            panel,
            text="Active Command Chain",
            font=("Segoe UI", 10, "bold"),
            bg=self.PANEL_BG,
            fg=self.TEXT_LIGHT,
            padx=10,
            pady=6,
        )
        chain_frame.pack(fill=tk.X, pady=(0, 8))

        self.chain_label = tk.Label(
            chain_frame,
            text="",
            font=("Segoe UI", 10, "bold"),
            bg=self.PANEL_BG,
            fg=self.CHAIN_FILL,
            wraplength=310,
            justify=tk.LEFT,
            anchor="w",
        )
        self.chain_label.pack(fill=tk.X)

        self.status_label = tk.Label(
            panel,
            text="",
            font=("Segoe UI", 9),
            bg=self.BG_DARK,
            fg="#E8DFD3",
            wraplength=320,
            justify=tk.LEFT,
            anchor="w",
            padx=8,
            pady=6,
        )
        self.status_label.pack(fill=tk.X, pady=(0, 10))

        btn_grid = tk.Frame(panel, bg=self.PANEL_BG)
        btn_grid.pack(fill=tk.X, pady=(0, 10))
        btn_grid.columnconfigure(0, weight=1)
        btn_grid.columnconfigure(1, weight=1)

        self.back_chain_btn = tk.Button(
            btn_grid,
            text="Step Back Chain",
            command=self.on_step_back_chain,
            bg=self.BTN_PRIMARY,
            fg="#FFFDF7",
            activebackground=self.BTN_PRIMARY_ACTIVE,
            font=("Segoe UI", 9, "bold"),
            pady=5,
        )
        self.back_chain_btn.grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=(0, 6))

        self.end_turn_btn = tk.Button(
            btn_grid,
            text="End Turn",
            command=self.on_end_turn,
            bg=self.BTN_PRIMARY,
            fg="#FFFDF7",
            activebackground=self.BTN_PRIMARY_ACTIVE,
            font=("Segoe UI", 9, "bold"),
            pady=5,
        )
        self.end_turn_btn.grid(row=0, column=1, sticky="ew", padx=(4, 0), pady=(0, 6))

        self.undo_btn = tk.Button(
            btn_grid,
            text="Undo Move",
            command=self.on_undo_move,
            bg=self.BTN_SECONDARY,
            fg="#FFFDF7",
            activebackground=self.BTN_SECONDARY_ACTIVE,
            font=("Segoe UI", 9, "bold"),
            pady=5,
        )
        self.undo_btn.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=(0, 6))

        new_btn_label = "Rematch" if self.game_mode == "online" else "New Game"
        self.new_game_btn = tk.Button(
            btn_grid,
            text=new_btn_label,
            command=self.on_new_game,
            bg=self.BTN_ACCENT,
            fg="#FFFDF7",
            activebackground=self.BTN_ACCENT_ACTIVE,
            font=("Segoe UI", 9, "bold"),
            pady=5,
        )
        self.new_game_btn.grid(row=1, column=1, sticky="ew", padx=(4, 0), pady=(0, 6))

        self.menu_btn = tk.Button(
            btn_grid,
            text="Main Menu",
            command=self.on_back_to_menu,
            bg=self.BTN_INFO,
            fg="#FFFDF7",
            activebackground=self.BTN_INFO_ACTIVE,
            font=("Segoe UI", 9, "bold"),
            pady=5,
        )
        self.menu_btn.grid(row=2, column=0, columnspan=2, sticky="ew")

        hist_frame = tk.LabelFrame(
            panel,
            text="Move History",
            font=("Segoe UI", 10, "bold"),
            bg=self.PANEL_BG,
            fg=self.TEXT_LIGHT,
            padx=6,
            pady=6,
        )
        hist_frame.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(hist_frame, orient=tk.VERTICAL)
        self.history_list = tk.Listbox(
            hist_frame,
            yscrollcommand=scrollbar.set,
            bg="#261E1A",
            fg="#EFE5D8",
            selectbackground=self.BTN_PRIMARY,
            font=("Consolas", 9),
            bd=0,
            highlightthickness=0,
        )
        scrollbar.config(command=self.history_list.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.history_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.canvas.bind("<Button-3>", self.on_right_click)
        self.root.bind("<Escape>", lambda _e: self.on_step_back_chain())

        self.redraw()
        if self.game_mode == "online":
            self._schedule_network_poll()

    # ------------------------------------------------------------------
    # NETWORK POLLING & HANDLERS
    # ------------------------------------------------------------------
    def _schedule_network_poll(self) -> None:
        self._cancel_poll()
        self._poll_after_id = self.root.after(50, self._poll_network)

    def _poll_network(self) -> None:
        self._poll_after_id = None
        if self.network is None:
            return
        messages = self.network.poll_all()
        for msg in messages:
            if not self._handle_network_message(msg):
                return
        if self.network is not None and self.current_view in ("online_lobby", "game"):
            self._schedule_network_poll()

    def _handle_network_message(self, msg: dict) -> bool:
        mtype = msg.get("type")

        if self.current_view == "online_lobby":
            if mtype == "_connected":
                local_color = Color(msg["local_color"])
                peer = msg.get("peer", "")
                self.show_game(mode="online", local_color=local_color, peer=peer)
                return False
            if mtype in ("_error", "_disconnected"):
                reason = msg.get("message") or msg.get("reason") or "Connection failed."
                self._close_network(send_disconnect=False)
                self._set_lobby_busy(False, reason)
                messagebox.showerror("Connection Error", reason)
                return False
            return True

        if self.current_view == "game" and self.game_mode == "online":
            if mtype == "move":
                try:
                    chain = [tuple(p) for p in msg["chain"]]
                    dest = tuple(msg["dest"])
                    result = self.engine.apply_remote_move(chain, dest)
                    self._status_override = None
                    self.redraw()
                    if result.winner is not None:
                        messagebox.showinfo(
                            "Game Over",
                            f"Victory: {result.winner.label}!\n\n{result.win_reason}",
                        )
                except Exception as exc:
                    self._status_override = f"Remote sync error: {exc}"
                    self.redraw()
            elif mtype == "end_turn":
                if self.engine.winner is None and self.engine.current_turn != self.local_color:
                    self.engine.apply_remote_end_turn()
                    self._status_override = None
                    self.redraw()
            elif mtype == "rematch_request":
                accepted = messagebox.askyesno(
                    "Rematch Requested",
                    "Your opponent wants a rematch (colors will swap). Accept?",
                )
                if self.network is not None:
                    self.network.send({"type": "rematch_response", "accepted": accepted})
                if accepted:
                    self._start_online_rematch()
            elif mtype == "rematch_response":
                self.rematch_pending = False
                if msg.get("accepted"):
                    self._start_online_rematch()
                else:
                    self._status_override = "Opponent declined the rematch."
                    self.redraw()
            elif mtype in ("_disconnected", "_error"):
                reason = msg.get("reason") or msg.get("message") or "Opponent disconnected."
                self.online_disconnected = True
                self._status_override = f"Disconnected: {reason}"
                self.redraw()
                messagebox.showwarning("Disconnected", reason)
                return False
        return True

    def _start_online_rematch(self) -> None:
        if self.local_color is None:
            return
        new_color = self.local_color.opposite
        self.show_game(mode="online", local_color=new_color, peer=self.peer_label)
        self._status_override = f"Rematch started! You are now {new_color.label}."
        self.redraw()

    # ------------------------------------------------------------------
    # BOARD COORDINATE HELPERS
    # ------------------------------------------------------------------
    def _board_to_canvas_rect(self, r: int, c: int) -> tuple[int, int, int, int]:
        n = self.engine.BOARD_SIZE
        canvas_col = (n - 1 - c) if self.flipped else c
        canvas_row = r if self.flipped else (n - 1 - r)
        x1 = self.MARGIN + canvas_col * self.SQUARE_SIZE
        y1 = self.MARGIN + canvas_row * self.SQUARE_SIZE
        return x1, y1, x1 + self.SQUARE_SIZE, y1 + self.SQUARE_SIZE

    def _canvas_to_board_pos(self, x: int, y: int) -> Optional[Pos]:
        n = self.engine.BOARD_SIZE
        bx = x - self.MARGIN
        by = y - self.MARGIN
        if bx < 0 or by < 0 or bx >= self.BOARD_PIXELS or by >= self.BOARD_PIXELS:
            return None
        canvas_col = bx // self.SQUARE_SIZE
        canvas_row = by // self.SQUARE_SIZE
        c = (n - 1 - canvas_col) if self.flipped else canvas_col
        r = canvas_row if self.flipped else (n - 1 - canvas_row)
        if self.engine.in_bounds(r, c):
            return (r, c)
        return None

    # ------------------------------------------------------------------
    # GAME ACTIONS
    # ------------------------------------------------------------------
    def _is_local_players_turn(self) -> bool:
        if self.engine.winner is not None:
            return False
        if self.game_mode == "online":
            return (
                not self.online_disconnected
                and self.local_color is not None
                and self.engine.current_turn == self.local_color
            )
        return True

    def on_right_click(self, _event: tk.Event) -> None:
        self.on_step_back_chain()

    def on_step_back_chain(self) -> None:
        if not self._is_local_players_turn():
            return
        if self.engine.step_back_chain():
            self._status_override = None
            self.redraw()

    def on_end_turn(self) -> None:
        if not self._is_local_players_turn():
            return
        self.engine.end_turn()
        self._status_override = None
        self.redraw()
        if self.game_mode == "online" and self.network is not None:
            self.network.send({"type": "end_turn"})

    def on_undo_move(self) -> None:
        if self.game_mode == "online":
            return
        if self.engine.undo_move():
            self._status_override = None
            self.redraw()

    def on_new_game(self) -> None:
        if self.game_mode == "online":
            if self.online_disconnected or self.network is None:
                messagebox.showinfo("Disconnected", "No active connection for a rematch.")
                return
            if self.rematch_pending:
                return
            self.rematch_pending = True
            self.network.send({"type": "rematch_request"})
            self._status_override = "Rematch request sent to opponent..."
            self.redraw()
            return

        if self.engine.move_history and self.engine.winner is None:
            if not messagebox.askyesno("New Game", "Are you sure you want to start a new game?"):
                return
        self.engine.reset()
        self._status_override = None
        self.redraw()

    def on_back_to_menu(self) -> None:
        if self.game_mode == "online" and not self.online_disconnected and self.network is not None:
            if not messagebox.askyesno(
                "Leave Online Match", "Return to Main Menu and disconnect from the match?"
            ):
                return
        elif self.game_mode == "local" and self.engine.move_history and self.engine.winner is None:
            if not messagebox.askyesno("Main Menu", "Leave the current local game?"):
                return
        self.show_menu()

    def on_canvas_click(self, event: tk.Event) -> None:
        if not self._is_local_players_turn():
            return
        pos = self._canvas_to_board_pos(event.x, event.y)
        if pos is None:
            return

        active = self.engine.active_pos
        if active is None:
            return

        legal_moves = set(self.engine.get_legal_moves(*active))
        pass_targets = set(self.engine.get_pass_targets(*active))

        if pos in legal_moves:
            chain_snapshot = [list(p) for p in self.engine.order_chain]
            result = self.engine.execute_move(pos)
            self._status_override = None
            self.redraw()
            if self.game_mode == "online" and self.network is not None:
                self.network.send(
                    {"type": "move", "chain": chain_snapshot, "dest": list(pos)}
                )
            if result.winner is not None:
                messagebox.showinfo(
                    "Game Over",
                    f"Victory: {result.winner.label}!\n\n{result.win_reason}",
                )
            return

        if pos in pass_targets:
            self.engine.pass_order(pos)
            self._status_override = None
            self.redraw()
            return

        if pos in self.engine.order_chain[:-1]:
            idx = self.engine.order_chain.index(pos)
            self.engine.step_back_chain(idx)
            self._status_override = None
            self.redraw()
            return

        clicked_piece = self.engine.board[pos[0]][pos[1]]
        if clicked_piece is None:
            self._status_override = (
                f"Square {self.engine.pos_to_alg(*pos)} is not a legal move for the active piece."
            )
        elif clicked_piece.color != self.engine.current_turn:
            self._status_override = (
                f"Cannot capture {clicked_piece.piece_type.name_en} on "
                f"{self.engine.pos_to_alg(*pos)} with the active piece."
            )
        else:
            active_piece = self.engine.active_piece
            if active_piece is not None:
                self._status_override = (
                    f"{active_piece.piece_type.name_en} cannot pass an order to "
                    f"{clicked_piece.piece_type.name_en} on {self.engine.pos_to_alg(*pos)}."
                )
        self.redraw()

    # ------------------------------------------------------------------
    # RENDERING
    # ------------------------------------------------------------------
    def _format_orders(self, color: Color) -> str:
        max_ord = self.engine.max_orders[color]
        lost = 3 - max_ord
        if self.engine.winner is not None:
            tokens = ["●"] * max_ord + ["✕"] * lost
        elif color == self.engine.current_turn:
            rem = self.engine.orders_left
            spent = max(0, max_ord - rem)
            tokens = ["●"] * rem + ["○"] * spent + ["✕"] * lost
        else:
            tokens = ["●"] * max_ord + ["✕"] * lost
        active_mark = (
            " ◀" if (self.engine.winner is None and color == self.engine.current_turn) else ""
        )
        return f"{color.label:6s}: {' '.join(tokens)}  ({max_ord}/3 max){active_mark}"

    def redraw(self) -> None:
        if self.current_view != "game":
            return
        self._draw_board()
        self._update_panel()

    def _draw_board(self) -> None:
        self.canvas.delete("all")
        n = self.engine.BOARD_SIZE

        for idx in range(n):
            file_char = self.engine.FILES[(n - 1 - idx) if self.flipped else idx]
            cx = self.MARGIN + idx * self.SQUARE_SIZE + self.SQUARE_SIZE // 2
            self.canvas.create_text(
                cx,
                self.MARGIN // 2,
                text=file_char,
                fill=self.BORDER_FG,
                font=("Georgia", 11, "bold"),
            )
            self.canvas.create_text(
                cx,
                self.MARGIN + self.BOARD_PIXELS + self.MARGIN // 2,
                text=file_char,
                fill=self.BORDER_FG,
                font=("Georgia", 11, "bold"),
            )

            rank_str = str((idx + 1) if self.flipped else (n - idx))
            cy = self.MARGIN + idx * self.SQUARE_SIZE + self.SQUARE_SIZE // 2
            self.canvas.create_text(
                self.MARGIN // 2,
                cy,
                text=rank_str,
                fill=self.BORDER_FG,
                font=("Georgia", 11, "bold"),
            )
            self.canvas.create_text(
                self.MARGIN + self.BOARD_PIXELS + self.MARGIN // 2,
                cy,
                text=rank_str,
                fill=self.BORDER_FG,
                font=("Georgia", 11, "bold"),
            )

        show_overlays = self._is_local_players_turn()
        active = self.engine.active_pos if show_overlays else None
        active_piece = self.engine.active_piece if show_overlays else None
        cmd_range = (
            self.engine.get_command_range(active_piece.piece_type)
            if active_piece is not None
            else 0
        )
        legal_moves = set(self.engine.get_legal_moves(*active)) if active is not None else set()
        pass_targets = set(self.engine.get_pass_targets(*active)) if active is not None else set()
        chain_set = set(self.engine.order_chain) if show_overlays else set()

        for r in range(n):
            for c in range(n):
                x1, y1, x2, y2 = self._board_to_canvas_rect(r, c)
                is_dark = (r + c) % 2 == 0
                fill = self.DARK_SQ if is_dark else self.LIGHT_SQ

                if (r, c) == active:
                    fill = self.ACTIVE_FILL
                elif (r, c) in chain_set:
                    fill = self.CHAIN_FILL

                self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline="#7A5A3E", width=1)

                if (
                    active is not None
                    and cmd_range > 0
                    and (r, c) != active
                    and max(abs(r - active[0]), abs(c - active[1])) <= cmd_range
                ):
                    self.canvas.create_rectangle(
                        x1 + 2,
                        y1 + 2,
                        x2 - 2,
                        y2 - 2,
                        outline="#D4AF37",
                        width=1,
                        dash=(3, 3),
                    )

                if (r, c) in pass_targets:
                    self.canvas.create_rectangle(
                        x1 + 3, y1 + 3, x2 - 3, y2 - 3, outline=self.PASS_OUTLINE, width=3
                    )

                piece = self.engine.board[r][c]
                if piece is not None:
                    self._draw_piece(x1, y1, x2, y2, piece)

                if (r, c) in legal_moves:
                    cx = (x1 + x2) // 2
                    cy = (y1 + y2) // 2
                    if piece is None:
                        rad = 10
                        self.canvas.create_oval(
                            cx - rad,
                            cy - rad,
                            cx + rad,
                            cy + rad,
                            fill=self.MOVE_DOT,
                            outline="#FFFFFF",
                            width=2,
                        )
                    else:
                        self.canvas.create_oval(
                            x1 + 5,
                            y1 + 5,
                            x2 - 5,
                            y2 - 5,
                            outline=self.CAPTURE_RING,
                            width=4,
                        )

        if show_overlays and len(self.engine.order_chain) > 1:
            for i in range(len(self.engine.order_chain) - 1):
                p1 = self.engine.order_chain[i]
                p2 = self.engine.order_chain[i + 1]
                ax1, ay1, ax2, ay2 = self._board_to_canvas_rect(*p1)
                bx1, by1, bx2, by2 = self._board_to_canvas_rect(*p2)
                self.canvas.create_line(
                    (ax1 + ax2) // 2,
                    (ay1 + ay2) // 2,
                    (bx1 + bx2) // 2,
                    (by1 + by2) // 2,
                    fill=self.PASS_OUTLINE,
                    width=3,
                    arrow=tk.LAST,
                    arrowshape=(10, 12, 5),
                )

    def _draw_piece(self, x1: int, y1: int, x2: int, y2: int, piece: Piece) -> None:
        pad = 9
        is_white = piece.color == Color.WHITE
        fill = "#FFFDF7" if is_white else "#262220"
        fg = "#2B1B12" if is_white else self.TEXT_LIGHT
        ring = (
            "#B8860B"
            if piece.piece_type == PieceType.CONSUL
            else (self.BTN_PRIMARY if is_white else "#D4AF37")
        )
        ring_width = 3 if piece.piece_type == PieceType.CONSUL else 2

        self.canvas.create_oval(
            x1 + pad,
            y1 + pad,
            x2 - pad,
            y2 - pad,
            fill=fill,
            outline=ring,
            width=ring_width,
        )

        cx = (x1 + x2) // 2
        cy = (y1 + y2) // 2
        self.canvas.create_text(
            cx,
            cy - 4,
            text=piece.piece_type.short_code,
            fill=fg,
            font=("Georgia", 15, "bold"),
        )
        self.canvas.create_text(
            cx,
            cy + 13,
            text=piece.piece_type.name_en[:4].upper(),
            fill=fg,
            font=("Segoe UI", 6, "bold"),
        )

        if piece.piece_type == PieceType.KNIGHT:
            visual_up = (piece.direction > 0) != self.flipped
            arrow = "▲" if visual_up else "▼"
            self.canvas.create_text(
                x2 - 14,
                y1 + 14,
                text=arrow,
                fill="#D32F2F" if is_white else "#FFB74D",
                font=("Segoe UI", 9, "bold"),
            )
        elif piece.piece_type == PieceType.LEGIONARY and piece.scored:
            self.canvas.create_text(
                x2 - 14, y1 + 14, text="★", fill="#DAA520", font=("Segoe UI", 10, "bold")
            )

    def _update_panel(self) -> None:
        if self.engine.winner is not None:
            self.turn_label.config(
                text=f"VICTORY: {self.engine.winner.label.upper()}!",
                bg=self.MOVE_DOT,
                fg="#FFFFFF",
            )
        else:
            bg = "#5C4033" if self.engine.current_turn == Color.WHITE else "#221D1B"
            self.turn_label.config(
                text=f"Turn {self.engine.turn_number}: {self.engine.current_turn.label.upper()}",
                bg=bg,
                fg=self.TEXT_LIGHT,
            )

        self.white_orders_label.config(text=self._format_orders(Color.WHITE))
        self.black_orders_label.config(text=self._format_orders(Color.BLACK))

        can_act_now = self._is_local_players_turn()

        if self.engine.winner is not None:
            self.chain_label.config(text=self.engine.win_reason or "Game over.")
            hint = "Match finished. Click 'Rematch' or 'Main Menu'." if self.game_mode == "online" else "Game over. Click 'New Game' or 'Undo Move'."
            self.status_label.config(text=self._status_override or hint)
        elif self.game_mode == "online" and self.online_disconnected:
            self.chain_label.config(text="Connection lost")
            self.status_label.config(text=self._status_override or "Opponent disconnected.")
        elif self.game_mode == "online" and not can_act_now:
            self.chain_label.config(
                text=f"Waiting for {self.engine.current_turn.label} to move..."
            )
            self.status_label.config(
                text=self._status_override or f"Opponent's turn ({self.engine.orders_left} order(s) remaining)."
            )
        else:
            parts = []
            for pos in self.engine.order_chain:
                p = self.engine.board[pos[0]][pos[1]]
                name = p.piece_type.name_en if p is not None else "?"
                parts.append(f"{name}({self.engine.pos_to_alg(*pos)})")
            self.chain_label.config(text=" → ".join(parts) if parts else "No Consul")

            if self._status_override:
                self.status_label.config(text=self._status_override)
            else:
                active = self.engine.active_pos
                active_piece = self.engine.active_piece
                if active is not None and active_piece is not None:
                    moves_cnt = len(self.engine.get_legal_moves(*active))
                    pass_cnt = len(self.engine.get_pass_targets(*active))
                    if moves_cnt == 0 and pass_cnt == 0:
                        self.status_label.config(
                            text="Active piece has no legal moves or pass targets. Click 'End Turn'."
                        )
                    else:
                        self.status_label.config(
                            text=(
                                f"Active: {active_piece.piece_type.name_en} ({self.engine.pos_to_alg(*active)}). "
                                f"Moves: {moves_cnt} (green/red), Pass: {pass_cnt} (blue)."
                            )
                        )

        self.back_chain_btn.config(
            state=tk.NORMAL
            if (can_act_now and len(self.engine.order_chain) > 1)
            else tk.DISABLED
        )
        self.end_turn_btn.config(state=tk.NORMAL if can_act_now else tk.DISABLED)
        self.undo_btn.config(
            state=tk.NORMAL
            if (self.game_mode == "local" and self.engine._undo_stack)
            else tk.DISABLED
        )
        if self.game_mode == "online":
            self.new_game_btn.config(
                state=tk.DISABLED if (self.online_disconnected or self.rematch_pending) else tk.NORMAL
            )

        self.history_list.delete(0, tk.END)
        for rec in self.engine.move_history:
            self.history_list.insert(tk.END, rec.summary)
        if self.engine.move_history:
            self.history_list.see(tk.END)
