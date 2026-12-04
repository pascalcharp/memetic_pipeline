"""Tests de l'analyse du résultat principal (étape 10i), sur des données construites.

Tests écrits par un agent de codage (Claude), relus par le membre responsable.
"""

import json
import tempfile
import unittest
from pathlib import Path

from experiments.analysis.analyze_resultats_principaux import (
    InstanceSpec,
    MainResultsError,
    WitnessReach,
    analyze_instance,
    load_witness,
    memetic_summary,
    witness_median,
    witness_reach,
    witness_text,
)


def run_document(seed: int, population_minima: list[int], experiment: str = "serie") -> dict:
    """Une exécution du mémétique dont la génération g coûte ``population_minima[g]`` et dépense 1 unité de temps
    déterministe."""
    effort = {"calls": 10, "propagations": 100, "deterministic_time": 1.0, "solve_time_seconds": 2.0}
    return {
        "experiment": experiment,
        "settings": {"master_seed": seed},
        "solver_effort_by_generation": [dict(effort) for _ in population_minima],
        "cost_statistics": [{"generation": g, "total_min": cost} for g, cost in enumerate(population_minima)],
    }


def witness_document(instance: str, seed: int, palier: float, cost: int, model: str = "reference",
                     threads: int = 1) -> dict:
    return {"instance": instance, "model": model, "threads": threads, "seed": seed,
            "deterministic_time_units": palier, "best_objective": cost}


def write(root: Path, name: str, document: dict) -> None:
    (root / name).write_text(json.dumps(document), encoding="utf-8")


class TestMemeticSummary(unittest.TestCase):
    """Meilleur coût toutes graines confondues et effort de première atteinte."""

    def test_best_cost_and_effort_of_seeds_reaching_it(self) -> None:
        runs = [run_document(0, [50, 40, 30]), run_document(1, [50, 30, 30, 30]), run_document(2, [50, 45])]
        best, efforts = memetic_summary(runs)
        self.assertEqual(best, 30)
        # Graine 0 : génération 2 (3 unités) ; graine 1 : génération 1 (2 unités) ; graine 2 ne l'atteint pas.
        self.assertEqual(efforts, (3.0, 2.0))

    def test_initial_population_counts(self) -> None:
        _, efforts = memetic_summary([run_document(0, [10, 10])])
        self.assertEqual(efforts, (1.0,))


class TestWitnessReach(unittest.TestCase):
    """Encadrement de l'effort du témoin par paliers."""

    PALIERS = {1.0: 100, 2.0: 60, 5.0: 40, 10.0: 40}

    def test_first_palier_reaching_target(self) -> None:
        self.assertEqual(witness_reach("b", 0, self.PALIERS, 50), WitnessReach(0, 2.0, 5.0, 40))

    def test_reached_at_first_palier_has_zero_lower_bound(self) -> None:
        self.assertEqual(witness_reach("b", 0, self.PALIERS, 100), WitnessReach(0, 0.0, 1.0, 100))

    def test_target_equal_to_cost_counts_as_reached(self) -> None:
        self.assertEqual(witness_reach("b", 0, self.PALIERS, 40).upper, 5.0)

    def test_not_reached(self) -> None:
        self.assertEqual(witness_reach("b", 3, self.PALIERS, 39), WitnessReach(3, 10.0, None, 40))

    def test_unsorted_paliers_are_sorted(self) -> None:
        self.assertEqual(witness_reach("b", 0, {5.0: 40, 1.0: 100, 2.0: 60}, 60).upper, 2.0)

    def test_rising_cost_is_an_error_naming_instance_and_seed(self) -> None:
        with self.assertRaises(MainResultsError) as context:
            witness_reach("bench_9", 7, {1.0: 50, 2.0: 60}, 10)
        self.assertIn("bench_9", str(context.exception))
        self.assertIn("7", str(context.exception))


class TestWitnessMedian(unittest.TestCase):
    """Médiane des paliers, les graines qui n'atteignent pas comptant pour l'infini."""

    def test_all_reached(self) -> None:
        reaches = [WitnessReach(0, 1, 2, 5), WitnessReach(1, 5, 10, 5), WitnessReach(2, 10, 20, 5)]
        self.assertEqual(witness_median(reaches), 10)

    def test_minority_not_reached(self) -> None:
        reaches = [WitnessReach(0, 1, 2, 5), WitnessReach(1, 5, 10, 5), WitnessReach(2, 400, None, 9)]
        self.assertEqual(witness_median(reaches), 10)

    def test_majority_not_reached(self) -> None:
        reaches = [WitnessReach(0, 1, 2, 5), WitnessReach(1, 400, None, 9), WitnessReach(2, 400, None, 9)]
        self.assertIsNone(witness_median(reaches))

    def test_text(self) -> None:
        text = witness_text([WitnessReach(0, 2.0, 5.0, 40), WitnessReach(1, 400.0, None, 272)])
        self.assertEqual(text, "(2 ; 5] ; > 400 (272)")


class TestLoadWitness(unittest.TestCase):
    """Lecture des résultats du témoin."""

    def test_filters_instance_model_and_threads(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, "b1_monothread_dt0001_s00_1.json", witness_document("bench_1", 0, 1.0, 100))
            write(root, "b1_monothread_dt0002_s00_1.json", witness_document("bench_1", 0, 2.0, 94))
            write(root, "b2_monothread_dt0001_s00_1.json", witness_document("bench_2", 0, 1.0, 50))
            write(root, "b1_monothread_dt0005_s00_1.json", witness_document("bench_1", 0, 5.0, 94, model="relaxed"))
            write(root, "b1_monothread_dt0010_s00_1.json", witness_document("bench_1", 0, 10.0, 94, threads=8))
            self.assertEqual(load_witness("bench_1", root), {0: {1.0: 100, 2.0: 94}})

    def test_missing_witness_is_an_error_naming_instance(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(MainResultsError) as context:
                load_witness("bench_7", Path(directory))
            self.assertIn("bench_7", str(context.exception))

    def test_duplicate_palier_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, "b1_monothread_dt0001_s00_1.json", witness_document("bench_1", 0, 1.0, 100))
            write(root, "b1_monothread_dt0001_s00_2.json", witness_document("bench_1", 0, 1.0, 100))
            with self.assertRaises(MainResultsError) as context:
                load_witness("bench_1", root)
            self.assertIn("1.0", str(context.exception))


class TestAnalyzeInstance(unittest.TestCase):
    """Une ligne complète du tableau."""

    def test_row(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, "serie_s00_1.json", run_document(0, [50, 30], experiment="serie"))
            write(root, "serie_s01_1.json", run_document(1, [50, 40, 35], experiment="serie"))
            for palier, cost in ((1.0, 60), (2.0, 30)):
                write(root, f"b_monothread_dt{int(palier):04d}_s00_1.json", witness_document("bench_x", 0, palier, cost))
            result = analyze_instance(InstanceSpec("bench_x", "serie", (0, 1), 30), root)
            self.assertEqual(result.best_cost, 30)
            self.assertTrue(result.is_optimal)
            self.assertEqual((result.seeds_reaching, result.seed_count), (1, 2))
            self.assertEqual(result.memetic_efforts, (2.0,))
            self.assertEqual(result.witness, (WitnessReach(0, 1.0, 2.0, 30),))


if __name__ == "__main__":
    unittest.main()
