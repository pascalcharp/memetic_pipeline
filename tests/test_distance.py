"""Tests de la distance entre horaires et de l'algorithme hongrois (src/model/distance.py) — étape 10i.

Tests écrits par Claude. Sans MiniZinc. L'algorithme hongrois est comparé à la force brute (toutes les permutations)
sur des matrices aléatoires de petite taille.
"""

import itertools
import random
import unittest

import numpy as np

from src.model.distance import (
    DistanceError,
    employee_mismatches,
    grid_distance,
    min_cost_assignment,
    nearest_and_farthest,
    schedule_distance,
)
from src.model.horaire import Horaire
from tests.test_catalog import FEASIBLE_BENCH_3

SEED: int = 2026
RANDOM_MATRICES: int = 300
MAX_BRUTE_FORCE_SIZE: int = 6
MAX_COST: int = 20
PERIODS: int = 48
PLACES: int = 9


def brute_force_cost(costs: np.ndarray) -> float:
    size = costs.shape[0]
    return min(sum(costs[row, permutation[row]] for row in range(size))
               for permutation in itertools.permutations(range(size)))


def permuted(values: dict[str, list], order: list[int]) -> dict[str, list]:
    """Les mêmes employés, dans l'ordre ``order``."""
    return {name: [column[index] for index in order] for name, column in values.items()}


def with_start(values: dict[str, list], employee: int, shift: int) -> dict[str, list]:
    """Le quart de ``employee`` décalé de ``shift`` périodes."""
    copy = {name: list(column) for name, column in values.items()}
    for name in ("debut", "pause1", "diner", "pause2", "fin"):
        copy[name][employee] += shift
    return copy


class TestMinCostAssignment(unittest.TestCase):

    def test_matches_brute_force_on_random_matrices(self) -> None:
        rng = np.random.default_rng(SEED)
        for trial in range(RANDOM_MATRICES):
            size = int(rng.integers(1, MAX_BRUTE_FORCE_SIZE + 1))
            costs = rng.integers(0, MAX_COST, size=(size, size))
            with self.subTest(trial=trial, size=size):
                assignment = min_cost_assignment(costs)
                self.assertEqual(sorted(assignment.columns), list(range(size)))
                self.assertAlmostEqual(assignment.cost, brute_force_cost(costs), places=PLACES)
                self.assertAlmostEqual(assignment.cost, sum(costs[row, column]
                                                            for row, column in enumerate(assignment.columns)),
                                       places=PLACES)

    def test_real_costs_and_ties(self) -> None:
        costs = np.array([[0.5, 0.5], [0.5, 0.5]])
        self.assertAlmostEqual(min_cost_assignment(costs).cost, 1.0, places=PLACES)
        self.assertAlmostEqual(min_cost_assignment(np.array([[2.5, 0.1], [0.2, 3.0]])).cost, 0.3, places=PLACES)

    def test_known_example(self) -> None:
        # Exemple classique : l'optimum (coût 5) prend 1, 2 et 2 hors de la diagonale.
        costs = np.array([[4, 1, 3], [2, 0, 5], [3, 2, 2]])
        assignment = min_cost_assignment(costs)
        self.assertEqual(assignment.columns, (1, 0, 2))
        self.assertEqual(assignment.cost, 5.0)

    def test_single_cell(self) -> None:
        self.assertEqual(min_cost_assignment(np.array([[7]])).columns, (0,))

    def test_non_square_or_empty_matrices_are_rejected(self) -> None:
        with self.assertRaises(DistanceError) as raised:
            min_cost_assignment(np.zeros((2, 3)))
        self.assertIn("(2, 3)", str(raised.exception))
        with self.assertRaises(DistanceError):
            min_cost_assignment(np.zeros((0, 0)))
        with self.assertRaises(DistanceError):
            min_cost_assignment(np.zeros(3))


class TestGridDistance(unittest.TestCase):

    def test_mismatch_matrix_counts_differing_periods(self) -> None:
        first = np.array([[1, 1, 0], [0, 2, 2]])
        second = np.array([[0, 2, 2], [1, 0, 0]])
        np.testing.assert_array_equal(employee_mismatches(first, second), [[3, 1], [0, 3]])

    def test_distance_ignores_the_order_of_employees(self) -> None:
        first = np.array([[1, 1, 0], [0, 2, 2]])
        second = np.array([[0, 2, 2], [1, 1, 0]])
        distance = grid_distance(first, second)
        self.assertEqual(distance.cells, 0)
        self.assertEqual(distance.matching, (1, 0))
        self.assertEqual(distance.normalized, 0.0)

    def test_normalized_distance_is_the_share_of_differing_cells(self) -> None:
        distance = grid_distance(np.array([[1, 1, 0, 0]]), np.array([[1, 0, 0, 3]]))
        self.assertEqual((distance.cells, distance.cell_count), (2, 4))
        self.assertAlmostEqual(distance.normalized, 0.5, places=PLACES)

    def test_grids_of_different_shapes_are_rejected(self) -> None:
        with self.assertRaises(DistanceError) as raised:
            grid_distance(np.zeros((2, 3)), np.zeros((3, 3)))
        self.assertIn("(3, 3)", str(raised.exception))


class TestScheduleDistance(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.schedule = Horaire.from_model_variables(FEASIBLE_BENCH_3)
        order = list(range(len(FEASIBLE_BENCH_3["debut"])))
        random.Random(SEED).shuffle(order)
        cls.permutation = Horaire.from_model_variables(permuted(FEASIBLE_BENCH_3, order))
        cls.shifted = Horaire.from_model_variables(with_start(FEASIBLE_BENCH_3, employee=2, shift=1))

    def test_a_schedule_is_at_distance_zero_of_itself_and_of_any_permutation(self) -> None:
        self.assertEqual(schedule_distance(self.schedule, self.schedule, PERIODS).cells, 0)
        self.assertEqual(schedule_distance(self.schedule, self.permutation, PERIODS).cells, 0)

    def test_distance_is_symmetric(self) -> None:
        forward = schedule_distance(self.permutation, self.shifted, PERIODS)
        backward = schedule_distance(self.shifted, self.permutation, PERIODS)
        self.assertEqual(forward.cells, backward.cells)
        self.assertGreater(forward.cells, 0)

    def test_shifting_one_shift_changes_only_cells_of_that_employee(self) -> None:
        distance = schedule_distance(self.schedule, self.shifted, PERIODS)
        grid = self.schedule.to_grid(PERIODS)
        self.assertLessEqual(distance.cells, PERIODS)
        self.assertGreater(distance.cells, 0)
        self.assertEqual(distance.cell_count, grid.size)

    def test_triangle_inequality_on_three_schedules(self) -> None:
        other = Horaire.from_model_variables(with_start(FEASIBLE_BENCH_3, employee=4, shift=-2))
        direct = schedule_distance(self.shifted, other, PERIODS).cells
        through = (schedule_distance(self.shifted, self.permutation, PERIODS).cells
                   + schedule_distance(self.permutation, other, PERIODS).cells)
        self.assertLessEqual(direct, through)

    def test_non_positive_period_count_is_rejected(self) -> None:
        with self.assertRaises(DistanceError) as raised:
            schedule_distance(self.schedule, self.schedule, 0)
        self.assertIn("0", str(raised.exception))

    def test_nearest_and_farthest_parent(self) -> None:
        nearest, farthest = nearest_and_farthest(self.schedule, [self.shifted, self.permutation], PERIODS)
        self.assertEqual(nearest.cells, 0)
        self.assertEqual(farthest.cells, schedule_distance(self.schedule, self.shifted, PERIODS).cells)
        single_nearest, single_farthest = nearest_and_farthest(self.schedule, [self.shifted], PERIODS)
        self.assertEqual(single_nearest, single_farthest)
        with self.assertRaises(DistanceError):
            nearest_and_farthest(self.schedule, [], PERIODS)


if __name__ == "__main__":
    unittest.main()
