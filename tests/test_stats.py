"""Test uji statistik dengan data buatan."""

import unittest

from evaluation.compare_runs import randomization_test
from evaluation.stats_report import holm


def runs(gold, *seeds):
    return {s: {"rows": [{"claim_id": str(i), "gold": g, "label": p} for i, (g, p) in enumerate(zip(gold, preds))]}
            for s, preds in enumerate(seeds, 1)}


class StatsTest(unittest.TestCase):
    gold = ["SUPPORTED", "REFUTED", "NOT_ENOUGH_EVIDENCE"] * 20

    def test_identical_systems_are_not_different(self):
        same = runs(self.gold, self.gold)
        difference, p = randomization_test(same, same, rounds=200)
        self.assertEqual(difference, 0)
        self.assertEqual(p, 1.0)

    def test_clearly_better_system_has_small_p(self):
        wrong = ["REFUTED"] * len(self.gold)
        difference, p = randomization_test(runs(self.gold, wrong), runs(self.gold, self.gold), rounds=500)
        self.assertGreater(difference, 0.5)
        self.assertLess(p, 0.01)

    def test_holm(self):
        # contoh: p = 0,01; 0,04; 0,03 -> 0,03; 0,06; 0,06
        self.assertEqual([round(p, 3) for p in holm([0.01, 0.04, 0.03])], [0.03, 0.06, 0.06])
        self.assertEqual(holm([0.5, 0.9]), [1.0, 1.0])


if __name__ == "__main__":
    unittest.main()
