"""Tests du croisement LOX transposé aux employés (``LinearOrderCrossover``, étape 10i).

Tests écrits par Claude. Sans MiniZinc. Les parents sont des génomes tirés selon la loi de l'initialisation
(``RandomBlockInitializer.random_genome``) sur bench_4, ou des permutations de ceux-ci.
"""

import random
import unittest
from collections import Counter

from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding, BlockGenome
from src.ga.initialization import RandomBlockInitializer
from src.ga.operators import (
    AlignedUniformCrossover,
    LinearOrderCrossover,
    OperatorDefaults,
    ParentLengthMismatchError,
    WrongParentCountError,
)
from src.memetic.catalog import CROSSOVER_FACTORIES, BuildContext, StrategyNames
from src.model.distance import schedule_distance
from src.utils.io import load_instance

SEED: int = 2026
PAIR_COUNT: int = 60
DRAW_COUNT: int = 3000
BENCH_FILE: str = "bench_4.json"
THREE_PARENTS: int = 3
SHORTER_BY: int = 1
# Génome de 4 gènes : segments [c1, c2) non vides, sauf [0, 4) : 4 + 3 + 2 + 1 - 1 = 9.
SMALL_LENGTH: int = 4
SMALL_SEGMENT_COUNT: int = 9
DISTANCE_TOLERANCE: float = 1e-9


def shuffled(genome: BlockGenome, rng: random.Random) -> BlockGenome:
    order = list(range(len(genome)))
    rng.shuffle(order)
    return tuple(genome[index] for index in order)


class LinearOrderFixture:
    """Instance, encodage, croisement et tirage des parents."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = load_instance(ProjectPaths.DATA_DIR / BENCH_FILE)
        cls.encoding = BlockEncoding()
        cls.generator = RandomBlockInitializer(cls.instance, cls.encoding)
        cls.crossover = LinearOrderCrossover(cls.instance)
        cls.alignment = AlignedUniformCrossover(cls.instance)

    def parents(self, rng: random.Random) -> tuple[BlockGenome, BlockGenome]:
        return self.generator.random_genome(rng), self.generator.random_genome(rng)

    def grid(self, genome: BlockGenome) -> list:
        return self.encoding.decode(genome).to_grid(self.instance.period_count).tolist()

    def distance(self, first: BlockGenome, second: BlockGenome) -> float:
        return schedule_distance(self.encoding.decode(first), self.encoding.decode(second),
                                 self.instance.period_count).normalized


class TestLinearOrderChild(unittest.TestCase):
    """La règle de remplissage, sur des gènes symboliques."""

    def test_segment_in_place_and_filler_in_its_own_order(self) -> None:
        kept = ("a0", "a1", "a2", "a3", "a4")
        filler = ("b0", "b1", "b2", "b3", "b4")
        # a1 ↔ b3, a2 ↔ b0 : le segment [1, 3) saute b3 et b0 ; reste b1, b2, b4, posés en 0, 3, 4.
        matching = (4, 3, 0, 1, 2)
        child = LinearOrderCrossover.linear_order_child(kept, filler, matching, 1, 3)
        self.assertEqual(child, ("b1", "a1", "a2", "b2", "b4"))

    def test_segment_at_the_start(self) -> None:
        child = LinearOrderCrossover.linear_order_child(("a0", "a1", "a2"), ("b0", "b1", "b2"), (2, 0, 1), 0, 1)
        self.assertEqual(child, ("a0", "b0", "b1"))

    def test_inverse_matching(self) -> None:
        self.assertEqual(LinearOrderCrossover.inverse_matching((2, 0, 1)), (1, 2, 0))


class TestSegments(LinearOrderFixture, unittest.TestCase):
    """Le tirage du segment."""

    def test_every_non_empty_segment_but_the_whole_genome(self) -> None:
        segments = LinearOrderCrossover.segments(SMALL_LENGTH)
        self.assertEqual(len(segments), SMALL_SEGMENT_COUNT)
        self.assertNotIn((0, SMALL_LENGTH), segments)
        for start, end in segments:
            self.assertLess(start, end)

    def test_every_segment_is_drawn(self) -> None:
        rng = random.Random(SEED)
        drawn = {self.crossover.draw_segment(SMALL_LENGTH, rng) for _ in range(DRAW_COUNT)}
        self.assertEqual(drawn, set(LinearOrderCrossover.segments(SMALL_LENGTH)))

    def test_only_one_random_draw_per_recombination(self) -> None:
        first, second = self.parents(random.Random(SEED))
        used = random.Random(SEED)
        self.crossover.recombine((first, second), used)
        reference = random.Random(SEED)
        self.crossover.draw_segment(len(first), reference)
        self.assertEqual(used.random(), reference.random())


class TestLinearOrderRecombination(LinearOrderFixture, unittest.TestCase):
    """Propriétés des enfants sur des parents aléatoires de bench_4."""

    def test_children_follow_the_linear_order_rule(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            seed = rng.random()
            children = self.crossover.recombine((first, second), random.Random(seed))
            start, end = self.crossover.draw_segment(len(first), random.Random(seed))
            matching = self.alignment.matching(first, second)
            inverse = LinearOrderCrossover.inverse_matching(matching)
            self.assertEqual(children[0][start:end], first[start:end])
            self.assertEqual(children[1][start:end], second[start:end])
            self.assertEqual(children, (
                LinearOrderCrossover.linear_order_child(first, second, matching, start, end),
                LinearOrderCrossover.linear_order_child(second, first, inverse, start, end),
            ))

    def test_each_child_takes_exactly_one_shift_of_each_matched_pair(self) -> None:
        # Même multiensemble de quarts que le croisement uniforme apparié de masque « employés du segment ».
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            seed = rng.random()
            child, _ = self.crossover.recombine((first, second), random.Random(seed))
            start, end = self.crossover.draw_segment(len(first), random.Random(seed))
            aligned = self.alignment.aligned(first, second)
            expected = [first[i] if start <= i < end else aligned[i] for i in range(len(first))]
            self.assertEqual(Counter(child), Counter(expected))

    def test_children_lie_between_their_parents(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            for child in self.crossover.recombine((first, second), rng):
                total = self.distance(child, first) + self.distance(child, second)
                self.assertAlmostEqual(total, self.distance(first, second), delta=DISTANCE_TOLERANCE)

    def test_children_keep_the_genome_length(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            for child in self.crossover.recombine((first, second), rng):
                self.assertEqual(len(child), len(first))

    def test_parents_equal_up_to_the_order_of_employees_give_copies(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            genome = self.generator.random_genome(rng)
            for child in self.crossover.recombine((genome, shuffled(genome, rng)), rng):
                self.assertEqual(sorted(self.grid(child)), sorted(self.grid(genome)))

    def test_the_same_random_state_gives_the_same_children(self) -> None:
        first, second = self.parents(random.Random(SEED))
        self.assertEqual(self.crossover.recombine((first, second), random.Random(SEED)),
                         self.crossover.recombine((first, second), random.Random(SEED)))

    def test_parents_are_not_modified(self) -> None:
        first, second = self.parents(random.Random(SEED))
        first_copy, second_copy = tuple(first), tuple(second)
        self.crossover.recombine((first, second), random.Random(SEED))
        self.assertEqual((first, second), (first_copy, second_copy))


class TestLinearOrderContract(LinearOrderFixture, unittest.TestCase):

    def test_takes_two_parents_and_the_block_encoding(self) -> None:
        self.assertEqual(self.crossover.parent_count(), OperatorDefaults.CROSSOVER_PARENT_COUNT)
        self.assertTrue(LinearOrderCrossover.is_compatible_with(self.encoding))

    def test_wrong_parent_count_is_rejected(self) -> None:
        genome = self.generator.random_genome(random.Random(SEED))
        with self.assertRaises(WrongParentCountError) as context:
            self.crossover.recombine((genome,) * THREE_PARENTS, random.Random(SEED))
        self.assertIn(LinearOrderCrossover.__name__, str(context.exception))

    def test_parents_of_different_lengths_are_rejected(self) -> None:
        first, second = self.parents(random.Random(SEED))
        with self.assertRaises(ParentLengthMismatchError) as context:
            self.crossover.recombine((first, second[:-SHORTER_BY]), random.Random(SEED))
        self.assertIn(LinearOrderCrossover.__name__, str(context.exception))

    def test_catalog_builds_the_crossover(self) -> None:
        context = BuildContext(instance=self.instance, encoding=self.encoding)
        self.assertIsInstance(CROSSOVER_FACTORIES[StrategyNames.LINEAR_ORDER](context), LinearOrderCrossover)


if __name__ == "__main__":
    unittest.main()
