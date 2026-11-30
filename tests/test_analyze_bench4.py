"""Tests des analyses experimentales de bench_4."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from experiments.analysis import analyze_bench4 as analysis
from experiments.analysis.analyze_bench4_effort import (
    best_at,
    trajectory,
)


def make_result(
    group: str = "economique",
    seed: int = 0,
) -> dict:
    """Construit un resultat synthetique."""
    return {
        "experiment": f"bench4_{group}_s{seed:02d}",
        "instance": "bench_4",
        "settings": {"master_seed": seed},
        "generations": 26,
        "git_dirty": False,
        "best": {
            "cost": {
                "total": 42,
                "is_feasible": True,
                "quasi_hard_cells": 0,
            }
        },
    }


def make_trajectory() -> dict:
    """Construit une execution de trois generations."""
    return {
        "generations": 2,
        "solver_effort_by_generation": [
            {
                "generation": 0,
                "calls": 0,
                "deterministic_time": None,
                "propagations": None,
            },
            {
                "generation": 1,
                "calls": 2,
                "deterministic_time": 5.0,
                "propagations": 100,
            },
            {
                "generation": 2,
                "calls": 2,
                "deterministic_time": 3.0,
                "propagations": 60,
            },
        ],
        "cost_statistics": [
            {"generation": 0, "total_min": 100},
            {"generation": 1, "total_min": 40},
            {"generation": 2, "total_min": 50},
        ],
        "solver_effort": {
            "deterministic_time": 8.0,
            "propagations": 160,
        },
    }


class TestBench4Results(unittest.TestCase):
    """Tests de lecture et de validation des resultats."""

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

        patcher = patch.object(analysis, "RESULTS", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

        patcher = patch.object(analysis, "SEEDS", (0, 1))
        patcher.start()
        self.addCleanup(patcher.stop)

        for group in analysis.GROUPS:
            for seed in analysis.SEEDS:
                name = group

                if group == "economique" and seed == 0:
                    name = "calibration"

                self.write_result(make_result(name, seed))

    def write_result(
        self,
        run: dict,
        suffix: str = "test",
    ) -> Path:
        """Enregistre un resultat dans le dossier temporaire."""
        path = self.root / f"{run['experiment']}_{suffix}.json"
        path.write_text(json.dumps(run), encoding="utf-8")
        return path

    def test_load_complete_series(self) -> None:
        groups = analysis.load_results()

        self.assertEqual(set(groups), set(analysis.GROUPS))
        self.assertEqual(sum(map(len, groups.values())), 12)

        for runs in groups.values():
            self.assertEqual(set(runs), {0, 1})

    def test_calibration_mapping(self) -> None:
        groups = analysis.load_results()

        self.assertEqual(
            groups["economique"][0]["experiment"],
            "bench4_calibration_s00",
        )

    def test_duplicate_seed(self) -> None:
        self.write_result(make_result("economique", 1), "duplicate")

        with self.assertRaisesRegex(ValueError, "Doublon"):
            analysis.load_results()

    def test_missing_seed(self) -> None:
        path = self.root / "bench4_candidate_s01_test.json"
        path.unlink()

        with self.assertRaisesRegex(ValueError, "Graines invalides"):
            analysis.load_results()

    def test_wrong_instance(self) -> None:
        run = make_result("candidate", 1)
        run["instance"] = "bench_3"
        self.write_result(run)

        with self.assertRaisesRegex(ValueError, "Instance invalide"):
            analysis.load_results()

    def test_wrong_generations(self) -> None:
        run = make_result("candidate", 1)
        run["generations"] = 25
        self.write_result(run)

        with self.assertRaisesRegex(ValueError, "Generations invalides"):
            analysis.load_results()

    def test_dirty_code(self) -> None:
        run = make_result("candidate", 1)
        run["git_dirty"] = True
        self.write_result(run)

        with self.assertRaisesRegex(ValueError, "Code non propre"):
            analysis.load_results()


class TestBench4Costs(unittest.TestCase):
    """Tests des indicateurs de qualite."""

    def test_final_cost(self) -> None:
        self.assertEqual(analysis.cost(make_result()), 42)

    def test_clean_solution(self) -> None:
        self.assertTrue(analysis.clean(make_result()))

    def test_infeasible_solution(self) -> None:
        run = make_result()
        run["best"]["cost"]["is_feasible"] = False

        self.assertFalse(analysis.clean(run))

    def test_quasi_hard_violation(self) -> None:
        run = make_result()
        run["best"]["cost"]["quasi_hard_cells"] = 1

        self.assertFalse(analysis.clean(run))

    def test_empty_statistics(self) -> None:
        output = io.StringIO()

        with redirect_stdout(output):
            analysis.describe([])

        self.assertIn("Aucune observation", output.getvalue())


class TestBench4Effort(unittest.TestCase):
    """Tests des trajectoires et des budgets communs."""

    def test_cumulative_deterministic_time(self) -> None:
        self.assertEqual(
            trajectory(make_trajectory(), "deterministic_time"),
            [
                (0, 0.0, 100),
                (1, 5.0, 40),
                (2, 8.0, 40),
            ],
        )

    def test_cumulative_propagations(self) -> None:
        self.assertEqual(
            trajectory(make_trajectory(), "propagations"),
            [
                (0, 0.0, 100),
                (1, 100.0, 40),
                (2, 160.0, 40),
            ],
        )

    def test_best_cost_is_monotonic(self) -> None:
        points = trajectory(make_trajectory(), "deterministic_time")

        self.assertEqual([point[2] for point in points], [100, 40, 40])

    def test_exact_budget(self) -> None:
        points = trajectory(make_trajectory(), "deterministic_time")

        self.assertEqual(best_at(points, 5.0), (1, 40))

    def test_between_generations(self) -> None:
        points = trajectory(make_trajectory(), "deterministic_time")

        self.assertEqual(best_at(points, 6.0), (1, 40))

    def test_zero_budget(self) -> None:
        points = trajectory(make_trajectory(), "deterministic_time")

        self.assertEqual(best_at(points, 0.0), (0, 100))

    def test_initial_generation_unavailable(self) -> None:
        points = [(0, 10.0, 100), (1, 15.0, 40)]

        self.assertIsNone(best_at(points, 5.0))

    def test_missing_effort_with_calls(self) -> None:
        run = make_trajectory()
        run["solver_effort_by_generation"][1]["deterministic_time"] = None

        with self.assertRaisesRegex(ValueError, "Effort invalide"):
            trajectory(run, "deterministic_time")

    def test_negative_effort(self) -> None:
        run = make_trajectory()
        run["solver_effort_by_generation"][1]["deterministic_time"] = -1

        with self.assertRaisesRegex(ValueError, "Effort invalide"):
            trajectory(run, "deterministic_time")

    def test_nonfinite_effort(self) -> None:
        run = make_trajectory()
        run["solver_effort_by_generation"][1]["deterministic_time"] = float("nan")

        with self.assertRaisesRegex(ValueError, "Effort invalide"):
            trajectory(run, "deterministic_time")

    def test_missing_generation(self) -> None:
        run = make_trajectory()
        run["cost_statistics"].pop()

        with self.assertRaisesRegex(ValueError, "Trajectoire incomplete"):
            trajectory(run, "deterministic_time")

    def test_duplicate_effort(self) -> None:
        run = make_trajectory()
        run["solver_effort_by_generation"].append(
            run["solver_effort_by_generation"][1].copy()
        )

        with self.assertRaisesRegex(ValueError, "Efforts dupliques"):
            trajectory(run, "deterministic_time")

    def test_duplicate_cost(self) -> None:
        run = make_trajectory()
        run["cost_statistics"].append(
            run["cost_statistics"][1].copy()
        )

        with self.assertRaisesRegex(ValueError, "Couts dupliques"):
            trajectory(run, "deterministic_time")

    def test_inconsistent_total(self) -> None:
        run = make_trajectory()
        run["solver_effort"]["deterministic_time"] = 99.0

        with self.assertRaisesRegex(ValueError, "Effort cumule incoherent"):
            trajectory(run, "deterministic_time")


class TestTerminalEffort(unittest.TestCase):
    """Tests des anomalies historiques de restart terminal."""

    def test_expected_terminal_effort(self) -> None:
        run = make_trajectory()
        run["solver_effort"]["deterministic_time"] = 10.0

        points = trajectory(
            run, "deterministic_time",
            expected_terminal_effort=2.0,
        )

        self.assertEqual(points[-1], (2, 8.0, 40))

    def test_unexpected_terminal_effort(self) -> None:
        run = make_trajectory()
        run["solver_effort"]["deterministic_time"] = 10.0

        with self.assertRaisesRegex(ValueError, "Effort cumule incoherent"):
            trajectory(
                run, "deterministic_time",
                expected_terminal_effort=1.0,
            )

    def test_negative_terminal_effort(self) -> None:
        with self.assertRaisesRegex(ValueError, "Effort invalide"):
            trajectory(
                make_trajectory(), "deterministic_time",
                expected_terminal_effort=-1.0,
            )

    def test_nonfinite_terminal_effort(self) -> None:
        with self.assertRaisesRegex(ValueError, "Effort invalide"):
            trajectory(
                make_trajectory(), "deterministic_time",
                expected_terminal_effort=float("nan"),
            )


class TestExtendedEconomicalResults(unittest.TestCase):
    """Tests du chargement de la campagne prolongee."""

    def setUp(self) -> None:
        from experiments.analysis.analyze_bench4_effort import (
            ExtendedEconomicalStudy,
        )

        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

        for name, value in (
            ("RESULTS", self.root),
            ("SEEDS", (0, 1)),
        ):
            patcher = patch.object(
                ExtendedEconomicalStudy, name, value
            )
            patcher.start()
            self.addCleanup(patcher.stop)

        for seed in (0, 1):
            run = make_result("economique_effort", seed)
            run["generations"] = 350
            run["git_commit"] = "inconnu"
            run["git_dirty"] = None
            run["solver_effort"] = {
                "deterministic_time": 3005.0
            }
            self.write_result(run)

    def write_result(self, run: dict, suffix: str = "test") -> None:
        path = self.root / f"{run['experiment']}_{suffix}.json"
        path.write_text(json.dumps(run), encoding="utf-8")

    def update_result(self, **changes) -> None:
        path = self.root / "bench4_economique_effort_s00_test.json"
        run = json.loads(path.read_text(encoding="utf-8"))
        run.update(changes)
        path.write_text(json.dumps(run), encoding="utf-8")

    def test_complete_series(self) -> None:
        from experiments.analysis.analyze_bench4_effort import (
            load_extended_economical,
        )

        runs = load_extended_economical()
        self.assertEqual(set(runs), {0, 1})
        self.assertEqual(runs[0]["generations"], 350)
        self.assertIsNone(runs[0]["git_dirty"])

    def test_missing_seed(self) -> None:
        from experiments.analysis.analyze_bench4_effort import (
            load_extended_economical,
        )

        path = self.root / "bench4_economique_effort_s01_test.json"
        path.unlink()

        with self.assertRaisesRegex(ValueError, "Graines invalides"):
            load_extended_economical()

    def test_duplicate_seed(self) -> None:
        from experiments.analysis.analyze_bench4_effort import (
            load_extended_economical,
        )

        run = load_extended_economical()[0]
        self.write_result(run, "duplicate")

        with self.assertRaisesRegex(ValueError, "Doublon"):
            load_extended_economical()

    def test_wrong_instance(self) -> None:
        from experiments.analysis.analyze_bench4_effort import (
            load_extended_economical,
        )

        self.update_result(instance="bench_3")

        with self.assertRaisesRegex(ValueError, "Instance invalide"):
            load_extended_economical()

    def test_dirty_code(self) -> None:
        from experiments.analysis.analyze_bench4_effort import (
            load_extended_economical,
        )

        self.update_result(git_dirty=True)

        with self.assertRaisesRegex(ValueError, "Code non propre"):
            load_extended_economical()

    def test_budget_not_reached(self) -> None:
        from experiments.analysis.analyze_bench4_effort import (
            load_extended_economical,
        )

        self.update_result(
            solver_effort={"deterministic_time": 2999.0}
        )

        with self.assertRaisesRegex(ValueError, "Budget non atteint"):
            load_extended_economical()


class TestExtendedHolm(unittest.TestCase):
    """Tests de la correction de Holm aux budgets communs."""

    def test_holm_adjustment(self) -> None:
        from experiments.analysis.analyze_bench4_effort import holm_adjustment

        result = holm_adjustment({
            250: 0.01,
            500: 0.03,
            1000: 0.031,
            1500: 0.9,
        })

        self.assertAlmostEqual(result[250], 0.04)
        self.assertAlmostEqual(result[500], 0.09)
        self.assertAlmostEqual(result[1000], 0.09)
        self.assertAlmostEqual(result[1500], 0.9)

    def test_empty_family(self) -> None:
        from experiments.analysis.analyze_bench4_effort import holm_adjustment

        self.assertEqual(holm_adjustment({}), {})

    def test_probability_capped_at_one(self) -> None:
        from experiments.analysis.analyze_bench4_effort import holm_adjustment

        self.assertEqual(
            holm_adjustment({250: 0.8, 500: 0.9}),
            {250: 1.0, 500: 1.0},
        )


class TestBench4Statistics(unittest.TestCase):
    """Tests des comparaisons appariees."""

    def test_holm_correction(self) -> None:
        groups = {
            group: {
                seed: make_result(group, seed)
                for seed in range(21)
            }
            for group in analysis.GROUPS
        }

        probabilities = [0.01, 0.03, 0.031, 0.2, 0.4, 0.9]

        responses = [
            (0.0, probability, 21)
            for probability in probabilities
            for _ in range(2)
        ]

        output = io.StringIO()

        with patch.object(
            analysis,
            "wilcoxon_signed_rank",
            side_effect=responses,
        ):
            with redirect_stdout(output):
                analysis.analyze_pairs(groups)

        result = output.getvalue()

        self.assertIn("p=0.01, p_holm=0.06", result)
        self.assertIn("p=0.03, p_holm=0.15", result)
        self.assertIn("p=0.031, p_holm=0.15", result)
        self.assertIn("p=0.9, p_holm=0.9", result)




class TestFeasibleAt(unittest.TestCase):
    """Tests de la faisabilite aux budgets communs."""

    def setUp(self) -> None:
        self.run = {
            "cost_statistics": [
                {"generation": 0, "feasible_count": 0},
                {"generation": 1, "feasible_count": 1},
                {"generation": 2, "feasible_count": 0},
            ]
        }

    def test_before_first_feasible_solution(self) -> None:
        from experiments.analysis.analyze_bench4_effort import feasible_at
        self.assertFalse(feasible_at(self.run, 0))

    def test_first_feasible_solution(self) -> None:
        from experiments.analysis.analyze_bench4_effort import feasible_at
        self.assertTrue(feasible_at(self.run, 1))

    def test_feasibility_preserved_in_history(self) -> None:
        from experiments.analysis.analyze_bench4_effort import feasible_at
        self.assertTrue(feasible_at(self.run, 2))


if __name__ == "__main__":
    unittest.main()
