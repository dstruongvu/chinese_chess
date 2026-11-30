
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from game.game_state_store import GameStateStore


class TestGameStateStore(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = GameStateStore(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_game(
        self,
        game_id,
        game_mode="multiplayer",
        revision=0
    ):
        return {
            "game_id": game_id,
            "game_mode": game_mode,
            "revision": revision,
            "board": [
                ["r", "n", "b"],
                ["", "", ""],
                ["R", "N", "B"]
            ],
            "turn": "red",
            "history": [],
            "status": "playing"
        }

    # --------------------------------------------------
    # SAVE TESTS
    # --------------------------------------------------

    def test_save_multiplayer_game(self):
        game = self.create_game("game-001")

        result = self.store.save(game)

        self.assertTrue(result)

        expected_path = (
            self.store.games_dir /
            "multiplayer_game-001.json"
        )

        self.assertTrue(expected_path.exists())

    def test_save_single_player_game(self):
        game = self.create_game(
            "game-002",
            game_mode="single"
        )

        result = self.store.save(game)

        self.assertTrue(result)

        expected_path = (
            self.store.games_dir /
            "single_game-002.json"
        )

        self.assertTrue(expected_path.exists())

    def test_save_with_explicit_game_id(self):
        game = self.create_game("game-003")

        self.store.save(
            game,
            game_id="game-003"
        )

        loaded = self.store.load("game-003")

        self.assertEqual(
            loaded["game_id"],
            "game-003"
        )

    def test_save_updates_existing_game(self):
        game = self.create_game(
            "game-004",
            revision=5
        )

        self.store.save(game)

        updated_game = self.create_game(
            "game-004",
            revision=10
        )

        self.store.save(updated_game)

        loaded = self.store.load("game-004")

        self.assertEqual(loaded["revision"], 10)

    def test_save_rejects_invalid_state(self):
        with self.assertRaises(TypeError):
            self.store.save("invalid state")

    def test_save_rejects_invalid_game_mode(self):
        game = self.create_game(
            "game-005",
            game_mode="unknown"
        )

        with self.assertRaises(ValueError):
            self.store.save(game)

    def test_save_rejects_mismatched_game_id(self):
        game = self.create_game("game-006")

        with self.assertRaises(ValueError):
            self.store.save(
                game,
                game_id="different-id"
            )

    # --------------------------------------------------
    # LOAD TESTS
    # --------------------------------------------------

    def test_load_multiplayer_game(self):
        game = self.create_game(
            "game-007",
            revision=15
        )

        self.store.save(game)

        loaded = self.store.load("game-007")

        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["revision"], 15)
        self.assertEqual(
            loaded["game_mode"],
            "multiplayer"
        )

    def test_load_single_player_game(self):
        game = self.create_game(
            "game-008",
            game_mode="single",
            revision=20
        )

        self.store.save(game)

        loaded = self.store.load("game-008")

        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["revision"], 20)
        self.assertEqual(
            loaded["game_mode"],
            "single"
        )

    def test_load_nonexistent_game(self):
        loaded = self.store.load("does-not-exist")

        self.assertIsNone(loaded)

    def test_load_preserves_game_state(self):
        game = self.create_game(
            "game-009",
            revision=25
        )

        self.store.save(game)

        loaded = self.store.load("game-009")

        self.assertEqual(
            loaded["board"],
            game["board"]
        )

        self.assertEqual(
            loaded["turn"],
            game["turn"]
        )

        self.assertEqual(
            loaded["history"],
            game["history"]
        )

    # --------------------------------------------------
    # LIST TESTS
    # --------------------------------------------------

    def test_list_games(self):
        self.store.save(
            self.create_game("game-010")
        )

        self.store.save(
            self.create_game(
                "game-011",
                game_mode="single"
            )
        )

        games = self.store.list_games()

        self.assertEqual(len(games), 2)

        game_ids = {
            game["game_id"]
            for game in games
        }

        self.assertEqual(
            game_ids,
            {"game-010", "game-011"}
        )

    def test_list_multiplayer_games(self):
        self.store.save(
            self.create_game("game-012")
        )

        self.store.save(
            self.create_game(
                "game-013",
                game_mode="single"
            )
        )

        games = self.store.list_games(
            game_mode="multiplayer"
        )

        self.assertEqual(len(games), 1)
        self.assertEqual(
            games[0]["game_id"],
            "game-012"
        )

    def test_list_single_player_games(self):
        self.store.save(
            self.create_game("game-014")
        )

        self.store.save(
            self.create_game(
                "game-015",
                game_mode="single"
            )
        )

        games = self.store.list_games(
            game_mode="single"
        )

        self.assertEqual(len(games), 1)
        self.assertEqual(
            games[0]["game_id"],
            "game-015"
        )

    def test_list_games_sorted_newest_first(self):
        self.store.save(
            self.create_game("game-016")
        )

        first_path = (
            self.store.games_dir /
            "multiplayer_game-016.json"
        )

        self.store.save(
            self.create_game("game-017")
        )

        second_path = (
            self.store.games_dir /
            "multiplayer_game-017.json"
        )

        # Set distinct modification times for a deterministic test.
        import os
        os.utime(first_path, (1000, 1000))
        os.utime(second_path, (2000, 2000))

        games = self.store.list_games()

        self.assertEqual(
            games[0]["game_id"],
            "game-017"
        )

        self.assertEqual(
            games[1]["game_id"],
            "game-016"
        )

    def test_list_games_does_not_read_json_files(self):
        self.store.save(
            self.create_game("game-018")
        )

        with patch.object(
            self.store,
            "_read_json",
            side_effect=AssertionError(
                "list_games must not read JSON files"
            )
        ):
            games = self.store.list_games()

        self.assertEqual(len(games), 1)

    def test_list_games_returns_metadata_only(self):
        self.store.save(
            self.create_game("game-019")
        )

        games = self.store.list_games()

        game = games[0]

        self.assertIn("game_id", game)
        self.assertIn("game_mode", game)
        self.assertIn("last_played", game)
        self.assertIn("file_path", game)

        self.assertNotIn("board", game)
        self.assertNotIn("history", game)
        self.assertNotIn("turn", game)

    def test_list_games_empty_directory(self):
        games = self.store.list_games()

        self.assertEqual(games, [])

    def test_list_games_rejects_invalid_mode(self):
        with self.assertRaises(ValueError):
            self.store.list_games(
                game_mode="unknown"
            )

    # --------------------------------------------------
    # DELETE TESTS
    # --------------------------------------------------

    def test_delete_multiplayer_game(self):
        self.store.save(
            self.create_game("game-020")
        )

        result = self.store.delete("game-020")

        self.assertTrue(result)
        self.assertIsNone(self.store.load("game-020"))

    def test_delete_single_player_game(self):
        self.store.save(
            self.create_game(
                "game-021",
                game_mode="single"
            )
        )

        result = self.store.delete("game-021")

        self.assertTrue(result)
        self.assertIsNone(self.store.load("game-021"))

    def test_delete_does_not_affect_other_games(self):
        self.store.save(
            self.create_game("game-022")
        )

        self.store.save(
            self.create_game(
                "game-023",
                game_mode="single"
            )
        )

        self.store.delete("game-022")

        self.assertIsNone(
            self.store.load("game-022")
        )

        self.assertIsNotNone(
            self.store.load("game-023")
        )

    def test_delete_nonexistent_game(self):
        result = self.store.delete("does-not-exist")

        self.assertFalse(result)

    # --------------------------------------------------
    # PERSISTENCE TESTS
    # --------------------------------------------------

    def test_games_survive_new_store_instance(self):
        game = self.create_game(
            "game-024",
            revision=30
        )

        self.store.save(game)

        another_store = GameStateStore(
            self.temp_dir.name
        )

        loaded = another_store.load("game-024")

        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["revision"], 30)

    # --------------------------------------------------
    # BACKWARD COMPATIBILITY TESTS
    # --------------------------------------------------

    def test_legacy_save_and_load(self):
        game = self.create_game("legacy-game")

        # Save without game ID uses legacy storage.
        self.store.save({
            "revision": 15,
            "board": game["board"]
        })

        loaded = self.store.load()

        self.assertEqual(loaded["revision"], 15)

        self.assertTrue(
            self.store.legacy_path.exists()
        )

    def test_legacy_delete(self):
        self.store.save({
            "revision": 15
        })

        result = self.store.delete()

        self.assertTrue(result)
        self.assertIsNone(self.store.load())


if __name__ == "__main__":
    unittest.main(verbosity=2)
