import hashlib
import json
from copy import deepcopy
from enum import Enum, auto


class RecoveryStep(Enum):
    IDLE = auto()              # Normal gameplay or disconnected
    SYNCING_STATE = auto()     # Step 1: Exchange snapshots & pick winning board
    CONFIRMING_STATE = auto()  # Step 2: Confirm both players have identical board


class GameSession:
    """Manages multiplayer identity and 2-step game-state recovery."""

    def __init__(self, send_network, get_game_widget, set_local_side, update_lobby_status):
        self.send_network = send_network
        self.get_game_widget = get_game_widget
        self.set_local_side = set_local_side
        self.update_lobby_status = update_lobby_status
        self.reset()

    def reset(self):
        self.local_side = None
        self.room_id = None
        self.network_user_id = None
        self.opponent_user_id = None
        self.cancel_recovery()

    def cancel_recovery(self):
        self.step = RecoveryStep.IDLE
        self.connection_id = None
        self.pending_messages = []
        self.shared_game_id = None
        self.selected_hash = None
        self.selected_revision = None
        self.local_confirmed = False
        self.remote_confirmed = False

    # =========================================================================
    # 1. Public Entry Points (Called by main.py)
    # =========================================================================

    def set_connection_identity(self, message):
        conn_id = message.get("connectionId")
        if not self._is_valid_str(conn_id):
            return False

        self.connection_id = conn_id
        self.room_id = message.get("roomId")
        self.network_user_id = message.get("userId")
        self.opponent_user_id = message.get("opponentUserId")

        # Keep saved color on reconnect; otherwise use server-assigned side
        widget = self.get_game_widget()
        saved_side = widget.saved_game_state.get("local_side") if (widget and widget.saved_game_state) else None
        side = next((s for s in (saved_side, self.local_side, message.get("side")) if s in ("red", "black")), None)

        if not side:
            return False

        self.local_side = side
        self.set_local_side(side)
        return True

    def begin_recovery(self):
        widget = self.get_game_widget()
        if not self.connection_id or not widget or self.step != RecoveryStep.IDLE:
            return
        if not self._is_valid_str(widget.game_id):
            return

        self.step = RecoveryStep.SYNCING_STATE
        self.shared_game_id = widget.game_id
        self.local_confirmed = False
        self.remote_confirmed = False
        widget.pause_game("Synchronizing game with opponent...")

        # Step 1: Send our current snapshot immediately
        state = self._get_snapshot(widget)
        state["game_id"] = widget.game_id
        state["local_side"] = self.local_side

        self.send_network({
            "type": "SYNC_GAME_STATE",
            "state": state,
            "connectionId": self.connection_id,
        })

        # Replay any snapshot/ack that arrived early before begin_recovery() ran
        queued, self.pending_messages = self.pending_messages, []
        for msg in queued:
            if msg.get("connectionId") == self.connection_id:
                self.handle_message(msg)

    def handle_message(self, message):
        routes = {
            "REMOTE_GAME_STATE": lambda m: self._on_remote_game_state(m.get("state")),
            "REMOTE_GAME_STATE_ACK": self._on_remote_state_ack,
        }
        kind = message.get("type")
        if kind not in routes:
            return False

        conn_id = message.get("connectionId")
        if not self._is_valid_str(conn_id):
            return True

        # Buffer if recovery hasn't started yet; ignore old connections
        if self.connection_id is None or self.step == RecoveryStep.IDLE:
            self.pending_messages.append(deepcopy(message))
            return True

        if conn_id == self.connection_id:
            routes[kind](message)
        return True

    # =========================================================================
    # 2. Step 1: Compare Snapshots & Pick Winning Board
    # =========================================================================

    def _on_remote_game_state(self, remote_state):
        widget = self.get_game_widget()
        if self.step != RecoveryStep.SYNCING_STATE or not widget or not isinstance(remote_state, dict):
            return

        local_state = self._get_snapshot(widget)
        local_id = local_state.get("game_id")
        remote_id = remote_state.get("game_id")
        local_rev = local_state.get("revision", 0)
        remote_rev = remote_state.get("revision")

        if not (self._is_valid_str(local_id) and self._is_valid_str(remote_id)):
            return
        if not (self._is_valid_rev(local_rev) and self._is_valid_rev(remote_rev)):
            return

        # Scenario 6: Both have saved progress (rev > 0) for DIFFERENT games
        if local_rev > 0 and remote_rev > 0 and local_id != remote_id:
            widget.pause_game("Saved game conflict. Game remains paused.")
            self.step = RecoveryStep.IDLE
            return

        # Pick winner: higher revision wins; if tied (including rev == 0), Red wins
        if remote_rev > local_rev:
            chosen = remote_state
        elif local_rev > remote_rev:
            chosen = local_state
        else:
            same_board = self.snapshot_hash(local_state) == self.snapshot_hash(remote_state)
            chosen = local_state if (same_board or self.local_side == "red") else remote_state

        # If both players claim the same color, resolve it deterministically
        remote_side = remote_state.get("local_side")
        if remote_side in ("red", "black") and remote_side == self.local_side:
            if remote_rev > local_rev:
                my_side = "black" if remote_side == "red" else "red"
            elif local_rev > remote_rev:
                my_side = self.local_side
            else:
                my_side = "red" if (self.network_user_id or "") < (self.opponent_user_id or "") else "black"

            self.local_side = my_side
            self.set_local_side(my_side)

        # Clean up temporary local save if adopting a different game_id
        agreed_id = chosen["game_id"]
        if agreed_id != local_id:
            widget.state_store.delete(local_id)

        self.shared_game_id = widget.game_id = agreed_id
        if widget.restore_game_state(chosen) is False:
            return

        widget.save_game_state()
        final_state = widget.export_game_state()
        self.selected_hash = self.snapshot_hash(final_state)
        self.selected_revision = final_state["revision"]

        # Step 2: Confirm our chosen board hash
        self.step = RecoveryStep.CONFIRMING_STATE
        self.local_confirmed = True
        self.send_network({
            "type": "SET_GAME_STATE_ACK",
            "gameId": self.shared_game_id,
            "revision": self.selected_revision,
            "stateHash": self.selected_hash,
            "connectionId": self.connection_id,
        })
        self._try_finish()

    # =========================================================================
    # 3. Step 2: Confirm Matching Hash & Resume
    # =========================================================================

    def _on_remote_state_ack(self, message):
        widget = self.get_game_widget()
        if self.step != RecoveryStep.CONFIRMING_STATE or not widget:
            return

        if message.get("gameId") != self.shared_game_id or message.get("revision") != self.selected_revision:
            return

        if message.get("stateHash") != self.selected_hash:
            widget.pause_game("Game recovery conflict. Game remains paused.")
            return

        self.remote_confirmed = True
        self._try_finish()

    def _try_finish(self):
        widget = self.get_game_widget()
        if widget and self.step == RecoveryStep.CONFIRMING_STATE and self.local_confirmed and self.remote_confirmed:
            self.step = RecoveryStep.IDLE
            widget.resume_game("Game synchronized. You may continue.")
            print("[GAME] Recovery completed.")

    # =========================================================================
    # 4. Pure Utility Helpers
    # =========================================================================

    @staticmethod
    def _is_valid_str(val):
        return isinstance(val, str) and bool(val.strip())

    @staticmethod
    def _is_valid_rev(val):
        return isinstance(val, int) and not isinstance(val, bool) and val >= 0

    @staticmethod
    def _get_snapshot(widget):
        return deepcopy(widget.saved_game_state) if widget.saved_game_state is not None else widget.export_game_state()

    @staticmethod
    def snapshot_hash(state):
        fields = ("game_id", "revision", "board", "turn", "history", "last_move", "result")
        payload = {key: state.get(key) for key in fields}
        payload["seen_move_ids"] = sorted(state.get("seen_move_ids", []))
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()
