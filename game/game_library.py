import json
import uuid
from datetime import datetime, timezone
from pathlib import Path


class GameLibrary:
    FILE_NAME = "games.json"

    def __init__(self, user_data_dir):
        self.root_dir = Path(user_data_dir) / "saved_games"
        self.library_path = self.root_dir / self.FILE_NAME

        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _now(self):
        return datetime.now(timezone.utc).isoformat()

    def _load_catalog(self):
        try:
            if not self.library_path.exists():
                return []

            with self.library_path.open(
                "r",
                encoding="utf-8"
            ) as file:
                games = json.load(file)

            if not isinstance(games, list):
                return []

            return games

        except (OSError, json.JSONDecodeError) as error:
            print(f"[LIBRARY] Could not load catalog: {error}")
            return []

    def _save_catalog(self, games):
        try:
            self.root_dir.mkdir(
                parents=True,
                exist_ok=True
            )

            temp_path = self.library_path.with_suffix(".tmp")

            with temp_path.open(
                "w",
                encoding="utf-8"
            ) as file:
                json.dump(
                    games,
                    file,
                    indent=2,
                    ensure_ascii=False
                )

            temp_path.replace(self.library_path)
            return True

        except (OSError, TypeError, ValueError) as error:
            print(f"[LIBRARY] Could not save catalog: {error}")
            return False

    def list_games(self):
        games = self._load_catalog()

        return sorted(
            games,
            key=lambda game: game.get("last_played", ""),
            reverse=True
        )

    def create_game(
        self,
        mode="single",
        room_id=None,
        local_side=None
    ):
        game_id = str(uuid.uuid4())
        now = self._now()

        game = {
            "game_id": game_id,
            "mode": mode,
            "room_id": room_id,
            "local_side": local_side,
            "created_at": now,
            "last_played": now,
            "revision": 0,
            "turn": "red",
            "status": "playing"
        }

        games = self._load_catalog()
        games.append(game)

        if not self._save_catalog(games):
            return None

        print(f"[LIBRARY] Created game: {game_id}")
        return game

    def get_game(self, game_id):
        for game in self._load_catalog():
            if game.get("game_id") == game_id:
                return game

        return None

    def update_game(self, game_id, **updates):
        games = self._load_catalog()

        for game in games:
            if game.get("game_id") == game_id:
                game.update(updates)
                game["last_played"] = self._now()

                return self._save_catalog(games)

        print(f"[LIBRARY] Game not found: {game_id}")
        return False

    def delete_game(self, game_id):
        games = self._load_catalog()

        target = None

        for game in games:
            if game.get("game_id") == game_id:
                target = game
                break

        if target is None:
            print(f"[LIBRARY] Game not found: {game_id}")
            return False

        save_path = self.get_game_save_path(game_id)

        try:
            if save_path.exists():
                save_path.unlink()

        except OSError as error:
            print(f"[LIBRARY] Could not delete save file: {error}")
            return False

        games = [
            game for game in games
            if game.get("game_id") != game_id
        ]

        if not self._save_catalog(games):
            return False

        print(f"[LIBRARY] Deleted game: {game_id}")
        return True

    def get_game_save_path(self, game_id):
        return self.root_dir / f"game_{game_id}.json"