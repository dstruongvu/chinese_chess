
from copy import deepcopy


class GameStateManager:
    def __init__(
        self,
        game,
        state_store,
        game_mode="multiplayer",
        room_id=None,
        room_password=None,
    ):
        self.game = game
        self.state_store = state_store
        self.game_id = None
        self.game_mode = game_mode
        self.room_id = room_id
        self.room_password = room_password
        self.revision = 0
        self.seen_move_ids = set()
        self.saved_game_state = None

    def load(self, game_id=None):
        state = self.state_store.load(game_id)

        if not isinstance(state, dict):
            return None

        if not self.restore(state):
            return None

        return deepcopy(state)

    def export(self, local_side=None):
        return {
            "game_id": self.game_id,
            "game_mode": self.game_mode,
            "room_id": self.room_id,
            "room_password": self.room_password,
            "revision": self.revision,
            "board": deepcopy(self.game.board),
            "turn": self.game.turn,
            "history": deepcopy(self.game.history),
            "last_move": deepcopy(self.game.last_move),
            "result": self.game.result,
            "local_side": local_side,
            "seen_move_ids": list(self.seen_move_ids),
        }

    def restore(self, state):
        if not isinstance(state, dict):
            return False

        try:
            game_id = state["game_id"]
            revision = state["revision"]
            board = state["board"]
            turn = state["turn"]
            history = state["history"]
            seen_move_ids = state["seen_move_ids"]

            if not isinstance(game_id, str) or not game_id:
                return False

            if (
                not isinstance(revision, int)
                or isinstance(revision, bool)
                or revision < 0
            ):
                return False

            if (
                not isinstance(board, list)
                or len(board) != 10
                or any(
                    not isinstance(row, list) or len(row) != 9
                    for row in board
                )
            ):
                return False

            if turn not in ("red", "black"):
                return False

            if not isinstance(history, list):
                return False

            if (
                not isinstance(seen_move_ids, list)
                or not all(
                    isinstance(move_id, str) and move_id
                    for move_id in seen_move_ids
                )
            ):
                return False

            last_move = state.get("last_move")

            if last_move is not None:
                if (
                    not isinstance(last_move, (list, tuple))
                    or len(last_move) != 2
                    or any(
                        not isinstance(position, (list, tuple))
                        or len(position) != 2
                        or not all(
                            isinstance(value, int)
                            and not isinstance(value, bool)
                            for value in position
                        )
                        for position in last_move
                    )
                ):
                    return False

                last_move = (
                    tuple(last_move[0]),
                    tuple(last_move[1]),
                )

            self.game.board = deepcopy(board)
            self.game.turn = turn
            self.game.history = deepcopy(history)
            self.game.last_move = last_move
            self.game.result = state.get("result")

            self.game_id = game_id
            self.game_mode = state.get(
                "game_mode",
                self.game_mode
            )

            saved_room_id = state.get("room_id")
            if isinstance(saved_room_id, str):
                self.room_id = saved_room_id

            saved_password = state.get("room_password")
            if isinstance(saved_password, str):
                self.room_password = saved_password

            self.revision = revision
            self.seen_move_ids = set(seen_move_ids)
            self.saved_game_state = deepcopy(state)

            return True

        except (KeyError, TypeError, ValueError, IndexError):
            return False

    def save(self, local_side=None):
        state = self.export(local_side)

        if not self.state_store.save(state):
            return False

        self.saved_game_state = deepcopy(state)

        print(
            f"[GAME] Saved state: "
            f"mode={self.game_mode}, "
            f"revision={self.revision}, "
            f"game_id={self.game_id}"
        )

        return True

    def increment_revision(self):
        self.revision += 1
        return self.revision

    def add_move_id(self, move_id):
        if isinstance(move_id, str) and move_id:
            self.seen_move_ids.add(move_id)

    def has_seen_move(self, move_id):
        return move_id in self.seen_move_ids

    def reset(self, game_id):
        self.game_id = game_id
        self.revision = 0
        self.seen_move_ids.clear()
        self.saved_game_state = None
