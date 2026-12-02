"""Tests du croisement uniforme avec alignement des employés (``AlignedUniformCrossover``, étape 10i).

Tests écrits par Claude. Sans MiniZinc. Les parents sont des génomes tirés selon la loi de l'initialisation
(``RandomBlockInitializer.random_genome``) sur les vraies instances, ou des permutations de ceux-ci.
"""

import random
import unittest
from collections import Counter

from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding, BlockGenome
from src.ga.initialization import RandomBlockInitializer
from src.ga.operators import (
    AlignedUniformCrossover,
    ParentLengthMismatchError,
    UniformGeneCrossover,
    WrongParentCountError,
)
from src.memetic.catalog import CROSSOVER_FACTORIES, StrategyNames
from src.model.distance import schedule_distance
from src.utils.io import ProblemInstance, load_instance

SEED: int = 2026
PAIR_COUNT: int = 60
BENCHES: tuple[str, ...] = ("bench_3", "bench_4", "bench_5")
INSTANCE_EXTENSION: str = ".json"
CHILD_COUNT: int = 2
THREE_PARENTS: int = 3
SHORTER_BY: int = 1


def bench(name: str) -> ProblemInstance:
    return load_instance(ProjectPaths.DATA_DIR / (name + INSTANCE_EXTENSION))


def shuffled(genome: BlockGenome, rng: random.Random) -> BlockGenome:
    """Les mêmes gènes, dans un ordre d'employés tiré au hasard."""
    order = list(range(len(genome)))
    rng.shuffle(order)
    return tuple(genome[index] for index in order)


class AlignedCrossoverFixture:
    """Instance, encodage et tirage des parents, communs aux classes de tests."""

    BENCH: str = "bench_4"

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = bench(cls.BENCH)
        cls.encoding = BlockEncoding()
        cls.generator = RandomBlockInitializer(cls.instance, cls.encoding)
        cls.crossover = AlignedUniformCrossover(cls.instance)

    def parents(self, rng: random.Random) -> tuple[BlockGenome, BlockGenome]:
        return self.generator.random_genome(rng), self.generator.random_genome(rng)

    def distance(self, first: BlockGenome, second: BlockGenome) -> int:
        return schedule_distance(self.encoding.decode(first), self.encoding.decode(second),
                                 self.instance.period_count).cells


class TestAlignment(AlignedCrossoverFixture, unittest.TestCase):

    def test_matching_is_a_permutation(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            self.assertEqual(sorted(self.crossover.matching(first, second)), list(range(len(first))))

    def test_a_permuted_copy_is_realigned_to_the_original(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            genome = self.generator.random_genome(rng)
            aligned = self.crossover.aligned(genome, shuffled(genome, rng))
            # Deux employés peuvent avoir le même quart : on compare les grilles, pas les indices.
            self.assertEqual(self.encoding.decode(aligned).to_grid(self.instance.period_count).tolist(),
                             self.encoding.decode(genome).to_grid(self.instance.period_count).tolist())

    def test_alignment_keeps_the_genes_of_the_second_parent(self) -> None:
        rng = random.Random(SEED)
        first, second = self.parents(rng)
        self.assertEqual(Counter(self.crossover.aligned(first, second)), Counter(second))

    def test_alignment_minimizes_the_sum_of_row_mismatches(self) -> None:
        # Le coût de l'appariement est la distance de schedule_distance : aucun autre ordre ne fait mieux.
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            aligned = self.crossover.aligned(first, second)
            first_grid = self.encoding.decode(first).to_grid(self.instance.period_count)
            aligned_grid = self.encoding.decode(aligned).to_grid(self.instance.period_count)
            self.assertEqual(int((first_grid != aligned_grid).sum()), self.distance(first, second))


class TestAlignedRecombination(AlignedCrossoverFixture, unittest.TestCase):

    def test_children_lie_between_their_parents_on_every_bench(self) -> None:
        for name in BENCHES:
            instance = bench(name)
            generator = RandomBlockInitializer(instance, self.encoding)
            crossover = AlignedUniformCrossover(instance)
            rng = random.Random(SEED)
            for trial in range(PAIR_COUNT):
                first, second = generator.random_genome(rng), generator.random_genome(rng)
                schedules = [self.encoding.decode(genome) for genome in (first, second)]
                between = schedule_distance(schedules[0], schedules[1], instance.period_count).cells
                for child in crossover.recombine((first, second), random.Random(trial)):
                    decoded = self.encoding.decode(child)
                    to_first = schedule_distance(decoded, schedules[0], instance.period_count).cells
                    to_second = schedule_distance(decoded, schedules[1], instance.period_count).cells
                    with self.subTest(bench=name, trial=trial):
                        self.assertEqual(to_first + to_second, between)

    def test_plain_uniform_crossover_does_not_have_this_property(self) -> None:
        # Le témoin du test précédent : sans alignement, des enfants s'écartent de leurs deux parents.
        uniform = UniformGeneCrossover()
        rng = random.Random(SEED)
        excesses = []
        for trial in range(PAIR_COUNT):
            first, second = self.parents(rng)
            between = self.distance(first, second)
            for child in uniform.recombine((first, second), random.Random(trial)):
                excesses.append(self.distance(child, first) + self.distance(child, second) - between)
        self.assertTrue(all(excess >= 0 for excess in excesses))  # Inégalité triangulaire.
        self.assertGreater(sum(excess > 0 for excess in excesses), len(excesses) // 2)

    def test_parents_equal_up_to_the_order_of_employees_give_copies_of_the_first(self) -> None:
        rng = random.Random(SEED)
        for trial in range(PAIR_COUNT):
            genome = self.generator.random_genome(rng)
            children = self.crossover.recombine((genome, shuffled(genome, rng)), random.Random(trial))
            for child in children:
                self.assertEqual(self.distance(child, genome), 0)

    def test_with_aligned_parents_it_is_the_uniform_crossover_with_the_same_draws(self) -> None:
        rng = random.Random(SEED)
        first, second = self.parents(rng)
        second = self.crossover.aligned(first, second)
        expected = UniformGeneCrossover().recombine((first, second), random.Random(SEED))
        self.assertEqual(self.crossover.recombine((first, second), random.Random(SEED)), expected)

    def test_rng_consumption_is_that_of_the_uniform_crossover(self) -> None:
        rng = random.Random(SEED)
        first, second = self.parents(rng)
        aligned_rng, uniform_rng = random.Random(SEED), random.Random(SEED)
        self.crossover.recombine((first, second), aligned_rng)
        UniformGeneCrossover().recombine((first, second), uniform_rng)
        self.assertEqual(aligned_rng.getstate(), uniform_rng.getstate())

    def test_two_complementary_children_from_matched_pairs(self) -> None:
        rng = random.Random(SEED)
        first, second = self.parents(rng)
        aligned = self.crossover.aligned(first, second)
        children = self.crossover.recombine((first, second), random.Random(SEED))
        self.assertEqual(len(children), CHILD_COUNT)
        for index, genes in enumerate(zip(*children)):
            self.assertEqual(Counter(genes), Counter((first[index], aligned[index])))

    def test_same_rng_state_gives_the_same_children_and_parents_are_not_modified(self) -> None:
        rng = random.Random(SEED)
        first, second = self.parents(rng)
        copies = (tuple(first), tuple(second))
        once = self.crossover.recombine((first, second), random.Random(SEED))
        twice = self.crossover.recombine((first, second), random.Random(SEED))
        self.assertEqual(once, twice)
        self.assertEqual((first, second), copies)


class TestAlignedCrossoverContract(AlignedCrossoverFixture, unittest.TestCase):

    def test_two_parents_and_block_encoding(self) -> None:
        self.assertEqual(self.crossover.parent_count(), CHILD_COUNT)
        self.assertTrue(AlignedUniformCrossover.is_compatible_with(self.encoding))

    def test_wrong_parent_count_is_rejected_with_the_operator_name(self) -> None:
        genome = self.generator.random_genome(random.Random(SEED))
        with self.assertRaises(WrongParentCountError) as raised:
            self.crossover.recombine((genome,) * THREE_PARENTS, random.Random(SEED))
        self.assertIn("AlignedUniformCrossover", str(raised.exception))
        self.assertIn(str(THREE_PARENTS), str(raised.exception))

    def test_parents_of_different_lengths_are_rejected_with_the_lengths(self) -> None:
        genome = self.generator.random_genome(random.Random(SEED))
        shorter = genome[:-SHORTER_BY]
        with self.assertRaises(ParentLengthMismatchError) as raised:
            self.crossover.recombine((genome, shorter), random.Random(SEED))
        self.assertIn(str(len(shorter)), str(raised.exception))

    def test_catalog_name(self) -> None:
        # La construction par le catalogue est vérifiée dans test_catalog (EXPECTED_CLASSES).
        self.assertIn(StrategyNames.ALIGNED_UNIFORM, CROSSOVER_FACTORIES)


if __name__ == "__main__":
    unittest.main()
