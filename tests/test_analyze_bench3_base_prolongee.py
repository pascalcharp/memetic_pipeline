"""Tests de l'analyse « base prolongée » (étape 10k), sur des données construites.

Tests écrits par un agent de codage (Claude), relus par le membre responsable.
"""

import json
import tempfile
import unittest
from pathlib import Path

from experiments.analysis.analyze_bench3_base_prolongee import (
    ProlongedAnalysisError,
    base_matches,
    cost_text,
    effort_to_reach,
    last_improvement,
    load_series,
    point_at,
    summarize,
    trajectory,
    window_yield,
)

PROPAGATIONS = "propagations"
SOLVE_TIME = "solve_time_seconds"


def effort(calls: int, propagations: int, deterministic: float | None, solve_time: float) -> dict:
    return {"calls": calls, "propagations": propagations, "deterministic_time": deterministic,
            "solve_time_seconds": solve_time}


def run_document(seed: int, population_minima: list[int], experiment: str = "serie") -> dict:
    """Une exécution dont la génération g coûte ``population_minima[g]`` et dépense 10 appels, 100 propagations,
    1 unité déterministe et 2 s par génération."""
    return {
        "experiment": experiment,
        "settings": {"master_seed": seed},
        "best": {"cost": {"total": min(population_minima)}},
        "solver_effort_by_generation": [effort(10, 100, 1.0, 2.0) for _ in population_minima],
        "cost_statistics": [{"generation": g, "total_min": cost} for g, cost in enumerate(population_minima)],
    }


class TestTrajectory(unittest.TestCase):
    """Effort cumulé et meilleur coût courant."""

    def test_effort_is_cumulative_from_generation_zero(self) -> None:
        points = trajectory(run_document(0, [90, 80, 70]))
        self.assertEqual([p.effort[PROPAGATIONS] for p in points], [100, 200, 300])
        self.assertEqual(points[2].effort[SOLVE_TIME], 6.0)

    def test_best_cost_is_running_minimum(self) -> None:
        # Une hausse du minimum de la population (restart sans élite) ne remonte pas le meilleur coût.
        points = trajectory(run_document(0, [90, 50, 70, 40]))
        self.assertEqual([p.best_cost for p in points], [90, 50, 50, 40])

    def test_unreported_effort_counts_as_zero(self) -> None:
        document = run_document(0, [90, 80])
        document["solver_effort_by_generation"][0]["deterministic_time"] = None
        self.assertEqual(trajectory(document)[1].effort["deterministic_time"], 1.0)

    def test_cost_statistics_out_of_order_are_sorted(self) -> None:
        document = run_document(0, [90, 80, 70])
        document["cost_statistics"].reverse()
        self.assertEqual([p.generation for p in trajectory(document)], [0, 1, 2])

    def test_missing_per_generation_effort_is_reported(self) -> None:
        document = run_document(7, [90, 80])
        del document["solver_effort_by_generation"]
        with self.assertRaises(ProlongedAnalysisError) as raised:
            trajectory(document)
        self.assertIn("7", str(raised.exception))

    def test_length_mismatch_is_reported(self) -> None:
        document = run_document(3, [90, 80, 70])
        document["solver_effort_by_generation"].pop()
        with self.assertRaises(ProlongedAnalysisError):
            trajectory(document)


class TestLookups(unittest.TestCase):
    """Point d'une génération, dernière amélioration, effort pour un coût, rendement d'une tranche."""

    def setUp(self) -> None:
        self.points = trajectory(run_document(0, [90, 60, 60, 45, 45, 45]))

    def test_point_at(self) -> None:
        self.assertEqual(point_at(self.points, 3).best_cost, 45)

    def test_point_at_out_of_range(self) -> None:
        with self.assertRaises(ProlongedAnalysisError) as raised:
            point_at(self.points, 6)
        self.assertIn("6", str(raised.exception))

    def test_last_improvement(self) -> None:
        self.assertEqual(last_improvement(self.points), 3)

    def test_last_improvement_never_improves(self) -> None:
        self.assertEqual(last_improvement(trajectory(run_document(0, [50, 50, 50]))), 0)

    def test_last_improvement_on_last_generation(self) -> None:
        self.assertEqual(last_improvement(trajectory(run_document(0, [50, 50, 40]))), 2)

    def test_effort_to_reach(self) -> None:
        self.assertEqual(effort_to_reach(self.points, PROPAGATIONS, 60), 200)
        self.assertEqual(effort_to_reach(self.points, PROPAGATIONS, 50), 400)

    def test_effort_to_reach_exactly_at_generation_zero(self) -> None:
        self.assertEqual(effort_to_reach(self.points, PROPAGATIONS, 90), 100)

    def test_effort_to_reach_never(self) -> None:
        self.assertIsNone(effort_to_reach(self.points, PROPAGATIONS, 44))

    def test_window_yield(self) -> None:
        self.assertEqual(window_yield(self.points, 1, 5, PROPAGATIONS), (15, 400))

    def test_window_yield_without_improvement(self) -> None:
        self.assertEqual(window_yield(self.points, 3, 5, SOLVE_TIME), (0, 4.0))


class TestSummaries(unittest.TestCase):
    """Résumé d'une graine et comparaison avec la série de base."""

    def test_summarize(self) -> None:
        summary = summarize(run_document(4, [90, 60, 50, 40, 40]), base_generation=2)
        self.assertEqual((summary.seed, summary.cost_at_base, summary.cost_at_end, summary.last_improvement),
                         (4, 50, 40, 3))
        self.assertEqual(summary.effort_at_base[PROPAGATIONS], 300)
        self.assertEqual(summary.effort_at_end[PROPAGATIONS], 500)

    def test_summarize_run_shorter_than_base(self) -> None:
        with self.assertRaises(ProlongedAnalysisError):
            summarize(run_document(0, [90, 80]), base_generation=26)

    def test_base_matches(self) -> None:
        prolonged = [run_document(0, [90, 50, 40]), run_document(1, [90, 70, 30])]
        base = [run_document(0, [90, 50]), run_document(1, [90, 80])]
        self.assertEqual(base_matches(prolonged, base, base_generation=1), [(0, 50, 50), (1, 80, 70)])

    def test_base_matches_skips_seeds_absent_from_base(self) -> None:
        prolonged = [run_document(0, [90, 50]), run_document(5, [90, 50])]
        self.assertEqual(base_matches(prolonged, [run_document(0, [90, 50])], base_generation=1), [(0, 50, 50)])


class TestCostText(unittest.TestCase):
    """Les coûts pénalisés (violation de couverture) s'affichent « infaisable »."""

    def test_feasible_cost_is_printed(self) -> None:
        self.assertEqual(cost_text(38), "38")
        self.assertEqual(cost_text(30.5), "30.5")

    def test_cost_at_threshold_is_infeasible(self) -> None:
        self.assertEqual(cost_text(1_000_000), "infaisable")
        self.assertEqual(cost_text(20_000_078), "infaisable")

    def test_cost_just_below_threshold_is_printed(self) -> None:
        self.assertEqual(cost_text(999_999), "999999")


class TestLoadSeries(unittest.TestCase):
    """Lecture d'une série : une exécution par graine, dans tous les sous-répertoires."""

    def write(self, root: Path, name: str, document: dict) -> None:
        root.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(json.dumps(document), encoding="utf-8")

    def test_loads_and_sorts_by_seed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write(root / "2026-11-28", "serie_s01_120000.json", run_document(1, [5]))
            self.write(root / "2026-11-29", "serie_s00_120000.json", run_document(0, [5]))
            self.write(root / "2026-11-28", "autre_s00_120000.json", run_document(0, [5]))
            runs = load_series("serie", root, seeds=(0, 1))
        self.assertEqual([run["settings"]["master_seed"] for run in runs], [0, 1])

    def test_missing_seed_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write(root, "serie_s00_120000.json", run_document(0, [5]))
            with self.assertRaises(ProlongedAnalysisError) as raised:
                load_series("serie", root, seeds=(0, 1))
        self.assertIn("serie", str(raised.exception))

    def test_duplicate_seed_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write(root, "serie_s00_120000.json", run_document(0, [5]))
            self.write(root, "serie_s00_130000.json", run_document(0, [5]))
            with self.assertRaises(ProlongedAnalysisError):
                load_series("serie", root, seeds=(0,))


if __name__ == "__main__":
    unittest.main()
