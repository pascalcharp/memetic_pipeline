"""Tests du croisement par interpolation linéaire (``LinearInterpolationCrossover``, étape 10i).

Tests écrits par Claude. Sans MiniZinc. Les parents sont des génomes tirés selon la loi de l'initialisation
(``RandomBlockInitializer.random_genome``, structurellement faisables) sur les vraies instances, ou des permutations
de ceux-ci.
"""

import random
import unittest

from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding, BlockGenome
from src.ga.initialization import RandomBlockInitializer
from src.ga.operators import (
    AlignedUniformCrossover,
    InvalidOperatorParameterError,
    LinearInterpolationCrossover,
    OperatorDefaults,
    ParentLengthMismatchError,
    WrongParentCountError,
)
from src.memetic.catalog import CROSSOVER_FACTORIES, BuildContext, StrategyNames
from src.model.distance import schedule_distance
from src.model.feasibility import FeasibilityChecker
from src.model.horaire import HoraireEmploye
from src.utils.io import ProblemInstance, load_instance

SEED: int = 2026
PAIR_COUNT: int = 60
DRAW_COUNT: int = 500
BENCHES: tuple[str, ...] = ("bench_3", "bench_4", "bench_5")
INSTANCE_EXTENSION: str = ".json"
THREE_PARENTS: int = 3
SHORTER_BY: int = 1
NO_WEIGHT: float = 0.0
HALF_WEIGHT: float = 0.5
SMALL_MAX_WEIGHT: float = 0.1
FULL_WEIGHT: float = 1.0
ACTIVITY_WEIGHT: float = 0.3
ACTIVITY_DRAW_COUNT: int = 2000
# Écart toléré entre la part observée et la probabilité : plus de 4 écarts-types pour 4 × 2 000 tirages à p = 0,3.
ACTIVITY_SHARE_TOLERANCE: float = 0.03
TOO_LARGE_MAX_WEIGHT: float = 0.6
# Deux quarts faisables de bench_4 (jalons début, pause 1, dîner, pause 2, fin), écrits à la main.
SHIFT_FIRST: tuple[int, ...] = (5, 11, 18, 27, 36)
SHIFT_SECOND: tuple[int, ...] = (9, 14, 22, 31, 40)
ACTIVITIES_FIRST: tuple[int, ...] = (1, 1, 1, 1)
ACTIVITIES_SECOND: tuple[int, ...] = (2, 2, 2, 2)
# À mi-chemin : 7, 12,5 → 13, 20, 29, 38 (floor(x + 1/2) arrondit 12,5 vers le haut).
SHIFT_HALFWAY: tuple[int, ...] = (7, 13, 20, 29, 38)
# floor(x + 1/2) contre round() : round(2,5) = 2 (au pair), l'arrondi du croisement donne 3.
HALF_INTEGER: float = 2.5
ROUNDED_UP: int = 3


def bench(name: str) -> ProblemInstance:
    return load_instance(ProjectPaths.DATA_DIR / (name + INSTANCE_EXTENSION))


def shift(milestones: tuple[int, ...], activities: tuple[int, ...]) -> HoraireEmploye:
    start, break1, lunch, break2, end = milestones
    return HoraireEmploye(start=start, break1=break1, lunch=lunch, break2=break2, end=end, activities=activities)


def milestones_of(schedule: HoraireEmploye) -> tuple[int, ...]:
    return schedule.start, schedule.break1, schedule.lunch, schedule.break2, schedule.end


def shuffled(genome: BlockGenome, rng: random.Random) -> BlockGenome:
    order = list(range(len(genome)))
    rng.shuffle(order)
    return tuple(genome[index] for index in order)


class InterpolationFixture:
    """Instance, encodage et tirage des parents, communs aux classes de tests."""

    BENCH: str = "bench_4"

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = bench(cls.BENCH)
        cls.encoding = BlockEncoding()
        cls.generator = RandomBlockInitializer(cls.instance, cls.encoding)
        cls.crossover = LinearInterpolationCrossover(cls.instance)
        cls.alignment = AlignedUniformCrossover(cls.instance)

    def parents(self, rng: random.Random) -> tuple[BlockGenome, BlockGenome]:
        return self.generator.random_genome(rng), self.generator.random_genome(rng)

    def grid(self, genome: BlockGenome) -> list:
        return self.encoding.decode(genome).to_grid(self.instance.period_count).tolist()

    def distance(self, first: BlockGenome, second: BlockGenome) -> int:
        return schedule_distance(self.encoding.decode(first), self.encoding.decode(second),
                                 self.instance.period_count).cells


class TestShiftInterpolation(InterpolationFixture, unittest.TestCase):

    def setUp(self) -> None:
        self.first = shift(SHIFT_FIRST, ACTIVITIES_FIRST)
        self.second = shift(SHIFT_SECOND, ACTIVITIES_SECOND)

    def test_halfway_milestones_are_rounded_up_on_halves(self) -> None:
        child = self.crossover.interpolate_shift(self.first, self.second, HALF_WEIGHT, random.Random(SEED))
        self.assertEqual(milestones_of(child), SHIFT_HALFWAY)

    def test_weight_zero_copies_the_first_shift(self) -> None:
        child = self.crossover.interpolate_shift(self.first, self.second, NO_WEIGHT, random.Random(SEED))
        self.assertEqual(child, self.first)

    def test_full_weight_takes_every_activity_of_the_second_shift(self) -> None:
        child = self.crossover.interpolate_shift(self.first, self.second, FULL_WEIGHT, random.Random(SEED))
        self.assertEqual(child.activities, ACTIVITIES_SECOND)

    def test_each_activity_comes_from_the_second_shift_with_probability_weight(self) -> None:
        rng = random.Random(SEED)
        from_second = 0
        for _ in range(ACTIVITY_DRAW_COUNT):
            child = self.crossover.interpolate_shift(self.first, self.second, ACTIVITY_WEIGHT, rng)
            from_second += sum(activity == ACTIVITIES_SECOND[0] for activity in child.activities)
        share = from_second / (ACTIVITY_DRAW_COUNT * len(ACTIVITIES_SECOND))
        self.assertAlmostEqual(share, ACTIVITY_WEIGHT, delta=ACTIVITY_SHARE_TOLERANCE)

    def test_rounding_is_not_bankers_rounding(self) -> None:
        self.assertEqual(LinearInterpolationCrossover.rounded(HALF_INTEGER), ROUNDED_UP)
        self.assertNotEqual(round(HALF_INTEGER), ROUNDED_UP)


class TestInterpolationRecombination(InterpolationFixture, unittest.TestCase):

    def test_children_of_feasible_parents_are_structurally_feasible(self) -> None:
        for name in BENCHES:
            with self.subTest(bench=name):
                instance = bench(name)
                generator = RandomBlockInitializer(instance, self.encoding)
                checker = FeasibilityChecker(instance)
                crossover = LinearInterpolationCrossover(instance)
                rng = random.Random(SEED)
                for _ in range(PAIR_COUNT):
                    parents = generator.random_genome(rng), generator.random_genome(rng)
                    for parent in parents:
                        self.assertTrue(checker.is_feasible(self.encoding.decode(parent)))
                    for child in crossover.recombine(parents, rng):
                        self.assertTrue(checker.is_feasible(self.encoding.decode(child)))

    def test_children_use_weights_d_and_one_minus_d_of_the_aligned_parents(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            seed = rng.random()
            children = self.crossover.recombine((first, second), random.Random(seed))
            reference = random.Random(seed)
            weight = self.crossover.draw_weight(reference)
            aligned = self.alignment.aligned(first, second)
            first_child = self.crossover.interpolate_genomes(first, aligned, weight, reference)
            second_child = self.crossover.interpolate_genomes(first, aligned, 1 - weight, reference)
            self.assertEqual(children, (first_child, second_child))

    def test_the_weight_stays_within_its_range(self) -> None:
        crossover = LinearInterpolationCrossover(self.instance, max_weight=SMALL_MAX_WEIGHT)
        rng = random.Random(SEED)
        for _ in range(DRAW_COUNT):
            self.assertTrue(NO_WEIGHT <= crossover.draw_weight(rng) <= SMALL_MAX_WEIGHT)

    def test_a_small_max_weight_keeps_children_closer_to_their_parents(self) -> None:
        close = LinearInterpolationCrossover(self.instance, max_weight=SMALL_MAX_WEIGHT)
        rng = random.Random(SEED)
        close_total = 0
        default_total = 0
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            seed = rng.random()
            for child in close.recombine((first, second), random.Random(seed)):
                close_total += min(self.distance(child, first), self.distance(child, second))
            for child in self.crossover.recombine((first, second), random.Random(seed)):
                default_total += min(self.distance(child, first), self.distance(child, second))
        self.assertLess(close_total, default_total)

    def test_parents_equal_up_to_the_order_of_employees_give_copies(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            genome = self.generator.random_genome(rng)
            for child in self.crossover.recombine((genome, shuffled(genome, rng)), rng):
                self.assertEqual(self.grid(child), self.grid(genome))

    def test_random_draws_are_the_weight_then_one_per_activity_block(self) -> None:
        first, second = self.parents(random.Random(SEED))
        used = random.Random(SEED)
        self.crossover.recombine((first, second), used)
        reference = random.Random(SEED)
        self.crossover.draw_weight(reference)
        block_count = OperatorDefaults.CROSSOVER_PARENT_COUNT * len(first) * len(first[0].blocks)
        for _ in range(block_count):
            reference.random()
        self.assertEqual(used.random(), reference.random())

    def test_the_same_random_state_gives_the_same_children(self) -> None:
        first, second = self.parents(random.Random(SEED))
        self.assertEqual(self.crossover.recombine((first, second), random.Random(SEED)),
                         self.crossover.recombine((first, second), random.Random(SEED)))

    def test_parents_are_not_modified(self) -> None:
        first, second = self.parents(random.Random(SEED))
        first_copy, second_copy = tuple(first), tuple(second)
        self.crossover.recombine((first, second), random.Random(SEED))
        self.assertEqual(first, first_copy)
        self.assertEqual(second, second_copy)


class TestInterpolationContract(InterpolationFixture, unittest.TestCase):

    def test_returns_two_children_of_the_parents_length(self) -> None:
        first, second = self.parents(random.Random(SEED))
        children = self.crossover.recombine((first, second), random.Random(SEED))
        self.assertEqual(len(children), OperatorDefaults.CROSSOVER_PARENT_COUNT)
        for child in children:
            self.assertEqual(len(child), len(first))

    def test_takes_two_parents_and_the_block_encoding(self) -> None:
        self.assertEqual(self.crossover.parent_count(), OperatorDefaults.CROSSOVER_PARENT_COUNT)
        self.assertTrue(LinearInterpolationCrossover.is_compatible_with(self.encoding))

    def test_wrong_parent_count_is_rejected(self) -> None:
        genome = self.generator.random_genome(random.Random(SEED))
        with self.assertRaises(WrongParentCountError) as context:
            self.crossover.recombine((genome,) * THREE_PARENTS, random.Random(SEED))
        self.assertIn(LinearInterpolationCrossover.__name__, str(context.exception))

    def test_parents_of_different_lengths_are_rejected(self) -> None:
        first, second = self.parents(random.Random(SEED))
        with self.assertRaises(ParentLengthMismatchError) as context:
            self.crossover.recombine((first, second[:-SHORTER_BY]), random.Random(SEED))
        self.assertIn(LinearInterpolationCrossover.__name__, str(context.exception))

    def test_max_weight_outside_its_range_is_rejected(self) -> None:
        for value in (NO_WEIGHT, TOO_LARGE_MAX_WEIGHT):
            with self.subTest(max_weight=value):
                with self.assertRaises(InvalidOperatorParameterError) as context:
                    LinearInterpolationCrossover(self.instance, max_weight=value)
                self.assertIn(str(value), str(context.exception))

    def test_catalog_builds_the_crossover_with_its_parameter(self) -> None:
        context = BuildContext(instance=self.instance, encoding=self.encoding)
        crossover = CROSSOVER_FACTORIES[StrategyNames.LINEAR_INTERPOLATION](context, max_weight=SMALL_MAX_WEIGHT)
        self.assertIsInstance(crossover, LinearInterpolationCrossover)
        self.assertEqual(crossover.max_weight, SMALL_MAX_WEIGHT)


if __name__ == "__main__":
    unittest.main()
