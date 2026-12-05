"""Tests du croisement en un point sur la suite de blocs (``OnePointBlockCrossover``, étape 10i).

Tests écrits par Claude. Sans MiniZinc. Les parents sont des génomes tirés selon la loi de l'initialisation
(``RandomBlockInitializer.random_genome``) sur bench_4, ou des génomes construits.
"""

import random
import unittest

from src.config import ProjectPaths
from src.ga.chromosome import ActivityBlock, BlockEncoding, BlockGene, BlockGenome
from src.ga.initialization import RandomBlockInitializer
from src.ga.operators import (
    OnePointBlockCrossover,
    OperatorDefaults,
    ParentLengthMismatchError,
    WrongParentCountError,
)
from src.memetic.catalog import CROSSOVER_FACTORIES, BuildContext, StrategyNames
from src.utils.io import load_instance

SEED: int = 2026
PAIR_COUNT: int = 60
DRAW_COUNT: int = 3000
BENCH_FILE: str = "bench_4.json"
THREE_PARENTS: int = 3
SHORTER_BY: int = 1
TWO_GENES: int = 2
# Deux employés : 10 positions, coupes de 1 à 9.
TWO_GENE_CUTS: set[int] = set(range(1, 10))
# Coupe 7 : tout le premier gène (5 positions), puis le début et le premier bloc du second gène.
INSIDE_SECOND_GENE_CUT: int = 7


def symbolic_genome(start_offset: int, activity: int) -> BlockGenome:
    """Deux gènes reconnaissables : débuts ``start_offset`` et ``start_offset + 1``, blocs d'activité ``activity``
    de durées 1 à 4 (premier gène) et 5 à 8 (second)."""
    first = BlockGene(start=start_offset, blocks=tuple(ActivityBlock(activity, d) for d in (1, 2, 3, 4)))
    second = BlockGene(start=start_offset + 1, blocks=tuple(ActivityBlock(activity, d) for d in (5, 6, 7, 8)))
    return first, second


def seed_giving_cut(cut: int, gene_count: int) -> int:
    """La première graine de ``random.Random`` dont le tirage de coupe vaut ``cut``."""
    seed = 0
    while OnePointBlockCrossover.draw_cut(gene_count, random.Random(seed)) != cut:
        seed += 1
    return seed


class OnePointFixture:
    """Instance, encodage, croisement et tirage des parents."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = load_instance(ProjectPaths.DATA_DIR / BENCH_FILE)
        cls.encoding = BlockEncoding()
        cls.generator = RandomBlockInitializer(cls.instance, cls.encoding)
        cls.crossover = OnePointBlockCrossover()

    def parents(self, rng: random.Random) -> tuple[BlockGenome, BlockGenome]:
        return self.generator.random_genome(rng), self.generator.random_genome(rng)


class TestPositions(OnePointFixture, unittest.TestCase):
    """La suite de blocs et son inverse."""

    def test_sequence_is_start_then_four_blocks_per_gene(self) -> None:
        genome = symbolic_genome(10, 1)
        sequence = OnePointBlockCrossover.positions(genome)
        self.assertEqual(len(sequence), TWO_GENES * OperatorDefaults.GENE_POSITIONS)
        self.assertEqual(sequence[0], genome[0].start)
        self.assertEqual(tuple(sequence[1:5]), genome[0].blocks)
        self.assertEqual(sequence[5], genome[1].start)
        self.assertEqual(tuple(sequence[6:10]), genome[1].blocks)

    def test_genome_from_positions_inverts_positions(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            genome = self.generator.random_genome(rng)
            rebuilt = OnePointBlockCrossover.genome_from_positions(OnePointBlockCrossover.positions(genome))
            self.assertEqual(rebuilt, genome)


class TestCut(OnePointFixture, unittest.TestCase):
    """Le tirage de la coupe."""

    def test_every_cut_from_one_to_length_minus_one_is_drawn(self) -> None:
        rng = random.Random(SEED)
        drawn = {OnePointBlockCrossover.draw_cut(TWO_GENES, rng) for _ in range(DRAW_COUNT)}
        self.assertEqual(drawn, TWO_GENE_CUTS)

    def test_only_one_random_draw_per_recombination(self) -> None:
        first, second = self.parents(random.Random(SEED))
        used = random.Random(SEED)
        self.crossover.recombine((first, second), used)
        reference = random.Random(SEED)
        OnePointBlockCrossover.draw_cut(len(first), reference)
        self.assertEqual(used.random(), reference.random())


class TestOnePointRecombination(OnePointFixture, unittest.TestCase):
    """Les enfants."""

    def test_cut_inside_a_gene_on_symbolic_parents(self) -> None:
        first, second = symbolic_genome(10, 1), symbolic_genome(20, 2)
        seed = seed_giving_cut(INSIDE_SECOND_GENE_CUT, TWO_GENES)
        child, other = self.crossover.recombine((first, second), random.Random(seed))
        self.assertEqual(child[0], first[0])
        self.assertEqual(child[1], BlockGene(start=first[1].start, blocks=first[1].blocks[:1] + second[1].blocks[1:]))
        self.assertEqual(other[0], second[0])
        self.assertEqual(other[1], BlockGene(start=second[1].start, blocks=second[1].blocks[:1] + first[1].blocks[1:]))

    def test_cut_between_genes_swaps_whole_genes(self) -> None:
        first, second = symbolic_genome(10, 1), symbolic_genome(20, 2)
        seed = seed_giving_cut(OperatorDefaults.GENE_POSITIONS, TWO_GENES)
        child, other = self.crossover.recombine((first, second), random.Random(seed))
        self.assertEqual(child, (first[0], second[1]))
        self.assertEqual(other, (second[0], first[1]))

    def test_children_follow_the_one_point_rule(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            seed = rng.random()
            children = self.crossover.recombine((first, second), random.Random(seed))
            cut = OnePointBlockCrossover.draw_cut(len(first), random.Random(seed))
            first_positions = OnePointBlockCrossover.positions(first)
            second_positions = OnePointBlockCrossover.positions(second)
            self.assertEqual(OnePointBlockCrossover.positions(children[0]),
                             first_positions[:cut] + second_positions[cut:])
            self.assertEqual(OnePointBlockCrossover.positions(children[1]),
                             second_positions[:cut] + first_positions[cut:])

    def test_at_most_one_gene_mixes_both_parents(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            for child in self.crossover.recombine((first, second), rng):
                mixed = [i for i, gene in enumerate(child) if gene != first[i] and gene != second[i]]
                self.assertLessEqual(len(mixed), 1)

    def test_identical_parents_give_copies(self) -> None:
        genome = self.generator.random_genome(random.Random(SEED))
        self.assertEqual(self.crossover.recombine((genome, genome), random.Random(SEED)), (genome, genome))

    def test_children_keep_the_genome_length_and_decode(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            for child in self.crossover.recombine((first, second), rng):
                self.assertEqual(len(child), len(first))
                self.assertEqual(len(self.encoding.decode(child).employees), len(first))

    def test_the_same_random_state_gives_the_same_children(self) -> None:
        first, second = self.parents(random.Random(SEED))
        self.assertEqual(self.crossover.recombine((first, second), random.Random(SEED)),
                         self.crossover.recombine((first, second), random.Random(SEED)))

    def test_parents_are_not_modified(self) -> None:
        first, second = self.parents(random.Random(SEED))
        first_copy, second_copy = tuple(first), tuple(second)
        self.crossover.recombine((first, second), random.Random(SEED))
        self.assertEqual((first, second), (first_copy, second_copy))


class TestOnePointContract(OnePointFixture, unittest.TestCase):

    def test_takes_two_parents_and_the_block_encoding(self) -> None:
        self.assertEqual(self.crossover.parent_count(), OperatorDefaults.CROSSOVER_PARENT_COUNT)
        self.assertTrue(OnePointBlockCrossover.is_compatible_with(self.encoding))

    def test_wrong_parent_count_is_rejected(self) -> None:
        genome = self.generator.random_genome(random.Random(SEED))
        with self.assertRaises(WrongParentCountError) as context:
            self.crossover.recombine((genome,) * THREE_PARENTS, random.Random(SEED))
        self.assertIn(OnePointBlockCrossover.__name__, str(context.exception))

    def test_parents_of_different_lengths_are_rejected(self) -> None:
        first, second = self.parents(random.Random(SEED))
        with self.assertRaises(ParentLengthMismatchError) as context:
            self.crossover.recombine((first, second[:-SHORTER_BY]), random.Random(SEED))
        self.assertIn(OnePointBlockCrossover.__name__, str(context.exception))

    def test_catalog_builds_the_crossover(self) -> None:
        context = BuildContext(instance=self.instance, encoding=self.encoding)
        self.assertIsInstance(CROSSOVER_FACTORIES[StrategyNames.ONE_POINT](context), OnePointBlockCrossover)


if __name__ == "__main__":
    unittest.main()
