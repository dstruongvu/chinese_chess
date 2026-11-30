
import uuid

from kivy.app import App
from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.utils import get_color_from_hex

from game.engine import XiangqiGame, side_of
from game.game_state_manager import GameStateManager
from game.game_state_store import GameStateStore
from ui.board_widget import XiangqiBoard
from ui.fonts import CHINESE_FONT


class GameScreen(BoxLayout):


    def __init__(
        self,
        mode="single",
        local_side=None,
        game_id=None,
        room_id=None,
        room_password=None,
        on_local_move=None,
        on_back=None,
        **kwargs
    ):
        super().__init__(
            orientation="vertical",
            size_hint=(1, 1),
            padding=dp(10),
            spacing=dp(6),
            **kwargs
        )

        # Basic game configuration
        self.mode = mode
        self.local_side = local_side
        self.on_local_move = on_local_move
        self.on_back = on_back

        # Multiplayer connection state
        self.network_ready = (mode == "single")
        self.paused = False

        # Game engine
        self.game = XiangqiGame()
        self.selected = None

        self.state_store = GameStateStore(
            App.get_running_app().user_data_dir
        )

        self.state_manager = GameStateManager(
            self.game,
            self.state_store,
            game_mode=mode,
            room_id=room_id,
            room_password=room_password
        )

        self.game_id = game_id

        saved_state = None

        if game_id:
            saved_state = self.state_manager.load(game_id)

        if saved_state:
            self.game_id = saved_state["game_id"]
            room_id = room_id or saved_state.get("room_id")
            room_password = room_password or saved_state.get("room_password")
            print(f"[GAME] Loaded saved game: {self.game_id}")


        if self.game_id is None:
            self.game_id = str(uuid.uuid4())

        self.state_manager.game_id = self.game_id
        self.state_manager.game_mode = mode
        self.state_manager.room_id = room_id
        self.state_manager.room_password = room_password

        print(f"[GAME] Mode: {mode}")
        print(f"[GAME] Game ID: {self.game_id}")
        print(f"[GAME] Room ID: {room_id}")

        self._build_ui()

        # Save the initial state so a new game also appears
        # in the Game Manager before the first move.
        self.save_game_state()


    # ---------------------------------------------------------
    # UI
    # ---------------------------------------------------------

    def _build_ui(self):

        self.add_widget(Label(
            text="象棋  ·  XIANGQI",
            size_hint_y=None,
            height=dp(38),
            font_name=CHINESE_FONT,
            font_size="22sp",
            bold=True,
            color=get_color_from_hex("#3B2415")
        ))

        self.status = Label(
            text=self.game.status_text(),
            size_hint_y=None,
            height=dp(30),
            font_size="17sp",
            bold=True,
            color=get_color_from_hex("#3B2415")
        )
        self.add_widget(self.status)

        # self.board = XiangqiBoard(
        #     self.game,
        #     self.tap,
        #     size_hint=(1, 1),
        # )
        self.board = XiangqiBoard(
            self.game,
            self.tap,
            flipped=(self.mode == "multiplayer" and self.local_side == "black"),
            size_hint=(1, 1),
        )
            
        self.add_widget(self.board)


        self.add_widget(BoxLayout(
            size_hint=(1, None),
            height=dp(12)
        ))

        bar = BoxLayout(
            orientation="horizontal",
            size_hint=(1, None),
            height=dp(42),
            spacing=dp(10)
        )

        back = Button(text="MENU", bold=True)
        back.bind(
            on_release=lambda *_:
            self.on_back() if self.on_back else None
        )
        bar.add_widget(back)

        undo = Button(
            text="UNDO",
            bold=True,
            disabled=(self.mode == "multiplayer")
        )
        undo.bind(on_release=lambda *_: self.undo())
        bar.add_widget(undo)

        restart = Button(
            text="RESTART",
            bold=True,
            disabled=(self.mode == "multiplayer")
        )
        restart.bind(on_release=lambda *_: self.restart())
        bar.add_widget(restart)

        self.add_widget(bar)

        self.help = Label(
            text=self._initial_help(),
            size_hint_y=None,
            height=dp(32),
            font_size="12sp",
            color=get_color_from_hex("#3B2415")
        )
        self.add_widget(self.help)

    def _initial_help(self):
        if self.mode == "multiplayer":
            return "Waiting for the network connection..."

        return "Select a piece, then select a highlighted destination."

    # ---------------------------------------------------------
    # Compatibility properties for GameSession
    # ---------------------------------------------------------

    @property
    def game_revision(self):
        return self.state_manager.revision

    @game_revision.setter
    def game_revision(self, value):
        self.state_manager.revision = value

    @property
    def seen_move_ids(self):
        return self.state_manager.seen_move_ids

    @property
    def saved_game_state(self):
        return self.state_manager.saved_game_state

    # ---------------------------------------------------------
    # Multiplayer connection status
    # ---------------------------------------------------------

    def set_network_status(self, message, connected):
        self.network_ready = bool(connected)
        self.help.text = message
        self.clear_selection()
        self.refresh()

    def pause_game(self, message="Opponent disconnected. Game paused."):

        if self.mode != "multiplayer":
            return

        self.paused = True
        self.network_ready = False
        self.selected = None

        self.help.text = message
        self.refresh()

        print("[GAME] Game paused.")

    def resume_game(self, message="Opponent reconnected. Game resumed."):

        if self.mode != "multiplayer":
            return

        self.paused = False
        self.network_ready = True
        self.selected = None

        self.help.text = message
        self.refresh()

        print("[GAME] Game resumed.")

    # ---------------------------------------------------------
    # Local gameplay
    # ---------------------------------------------------------

    def tap(self, square):

        if self.paused:
            self.help.text = (
                "Game paused. Waiting for opponent to reconnect."
            )
            return

        if self.game.result:
            self.help.text = "Game over."
            return

        if self.mode == "multiplayer":

            if not self.network_ready:
                self.help.text = (
                    "Network is not ready. Moves are paused."
                )
                return

            if self.local_side is None:
                self.help.text = (
                    "Your player color has not been assigned."
                )
                return

        row, col = square
        piece = self.game.board[row][col]

        if self.selected is None:

            if side_of(piece) == self.game.turn:

                if (
                    self.mode == "multiplayer"
                    and side_of(piece) != self.local_side
                ):
                    self.help.text = "Wait for your opponent's turn."
                    return

                self.selected = square
                self.board.selected = square
                self.board.legal_targets = (
                    self.game.legal_moves_from(row, col)
                )

                self.help.text = (
                    f"{len(self.board.legal_targets)} "
                    "legal destination(s)."
                )

            else:
                self.help.text = (
                    f"Select a {self.game.turn} piece."
                )

        elif square == self.selected:

            self.clear_selection()
            self.help.text = "Selection cleared."

        elif square in self.board.legal_targets:

            start = self.selected
            moving_piece = self.game.board[start[0]][start[1]]
            moving_side = side_of(moving_piece)

            ok, detail = self.game.move(start, square)

            if ok:
                self.state_manager.increment_revision()

                if self.mode == "multiplayer":
                    move_id = str(uuid.uuid4())
                    self.state_manager.add_move_id(move_id)

                self.save_game_state()

                if self.mode == "multiplayer":
                    packet = {
                        "type": "LOCAL_MOVE",
                        "moveId": move_id,
                        "moveNumber": len(self.game.history),
                        "start": list(start),
                        "end": list(square),
                        "side": moving_side,
                        "piece": moving_piece
                    }

                    if self.on_local_move is not None:
                        self.on_local_move(packet)

            self.clear_selection()
            self.help.text = detail

        elif side_of(piece) == self.game.turn:

            if (
                self.mode == "multiplayer"
                and side_of(piece) != self.local_side
            ):
                self.clear_selection()
                self.help.text = "Wait for your opponent's turn."

            else:
                self.selected = square
                self.board.selected = square
                self.board.legal_targets = (
                    self.game.legal_moves_from(row, col)
                )
                self.help.text = "Choose a highlighted destination."

        else:
            self.clear_selection()
            self.help.text = "That destination is not legal."

        self.refresh()

    # ---------------------------------------------------------
    # Remote gameplay
    # ---------------------------------------------------------

    def apply_remote_move(self, packet):

        if self.mode == "multiplayer" and (
            self.paused or not self.network_ready
        ):
            print(
                "[GAME] Ignored remote move while game is paused."
            )
            return False, "Game is paused."

        if self.mode != "multiplayer":
            return False, "This is not a multiplayer game."

        if not isinstance(packet, dict):
            return False, "Move packet is not an object."

        move_id = packet.get("moveId")

        if not isinstance(move_id, str) or not move_id:
            return False, "Move ID is missing."

        if self.state_manager.has_seen_move(move_id):
            return False, "Duplicate move ignored."

        move_number = packet.get("moveNumber")

        if not isinstance(move_number, int) or isinstance(move_number, bool):
            return False, "Move number is invalid."

        if move_number != len(self.game.history) + 1:
            return False, "Unexpected move number."

        start = packet.get("start")
        end = packet.get("end")

        if (
            not isinstance(start, list)
            or len(start) != 2
            or not isinstance(end, list)
            or len(end) != 2
            or not all(
                isinstance(value, int) and not isinstance(value, bool)
                for value in start + end
            )
        ):
            return False, "Move coordinates are invalid."

        sr, sc = start
        er, ec = end

        if not (
            self.game.inside(sr, sc)
            and self.game.inside(er, ec)
        ):
            return False, "Move is outside the board."

        piece = self.game.board[sr][sc]

        if piece == ".":
            return False, "The starting square is empty."

        if packet.get("piece") != piece:
            return False, "Piece does not match the current board."

        if packet.get("side") != side_of(piece):
            return False, "Piece color does not match the packet."

        if packet.get("side") == self.local_side:
            return False, (
                "Received a move from the local player's side."
            )

        if self.game.turn != packet.get("side"):
            return False, "It is not the opponent's turn."

        self.clear_selection()

        ok, detail = self.game.move((sr, sc), (er, ec))

        if not ok:
            return False, detail

        self.state_manager.increment_revision()
        self.state_manager.add_move_id(move_id)

        self.save_game_state()

        self.help.text = f"Opponent: {detail}"
        self.refresh()

        return True, detail

    # ---------------------------------------------------------
    # Board display
    # ---------------------------------------------------------

    def clear_selection(self):
        self.selected = None
        self.board.selected = None
        self.board.legal_targets = []

    # def refresh(self):
    #     self.status.text = self.game.status_text()
    #     self.board.redraw()

    def refresh(self):
        self.board.flipped = (self.mode == "multiplayer" and self.local_side == "black")
        self.status.text = self.game.status_text()
        self.board.redraw()


    # ---------------------------------------------------------
    # Single-player actions
    # ---------------------------------------------------------

    def undo(self):
        if self.game.undo():
            self.state_manager.increment_revision()
            self.save_game_state()

            self.clear_selection()
            self.help.text = "Last move undone."
            self.refresh()
        else:
            self.help.text = "There is no move to undo."

    def restart(self):

        self.game.reset()
        new_game_id = str(uuid.uuid4())
        self.state_manager.reset(new_game_id)

        self.game_id = new_game_id

        self.save_game_state()

        self.clear_selection()
        self.help.text = "New game. Red moves first."
        self.refresh()

    # ---------------------------------------------------------
    # Game-state snapshot interface
    # ---------------------------------------------------------

    @property
    def game_id(self):
        return self.state_manager.game_id

    @game_id.setter
    def game_id(self, value):
        self.state_manager.game_id = value

    def export_game_state(self):
        return self.state_manager.export(self.local_side)

    def restore_game_state(self, state):

        if not self.state_manager.restore(state):
            return False

        self.clear_selection()
        self.help.text = "Game state recovered successfully."
        self.refresh()

        return True

    # ---------------------------------------------------------
    # Persistence interface
    # ---------------------------------------------------------

    def save_game_state(self):
        return self.state_manager.save(self.local_side)
