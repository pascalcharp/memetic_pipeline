"""Tests de la comparaison à budget égal (étape 10k), sur des données construites.

Tests écrits par un agent de codage (Claude), relus par le membre responsable.
"""

import unittest

from experiments.analysis.compare_at_budget import (
    BudgetComparisonDefaults,
    BudgetComparisonError,
    feasible_input_share,
    paired_costs,
    parse_arguments,
    point_within_budget,
)
from experiments.analysis.analyze_bench3_base_prolongee import trajectory

METRIC = "deterministic_time"


def run_document(seed: int, population_minima: list[int], units_per_generation: float = 10.0,
                 rates: list[tuple[int, int]] | None = None) -> dict:
    """Une exécution : génération g de coût ``population_minima[g]``, ``units_per_generation`` unités par
    génération ; ``rates`` donne des paires (appels, faisables avant)."""
    return {
        "experiment": "serie",
        "settings": {"master_seed": seed},
        "solver_effort_by_generation": [
            {"calls": 1, "propagations": 100, "deterministic_time": units_per_generation, "solve_time_seconds": 1.0}
            for _ in population_minima
        ],
        "cost_statistics": [{"generation": g, "total_min": c} for g, c in enumerate(population_minima)],
        "feasibility_rates": [
            {"scope": "cumulative", "count": count, "feasible_before": feasible} for count, feasible in (rates or [])
        ] + [{"scope": "generation", "count": 1000, "feasible_before": 1000}],
    }


class TestPointWithinBudget(unittest.TestCase):
    """Dernière génération dont l'effort cumulé ne dépasse pas le budget."""

    def setUp(self) -> None:
        self.points = trajectory(run_document(0, [90, 60, 50, 40]))  # cumul : 10, 20, 30, 40

    def test_between_generations(self) -> None:
        self.assertEqual(point_within_budget(self.points, METRIC, 25).generation, 1)

    def test_exactly_on_a_generation(self) -> None:
        self.assertEqual(point_within_budget(self.points, METRIC, 30).best_cost, 50)

    def test_budget_beyond_the_run(self) -> None:
        self.assertEqual(point_within_budget(self.points, METRIC, 1000).generation, 3)

    def test_budget_before_generation_zero(self) -> None:
        with self.assertRaises(BudgetComparisonError):
            point_within_budget(self.points, METRIC, 5)


class TestPairedCosts(unittest.TestCase):
    """Coûts appariés par graine, victoires, test de Wilcoxon."""

    def test_lever_cheaper_per_generation_goes_further_in_the_same_budget(self) -> None:
        base = [run_document(0, [90, 60, 50, 40]), run_document(1, [80, 70, 60, 50])]
        lever = [run_document(0, [90, 60, 50, 40], units_per_generation=5.0),
                 run_document(1, [80, 70, 60, 50], units_per_generation=5.0)]
        pair = paired_costs(base, lever, METRIC, 20)
        self.assertEqual(pair.seeds, (0, 1))
        self.assertEqual(pair.base, (60, 70))
        self.assertEqual(pair.lever, (40, 50))
        self.assertEqual((pair.lever_wins(), pair.base_wins()), (2, 0))

    def test_wilcoxon_on_base_minus_lever(self) -> None:
        base = [run_document(s, [90, 50]) for s in range(6)]
        lever = [run_document(s, [90, 40 - s]) for s in range(6)]
        w_plus, p_value, nonzero = paired_costs(base, lever, METRIC, 20).wilcoxon()
        self.assertEqual((w_plus, nonzero), (21, 6))
        self.assertAlmostEqual(p_value, 2 / 64)

    def test_ties_count_as_neither(self) -> None:
        pair = paired_costs([run_document(0, [90, 50])], [run_document(0, [90, 50])], METRIC, 20)
        self.assertEqual((pair.lever_wins(), pair.base_wins()), (0, 0))

    def test_different_seeds_are_rejected(self) -> None:
        with self.assertRaises(BudgetComparisonError) as raised:
            paired_costs([run_document(0, [90])], [run_document(1, [90])], METRIC, 20)
        self.assertIn("[0]", str(raised.exception))

    def test_budget_before_generation_zero_names_the_seed(self) -> None:
        with self.assertRaises(BudgetComparisonError) as raised:
            paired_costs([run_document(7, [90])], [run_document(7, [90])], METRIC, 1)
        self.assertIn("7", str(raised.exception))


class TestFeasibleInputShare(unittest.TestCase):
    """Part des appels sur des entrées faisables : enregistrements cumulés seulement."""

    def test_share_over_all_origins(self) -> None:
        self.assertAlmostEqual(feasible_input_share(run_document(0, [1], rates=[(100, 30), (300, 90)])), 0.3)

    def test_no_calls(self) -> None:
        self.assertEqual(feasible_input_share(run_document(0, [1], rates=[])), 0.0)


class TestSeedCount(unittest.TestCase):
    """Option --seeds, pour les essais exploratoires à moins de 21 graines (ajoutée le 2026-12-01, écrite par Claude)."""

    def test_default_is_the_twenty_one_seeds_of_the_series(self) -> None:
        arguments = parse_arguments(["base", "levier"])
        self.assertEqual(arguments.seeds, BudgetComparisonDefaults.SEED_COUNT)
        self.assertEqual(BudgetComparisonDefaults.SEED_COUNT, 21)

    def test_smaller_count_is_accepted(self) -> None:
        self.assertEqual(parse_arguments(["base", "levier", "--seeds", "7"]).seeds, 7)


if __name__ == "__main__":
    unittest.main()
