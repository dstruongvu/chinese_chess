import os

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.uix.screenmanager import Screen, ScreenManager
from kivy.utils import get_color_from_hex, platform

from game.game_state_store import GameStateStore
from network.game_session import GameSession
from ui.game_manager_screen import GameManagerScreen
from ui.game_screen import GameScreen
from ui.main_menu import MainMenu
from ui.multiplayer_lobby import MultiplayerLobby


class XiangqiApp(App):
    title = "Xiangqi - Chinese Chess"

    def build(self):
        if platform != "android":
            Window.size = (760, 900)
        Window.clearcolor = get_color_from_hex("#f4ead7")

        self.network_bridge = None
        self.bridge_started = False
        self.game_widget = None
        self.pending_game_id = None
        self.pending_room_password = None

        self.game_state_store = GameStateStore(self.user_data_dir)
        self.session = GameSession(
            send_network=self.send_to_network_js,
            get_game_widget=lambda: self.game_widget,
            set_local_side=self._set_local_side,
            update_lobby_status=self.update_lobby_status,
        )

        self.manager = ScreenManager()
        menu_screen = Screen(name="menu")
        menu_screen.add_widget(MainMenu(
            on_single_player=lambda: self.open_game_manager("single"),
            on_multiplayer=lambda: self.open_game_manager("multiplayer"),
        ))
        self.manager.add_widget(menu_screen)
        return self.manager

    @property
    def user_data_dir(self):
        custom = os.environ.get("XIANGQI_DATA_DIR")
        if custom:
            os.makedirs(custom, exist_ok=True)
            return custom
        return super().user_data_dir


    @property
    def local_side(self):
        return self.session.local_side

    def _set_local_side(self, side):
        self.session.local_side = side
        if self.game_widget and self.game_widget.mode == "multiplayer":
            self.game_widget.local_side = side

    # =========================================================================
    # 1. Screen Navigation & Saved Games
    # =========================================================================

    def _show_screen(self, name, widget):
        if self.manager.has_screen(name):
            self.manager.remove_widget(self.manager.get_screen(name))
        screen = Screen(name=name)
        screen.add_widget(widget)
        self.manager.add_widget(screen)
        self.manager.current = name

    def return_to_menu(self):
        self.pending_game_id = None
        self.manager.current = "menu"

    def open_game_manager(self, mode):
        widget = GameManagerScreen(
            mode=mode,
            games=self.game_state_store.list_games(game_mode=mode),
            on_new_game=lambda: self.start_new_game(mode),
            on_reconnect=lambda game_id: self.reconnect_saved_game(mode, game_id),
            on_delete=lambda game_id: self.delete_saved_game(mode, game_id),
            on_back=self.return_to_menu,
        )
        self._show_screen("game_manager", widget)

    def start_new_game(self, mode):
        if mode == "single":
            self.open_game("single")
        else:
            self.open_multiplayer_lobby()

    def delete_saved_game(self, mode, game_id):
        if self.game_state_store.delete(game_id):
            print(f"[GAME] Deleted saved game: {game_id}")
        else:
            print(f"[GAME] Could not delete saved game: {game_id}")
        self.open_game_manager(mode)

    def reconnect_saved_game(self, mode, game_id):
        if mode == "single":
            self.open_game("single", game_id=game_id)
            return

        saved_state = self.game_state_store.load(game_id)
        if not isinstance(saved_state, dict):
            print("[GAME] Could not load saved multiplayer game.")
            return

        room_id = saved_state.get("room_id")
        room_password = saved_state.get("room_password")
        if not room_id or not room_password:
            print("[GAME] Saved game has no room credentials. Cannot reconnect automatically.")
            return

        self.pending_game_id = game_id
        self.pending_room_password = room_password
        self.open_multiplayer_lobby(
            room_id=room_id,
            reconnect_game_id=game_id,
            reconnect_password=room_password,
        )

    def open_game(self, mode, game_id=None, room_id=None, room_password=None):
        is_multiplayer = mode == "multiplayer"
        if is_multiplayer:
            game_id = game_id or self.session.shared_game_id
            room_id = room_id or self.session.room_id

        widget = GameScreen(
            mode=mode,
            on_local_move=self.send_move_to_webview if is_multiplayer else None,
            on_back=self.return_to_menu,
            local_side=self.session.local_side if is_multiplayer else None,
            game_id=game_id,
            room_id=room_id,
            room_password=room_password,
        )
        self.game_widget = widget

        if is_multiplayer:
            if widget.local_side in ("red", "black"):
                self.session.local_side = widget.local_side
            widget.set_network_status("Connected. Your turn when Red/Black is active.", True)

        self._show_screen("game", widget)

    # =========================================================================
    # 2. Multiplayer Lobby & Network Bridge
    # =========================================================================

    def _start_network_bridge(self):
        if self.network_bridge is None:
            if platform == "android":
                from network.android_webview import AndroidWebView
                self.network_bridge = AndroidWebView()
            else:
                from network.node_bridge import NodeBridge
                self.network_bridge = NodeBridge()
            self.network_bridge.on_message = self.handle_network_message

        if platform == "android":
            if not self.bridge_started:
                self.bridge_started = True
                Clock.schedule_once(lambda dt: self.network_bridge.start(), 0.5)
        else:
            self.network_bridge.start()

    def open_multiplayer_lobby(self, room_id=None, reconnect_game_id=None, reconnect_password=None):
        self._start_network_bridge()
        self.pending_game_id = reconnect_game_id

        lobby = MultiplayerLobby(
            on_join_room=self.join_multiplayer_room,
            on_leave_room=self.leave_multiplayer_room,
            on_back=self.return_to_menu,
        )

        if room_id:
            lobby.room_id_input.text = room_id
            if reconnect_game_id:
                lobby.set_status("Reconnect: enter the shared password.")
            if reconnect_password:
                lobby.password_input.text = reconnect_password
                lobby.set_status("Reconnecting to saved room...")
                Clock.schedule_once(lambda dt: lobby.join_room(), 0.5)

        self._show_screen("lobby", lobby)

    def join_multiplayer_room(self, room_id, password):
        self.pending_room_password = password
        self.send_to_network_js({"type": "JOIN_ROOM", "roomId": room_id, "password": password})

    def leave_multiplayer_room(self):
        self.send_to_network_js({"type": "LEAVE_ROOM"})
        self.game_widget = None
        self.session.reset()
        if self.manager.has_screen("game"):
            self.manager.remove_widget(self.manager.get_screen("game"))

    def send_to_network_js(self, message):
        if self.network_bridge is None:
            print("[APP] Network bridge is not available.")
            return
        self.network_bridge.send_to_js(message)

    def send_move_to_webview(self, message):
        if not self.session.connection_id:
            print("[GAME] Cannot send move without an active connection.")
            return
        self.send_to_network_js({**message, "connectionId": self.session.connection_id})

    def update_lobby_status(self, message):
        if self.manager.has_screen("lobby"):
            self.manager.get_screen("lobby").children[0].set_status(message)

    def update_lobby_peer_count(self, count):
        if self.manager.has_screen("lobby"):
            self.manager.get_screen("lobby").children[0].set_peer_count(count)

    # =========================================================================
    # 3. Incoming Network Message Routing
    # =========================================================================

    def handle_network_message(self, message):
        # Let GameSession handle all recovery protocol messages first
        if self.session.handle_message(message):
            return

        handlers = {
            "GAME_READY": self._on_game_ready,
            "REMOTE_MOVE": self._on_remote_move,
            "PEER_LEFT": self._on_peer_left,
            "PEER_JOINED": lambda m: self.update_lobby_status("Opponent connected. Preparing game..."),
            "ROOM_JOINED": self._on_room_joined,
            "ROOM_STATUS": lambda m: self.update_lobby_status(m.get("status", "Connecting...")),
            "ROOM_LEFT": self._on_room_left,
            "ROOM_ERROR": lambda m: self.update_lobby_status(f"Network error: {m.get('message', 'Unknown error')}"),
            "BRIDGE_READY": lambda m: self.update_lobby_status("Network engine ready."),
            "JS_LOG": lambda m: print(f"[ANDROID JS] {m.get('message', '')}"),
        }

        handler = handlers.get(message.get("type"))
        if handler:
            handler(message)

    def _on_game_ready(self, message):
        if not self.session.set_connection_identity(message):
            self.update_lobby_status("Invalid multiplayer connection.")
            return

        if self.game_widget is None:
            game_id = self.pending_game_id
            password = self.pending_room_password
            self.pending_game_id = None
            self.pending_room_password = None

            self.open_game(
                "multiplayer",
                game_id=game_id,
                room_id=self.session.room_id,
                room_password=password,
            )
        else:
            print(
                "[GAME] Opponent reconnected. Preserving existing board; "
                "recovery required."
            )
            self.game_widget.pause_game(
                "Opponent reconnected. Checking saved game..."
            )
        # Run recovery for BOTH initial connection and mid-game reconnect
        self.session.begin_recovery()

    def _on_remote_move(self, message):
        if self.game_widget is None:
            return

        if message.get("connectionId") != self.session.connection_id:
            print("[GAME] Ignored move from an old connection.")
            return

        ok, detail = self.game_widget.apply_remote_move(message)
        print(f"[GAME] Remote move: ok={ok}, detail={detail}")

    def _on_peer_left(self, message):
        if (
            self.session.opponent_user_id
            and message.get("userId") != self.session.opponent_user_id
        ):
            print("[GAME] Ignored stale peer-disconnect event.")
            return

        self.session.cancel_recovery()

        if self.game_widget is not None:
            self.game_widget.pause_game(
                "Opponent disconnected. Game paused."
            )

        self.update_lobby_status("Opponent disconnected.")
        print("[GAME] Opponent disconnected. Multiplayer game paused.")

    def _on_room_joined(self, message):
        self.update_lobby_status("Joined room. Waiting for opponent...")
        self.update_lobby_peer_count(message.get("peerCount", 0))

    def _on_room_left(self, _message):
        self.update_lobby_status("Not connected.")
        self.update_lobby_peer_count(0)
        self.session.reset()

    def on_stop(self):
        if self.network_bridge is None:
            return

        if platform == "android":
            self.network_bridge.stop_server()
        else:
            self.network_bridge.stop()


if __name__ == "__main__":
    XiangqiApp().run()
