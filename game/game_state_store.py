
import json
from datetime import datetime, timezone
from pathlib import Path


class GameStateStore:
    """Handles persistent storage of multiple game snapshots."""

    GAMES_DIRECTORY = "saved_games"
    LEGACY_FILE_NAME = "multiplayer_game_state.json"

    VALID_GAME_MODES = ("single", "multiplayer")

    def __init__(self, user_data_dir):
        self.user_data_dir = Path(user_data_dir)

        self.games_dir = (
            self.user_data_dir / self.GAMES_DIRECTORY
        )

        self.legacy_path = (
            self.user_data_dir / self.LEGACY_FILE_NAME
        )

        self.games_dir.mkdir(parents=True, exist_ok=True)

    def _game_path(self, game_id, game_mode):
        """Build a filename using the game mode as its prefix."""

        if game_mode not in self.VALID_GAME_MODES:
            raise ValueError(
                f"Invalid game_mode: {game_mode}"
            )

        if not isinstance(game_id, str) or not game_id.strip():
            raise ValueError(
                "game_id must be a non-empty string"
            )

        if (
            game_id in (".", "..")
            or "/" in game_id
            or "\\" in game_id
        ):
            raise ValueError("Invalid game_id")

        filename = f"{game_mode}_{game_id}.json"

        return self.games_dir / filename

    def _write_json(self, path, state):
        """Write JSON safely using a temporary file."""

        path.parent.mkdir(parents=True, exist_ok=True)

        temp_path = path.with_suffix(
            path.suffix + ".tmp"
        )

        with temp_path.open("w", encoding="utf-8") as file:
            json.dump(
                state,
                file,
                indent=4,
                ensure_ascii=False
            )

        temp_path.replace(path)

    def _read_json(self, path):
        """Read a JSON file."""

        if not path.exists():
            return None

        try:
            with path.open("r", encoding="utf-8") as file:
                return json.load(file)

        except (OSError, json.JSONDecodeError) as error:
            print(
                f"[GAME STORE] Could not read {path}: {error}"
            )
            return None

    def save(self, state, game_id=None):
        """
        Save a game.

        Args:
            state: Game snapshot dictionary.
            game_id: Optional game ID. If omitted, use state['game_id'].

        The game mode is determined by state['game_mode'].

        If no game ID is available, use the legacy save file.
        """

        if not isinstance(state, dict):
            raise TypeError("state must be a dictionary")

        game_id = game_id or state.get("game_id")

        if not game_id:
            # Backward compatibility with the old single-save system.
            self._write_json(self.legacy_path, state)
            return True

        if state.get("game_id") not in (None, game_id):
            raise ValueError(
                "game_id does not match state['game_id']"
            )

        game_mode = state.get("game_mode", "multiplayer")

        if game_mode not in self.VALID_GAME_MODES:
            raise ValueError(
                f"Invalid game_mode: {game_mode}"
            )

        saved_state = dict(state)
        saved_state["game_id"] = game_id
        saved_state["game_mode"] = game_mode
        saved_state["last_played"] = (
            datetime.now(timezone.utc).isoformat()
        )

        path = self._game_path(game_id, game_mode)

        self._write_json(path, saved_state)

        return True

    def load(self, game_id=None):
        """
        Load a game.

        Args:
            game_id: Game ID to load.

        If game_id is omitted, load the legacy save file.

        For multi-game saves, the game mode is found from
        the filename prefix.
        """

        if game_id is None:
            return self._read_json(self.legacy_path)

        if not isinstance(game_id, str) or not game_id.strip():
            raise ValueError(
                "game_id must be a non-empty string"
            )

        if (
            game_id in (".", "..")
            or "/" in game_id
            or "\\" in game_id
        ):
            raise ValueError("Invalid game_id")

        for game_mode in self.VALID_GAME_MODES:
            path = self._game_path(game_id, game_mode)

            if path.exists():
                return self._read_json(path)

        return None

    def list_games(self, game_mode=None):
        """
        List saved games without reading their JSON contents.

        Args:
            game_mode: Optional 'single' or 'multiplayer' filter.

        Returns:
            List of game metadata, newest first.
        """

        if (
            game_mode is not None
            and game_mode not in self.VALID_GAME_MODES
        ):
            raise ValueError(
                f"Invalid game_mode: {game_mode}"
            )

        games = []

        if not self.games_dir.exists():
            return games

        for path in self.games_dir.glob("*.json"):
            filename = path.stem

            detected_mode = None
            game_id = None

            for mode in self.VALID_GAME_MODES:
                prefix = f"{mode}_"

                if filename.startswith(prefix):
                    detected_mode = mode
                    game_id = filename[len(prefix):]
                    break

            if detected_mode is None or not game_id:
                continue

            if (
                game_mode is not None
                and detected_mode != game_mode
            ):
                continue

            modified_time = path.stat().st_mtime

            last_played = datetime.fromtimestamp(
                modified_time,
                tz=timezone.utc
            ).isoformat()

            games.append({
                "game_id": game_id,
                "game_mode": detected_mode,
                "last_played": last_played,
                "file_path": str(path)
            })

        games.sort(
            key=lambda game: Path(
                game["file_path"]
            ).stat().st_mtime,
            reverse=True
        )

        return games

    def delete(self, game_id=None):
        """
        Delete a saved game.

        Args:
            game_id: Game ID to delete.

        If omitted, delete the legacy save file.
        """

        if game_id is None:
            path = self.legacy_path

            if not path.exists():
                return False

            try:
                path.unlink()
                return True

            except OSError as error:
                print(
                    f"[GAME STORE] Could not delete {path}: {error}"
                )
                return False

        for game_mode in self.VALID_GAME_MODES:
            path = self._game_path(game_id, game_mode)

            if path.exists():
                try:
                    path.unlink()
                    return True

                except OSError as error:
                    print(
                        f"[GAME STORE] Could not delete {path}: {error}"
                    )
                    return False

        return False
