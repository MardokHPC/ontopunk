"""Tests for Dung grounded semantics (Dung 1995)."""

from __future__ import annotations

import unittest

from ontopunk.core import gnosis_grounded


class GroundedSemanticsTests(unittest.TestCase):
    def test_no_attacks_all_in(self):
        labels = gnosis_grounded.grounded_labelling({"a", "b"}, [])
        self.assertEqual(labels, {"a": "in", "b": "in"})

    def test_single_attack(self):
        labels = gnosis_grounded.grounded_labelling({"a", "b"}, [("a", "b")])
        self.assertEqual(labels, {"a": "in", "b": "out"})

    def test_mutual_attack_both_undecided(self):
        labels = gnosis_grounded.grounded_labelling(
            {"a", "b"}, [("a", "b"), ("b", "a")]
        )
        self.assertEqual(labels, {"a": "undecided", "b": "undecided"})

    def test_three_cycle_all_undecided(self):
        labels = gnosis_grounded.grounded_labelling(
            {"a", "b", "c"}, [("a", "b"), ("b", "c"), ("c", "a")]
        )
        self.assertEqual(
            labels, {"a": "undecided", "b": "undecided", "c": "undecided"}
        )

    def test_reinstatement(self):
        labels = gnosis_grounded.grounded_labelling(
            {"a", "b", "c"}, [("a", "b"), ("b", "c")]
        )
        self.assertEqual(labels, {"a": "in", "b": "out", "c": "in"})

    def test_self_attack_undecided(self):
        labels = gnosis_grounded.grounded_labelling({"a"}, [("a", "a")])
        self.assertEqual(labels, {"a": "undecided"})

    def test_defence_needs_both_attackers_out(self):
        labels = gnosis_grounded.grounded_labelling(
            {"a", "b", "x", "y"},
            [("a", "b"), ("b", "x"), ("y", "y"), ("y", "x")],
        )
        self.assertEqual(labels["a"], "in")
        self.assertEqual(labels["b"], "out")
        self.assertEqual(labels["y"], "undecided")
        self.assertEqual(labels["x"], "undecided")

    def test_unknown_endpoint_rejected(self):
        with self.assertRaises(ValueError):
            gnosis_grounded.grounded_labelling({"a"}, [("a", "missing")])

    def test_extension_helper(self):
        self.assertEqual(
            gnosis_grounded.grounded_extension(
                {"a", "b", "c"}, [("a", "b"), ("b", "c")]
            ),
            {"a", "c"},
        )


if __name__ == "__main__":
    unittest.main()
