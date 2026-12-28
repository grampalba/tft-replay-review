import sqlite3
import unittest

from tft_replay_review.metatft import (
    ItemKind,
    classify,
    lookup,
    parse_row,
    save,
    schema,
    select_rows,
)


def slot(key, frame=None):
    images = [{"src": key + ".png", "alt": key}]
    if frame:
        images.append({"src": f"t_item_frame_{frame}.png", "alt": ""})
    return images


def build(*slots, position=1):
    return parse_row(
        {
            "position": position,
            "slots": slots,
            "cells": ["", "A", "4.2", "−0.2", "10%", "1,234 20%"],
        }
    )


class EquipmentTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        schema(self.db)
        self.mixed = build(
            slot("one"), slot("two", "artifact"), slot("three", "radiant")
        )
        self.basic = build(slot("one"), slot("one"), slot("one"), position=2)

    def store(self, rows, patch="1.2"):
        save(self.db, patch, "Hero1", "Hero", "Ranked", rows)

    def test_frames_are_not_slots(self):
        self.store([self.mixed, self.basic])
        for kind in ItemKind:
            (row,) = lookup(self.db, "1.2", "Hero", kind)
            self.assertEqual(row["position"], 2 if kind == ItemKind.NORMAL else 1)
            self.assertEqual(row["games"], 1234)
        self.assertEqual(self.db.execute("pragma foreign_key_check").fetchall(), [])

    def test_check_and_foreign_key(self):
        self.store([self.basic])
        for kind in ("special", None):
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.execute("UPDATE items SET kind=?", (kind,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE builds SET item1='absent'")

    def test_refresh_is_atomic_and_patch_scoped(self):
        self.store([self.basic])
        changed = build(
            slot("one", "artifact"), slot("one", "artifact"), slot("one", "artifact")
        )
        with self.assertRaises(ValueError):
            self.store([self.mixed, changed])
        self.assertEqual(lookup(self.db, "1.2", "Hero1")[0]["position"], 2)
        self.store([changed], "1.3")
        self.store([self.basic])
        self.assertEqual(len(lookup(self.db, "1.2", "Hero", "normal")), 1)
        self.assertEqual(len(lookup(self.db, "1.3", "Hero", "artifact")), 1)

    def test_mixed_counts_toward_both_limits(self):
        self.assertEqual(
            select_rows([self.mixed, self.mixed, self.basic], 1),
            [self.mixed, self.basic],
        )

    def test_filename_fallback_and_bad_frames(self):
        self.assertEqual(classify("da_artifact_example.png", [])[1], ItemKind.ARTIFACT)
        self.assertEqual(classify("da_exampleradiant.png?v=1", [])[1], ItemKind.RADIANT)
        for frame in ["unknown", "artifact"]:
            with self.assertRaises(ValueError):
                classify("da_exampleradiant.png", [f"t_item_frame_{frame}.png"])
