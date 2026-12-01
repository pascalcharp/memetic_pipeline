"""Tests de ``experiments/analysis/analyze_offspring_distances.py`` (étape 10i), sur des résultats construits à la main.

Tests écrits par Claude. Sans MiniZinc.
"""

import unittest

from experiments.analysis.analyze_offspring_distances import report, series_offspring
from experiments.drivers.run_experiment import ResultKeys
from src.observability.collectors import OffspringDistanceFields as F

PLACES: int = 9


def group(origin: str, operator: str, nearest_bin: float, count: int, feasible_after: int,
          nearest_before: float) -> dict:
    return {F.ORIGIN: origin, F.OPERATOR: operator, F.NEAREST_BIN: nearest_bin, F.COUNT: count,
            F.FEASIBLE_BEFORE: 0, F.FEASIBLE_AFTER: feasible_after, F.IMPROVED: count,
            F.NEAREST_BEFORE_SUM: nearest_before, F.FARTHEST_BEFORE_SUM: 2 * nearest_before,
            F.NEAREST_AFTER_SUM: 0.0, F.SEARCH_MOVE_SUM: nearest_before, F.SURVIVED: feasible_after // 2,
            F.PARENTS_DISTANCE_SUM: 3 * nearest_before if origin == "crossover" else 0.0,
            F.BALANCE_SUM: count / 4 if origin == "crossover" else 0.0,
            F.BALANCE_COUNT: count if origin == "crossover" else 0}


RUNS: list[dict] = [
    {ResultKeys.OFFSPRING_DISTANCES: [group("crossover", "X", 0.1, 4, 2, 0.5),
                                      group("mutation", "M", 0.0, 2, 2, 0.04)]},
    {ResultKeys.OFFSPRING_DISTANCES: [group("crossover", "X", 0.1, 2, 0, 0.3),
                                      group("crossover", "X", 0.3, 2, 0, 0.7)]},
    {},  # Résultat antérieur à l'étape 10i : pas de clé.
]


class TestSeriesOffspring(unittest.TestCase):

    def test_groups_of_all_seeds_are_summed_by_operator_and_by_bin(self) -> None:
        totals = series_offspring(RUNS)
        crossover = totals.by_operator[("crossover", "X")]
        self.assertEqual((crossover.count, crossover.feasible_after), (8, 2))
        self.assertAlmostEqual(crossover.nearest_before, 1.5, places=PLACES)
        self.assertEqual(totals.by_bin[("crossover", "X", 0.1)].count, 6)
        self.assertEqual(totals.by_bin[("crossover", "X", 0.3)].count, 2)

    def test_report_gives_means_and_the_repairability_curve(self) -> None:
        text = report("essai", series_offspring(RUNS))
        self.assertIn("## essai", text)
        self.assertIn("| crossover | X | 8 | 0.188 | 0.375 | 0.000 | 0.188 | 0.0% | 25.0% | 100.0% | 12.5% "
                      "| 0.562 | 0.250 |", text)
        self.assertIn("| mutation | M | 2 | 0.020 | 0.040 | 0.000 | 0.020 | 0.0% | 100.0% | 100.0% | 50.0% "
                      "| 0.000 | — |", text)
        self.assertIn("| crossover | X | 0.10 | 6 | 33.3% | 16.7% |", text)
        self.assertIn("| mutation | M | 0.00 | 2 | 100.0% | 50.0% |", text)

    def test_results_without_the_survival_fields_are_still_read(self) -> None:
        old = {key: value for key, value in group("crossover", "X", 0.1, 2, 1, 0.2).items()
               if key not in (F.SURVIVED, F.PARENTS_DISTANCE_SUM, F.BALANCE_SUM, F.BALANCE_COUNT)}
        totals = series_offspring([{ResultKeys.OFFSPRING_DISTANCES: [old]}])
        self.assertEqual(totals.by_operator[("crossover", "X")].survived, 0)
        self.assertIn("| — |", report("ancien", totals))


if __name__ == "__main__":
    unittest.main()
