import base64
import json
import unittest
from pathlib import Path
from tft_replay_review import board, combine, prepare
from tft_replay_review.__main__ import report


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(
            (Path(__file__).parents[1] / "examples/boards.json").read_text(
                encoding="utf-8"
            )
        )
        self.plans = prepare(self.data)

    def test_swap_preserves_items_and_enemy(self):
        def decode(p):
            return json.loads(
                base64.urlsafe_b64decode(p["url"].split("#b=")[1] + "===")
            )

        stage, teams = decode(self.plans[1])
        self.assertEqual(stage, 4)
        self.assertEqual(teams[0][0][1], ["Jinx19", 6, 2, "InfinityEdge"])
        self.assertEqual(teams[0][0][2], ["Lucian19", 0, 1])
        self.assertEqual(teams[1], decode(self.plans[0])[1][1])
        self.assertEqual(teams[1][0][0][1], 25)
        self.assertEqual(len(decode(self.plans[2])[1][0][0]), 4)

    def test_invalid_board(self):
        for change in [
            {"add": ["41 Kennen 1"]},
            {"replace": {"22": "42 Kennen 2"}},
            {"add": ["48 Ahri 2"]},
        ]:
            with self.assertRaises(ValueError):
                board(self.data[0], change)
        self.data[0]["variants"].reverse()
        with self.assertRaises(ValueError):
            prepare(self.data)

    def test_baseline(self):
        self.assertIn("Inconclusive", report(self.plans, ["W12 W14", "L15", "-"]))
        self.assertIn("Inconclusive", report(self.plans, ["-", "L15", "-"]))
        self.assertIn("win difference vs. baseline +1", report(self.plans, ["L18", "W20", "-"]))
        self.assertIn("trial counts differ", report(self.plans, ["L18", "W20 L18", "-"]))
        self.assertEqual(combine(self.plans, ["L18", "-", "-"])[0]["losses"], 1)

    def test_run_outcomes(self):
        trial = combine(self.plans, ["L18 W20", "-", "-"])[0]
        self.assertEqual(trial["runs"], [["loss", 18], ["win", 20]])

    def test_incomplete_and_invalid(self):
        for results in [
            ["W20"],
            ["W0", "-", "-"],
            ["", "-", "-"],
            ["timeout", "W14", "-"],
        ]:
            with self.assertRaises(ValueError):
                combine(self.plans, results)
