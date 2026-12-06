"""Tests de l'export de la convergence du témoin « GA seul » (étape 10i), sur des données construites.

Tests écrits par Claude.
"""

import json
import tempfile
import unittest
from pathlib import Path

from experiments.analysis.export_ga_seul_convergence import (
    ConvergenceConstants,
    ConvergenceError,
    crossovers_for,
    instance_table,
    load_runs,
    median_curve,
    sampled_generations,
)


def run_document(seed: int, minima: list[int], means: list[float]) -> dict:
    return {
        "settings": {"master_seed": seed},
        "cost_statistics": [{"generation": g, "total_min": low, "total_mean": mean}
                            for g, (low, mean) in enumerate(zip(minima, means))],
    }


class TestMedianCurve(unittest.TestCase):

    def test_median_over_runs_at_each_generation(self) -> None:
        runs = [run_document(0, [9, 5], [20, 10]), run_document(1, [7, 6], [30, 12]),
                run_document(2, [8, 4], [10, 11])]
        self.assertEqual(median_curve(runs, "total_min", "serie"), [8, 5])
        self.assertEqual(median_curve(runs, "total_mean", "serie"), [20, 11])

    def test_unequal_lengths_are_an_error_naming_the_series(self) -> None:
        runs = [run_document(0, [9, 5], [20, 10]), run_document(1, [7], [30])]
        with self.assertRaises(ConvergenceError) as context:
            median_curve(runs, "total_min", "bench9_serie")
        self.assertIn("bench9_serie", str(context.exception))


class TestSampling(unittest.TestCase):

    def test_every_step_and_the_last_generation(self) -> None:
        self.assertEqual(sampled_generations(12, step=5), [0, 5, 10, 11])

    def test_last_generation_not_repeated(self) -> None:
        self.assertEqual(sampled_generations(11, step=5), [0, 5, 10])

    def test_table_rows(self) -> None:
        rows = instance_table({"min_temporel": [10.0, 9.0, 8.0], "mean_temporel": [20.04, 19.0, 18.0]})
        self.assertEqual(rows[0], {"generation": 0, "min_temporel": 10.0, "mean_temporel": 20.0})
        self.assertEqual([row["generation"] for row in rows], [0, 2])


class TestCrossovers(unittest.TestCase):

    def test_clean_junction_only_where_its_series_exists(self) -> None:
        clean = ConvergenceConstants.CLEAN_JUNCTION
        self.assertNotIn(clean, crossovers_for(1))
        self.assertNotIn(clean, crossovers_for(2))
        for instance in (3, 4, 5):
            with self.subTest(instance=instance):
                self.assertEqual(crossovers_for(instance), ConvergenceConstants.CROSSOVERS + (clean,))


class TestLoadRuns(unittest.TestCase):

    def test_runs_sorted_by_seed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for seed in (1, 0):
                path = root / "jour" / f"serie_s{seed:02d}_1.json"
                path.parent.mkdir(exist_ok=True)
                path.write_text(json.dumps(run_document(seed, [1], [1.0])), encoding="utf-8")
            runs = load_runs("serie", root, seeds=(0, 1))
            self.assertEqual([run["settings"]["master_seed"] for run in runs], [0, 1])

    def test_missing_seed_is_an_error_naming_the_series(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ConvergenceError) as context:
                load_runs("bench9_serie", Path(directory), seeds=(0,))
            self.assertIn("bench9_serie", str(context.exception))


if __name__ == "__main__":
    unittest.main()
