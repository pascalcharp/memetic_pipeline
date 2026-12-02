"""Tests du croisement glouton guidé par la couverture (``GreedyCoverageCrossover``, étape 10i).

Tests écrits par Claude. Sans MiniZinc. Les parents sont des génomes tirés selon la loi de l'initialisation
(``RandomBlockInitializer.random_genome``) sur les vraies instances.
"""

import dataclasses
import random
import unittest
from collections import Counter

import numpy as np

from src.config import ProjectPaths
from src.ga.chromosome import ActivityBlock, BlockEncoding, BlockGene, BlockGenome
from src.ga.initialization import RandomBlockInitializer
from src.ga.operators import (
    GreedyCoverageCrossover,
    InvalidOperatorParameterError,
    OperatorDefaults,
    ParentLengthMismatchError,
    WrongParentCountError,
)
from src.memetic.catalog import CROSSOVER_FACTORIES, BuildContext, StrategyNames
from src.model.evaluation import CostEvaluator
from src.utils.io import ProblemInstance, load_instance

SEED: int = 2026
PAIR_COUNT: int = 40
BENCHES: tuple[str, ...] = ("bench_3", "bench_4", "bench_5")
INSTANCE_EXTENSION: str = ".json"
PURE_GREEDY: int = 1
INVALID_CANDIDATE_COUNT: int = 0
THREE_PARENTS: int = 3
SHORTER_BY: int = 1
BROKEN_GENE_INDEX: int = 0


def bench(name: str) -> ProblemInstance:
    return load_instance(ProjectPaths.DATA_DIR / (name + INSTANCE_EXTENSION))


class GreedyCrossoverFixture:
    """Instance, encodage, évaluateur et tirage des parents, communs aux classes de tests."""

    BENCH: str = "bench_4"

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = bench(cls.BENCH)
        cls.encoding = BlockEncoding()
        cls.evaluator = CostEvaluator(cls.instance)
        cls.generator = RandomBlockInitializer(cls.instance, cls.encoding)
        cls.crossover = GreedyCoverageCrossover(cls.instance)
        cls.pure = GreedyCoverageCrossover(cls.instance, candidate_count=PURE_GREEDY)

    def parents(self, rng: random.Random) -> tuple[BlockGenome, BlockGenome]:
        return self.generator.random_genome(rng), self.generator.random_genome(rng)

    def broken(self, gene: BlockGene) -> BlockGene:
        """Le même quart, dont le premier bloc exerce une activité qui n'existe pas."""
        first_block = ActivityBlock(activity=self.instance.activity_count + 1, duration=gene.blocks[0].duration)
        return dataclasses.replace(gene, blocks=(first_block,) + gene.blocks[1:])

    def coverage_cost(self, genome: BlockGenome) -> int:
        """Coût de couverture et pénalités de couverture, ce que le glouton minimise (sans les pénalités
        structurelles, nulles pour les génomes de l'initialisation)."""
        return int(self.evaluator.cell_costs(self.encoding.decode(genome)).total.sum())


class TestGreedyBuildingBlocks(GreedyCrossoverFixture, unittest.TestCase):

    def test_gene_contributions_add_up_to_the_coverage_of_the_genome(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            genome = self.generator.random_genome(rng)
            summed = sum(self.crossover.gene_coverage(gene) for gene in genome)
            np.testing.assert_array_equal(summed, self.evaluator.coverage_totals(self.encoding.decode(genome)))

    def test_partial_cost_of_a_full_coverage_is_the_cost_of_the_genome(self) -> None:
        rng = random.Random(SEED)
        genome = self.generator.random_genome(rng)
        coverage = self.evaluator.coverage_totals(self.encoding.decode(genome))
        self.assertEqual(self.crossover.partial_cost(coverage), self.coverage_cost(genome))

    def test_genes_of_the_initialization_have_no_structural_cost(self) -> None:
        rng = random.Random(SEED)
        for gene in self.generator.random_genome(rng):
            self.assertEqual(self.crossover.gene_structural_cost(gene), 0)

    def test_a_gene_with_an_unknown_activity_has_a_structural_cost(self) -> None:
        gene = self.generator.random_genome(random.Random(SEED))[BROKEN_GENE_INDEX]
        self.assertGreater(self.crossover.gene_structural_cost(self.broken(gene)), 0)


class TestGreedyRecombination(GreedyCrossoverFixture, unittest.TestCase):

    def test_each_child_takes_its_genes_from_the_pool_of_both_parents(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            pool = Counter(first + second)
            for child in self.crossover.recombine((first, second), rng):
                self.assertEqual(len(child), len(first))
                # Chaque quart de la réserve sert au plus une fois.
                self.assertEqual(Counter(child) - pool, Counter())

    def test_pure_greedy_adds_at_each_step_the_gene_that_lowers_the_partial_cost_most(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            child = self.pure.recombine((first, second), rng)[0]
            remaining = list(first + second)
            coverage = np.zeros((self.instance.period_count, self.instance.activity_count), dtype=int)
            for gene in child:
                costs = [self.pure.partial_cost(coverage + self.pure.gene_coverage(other)) for other in remaining]
                chosen_cost = self.pure.partial_cost(coverage + self.pure.gene_coverage(gene))
                self.assertEqual(chosen_cost, min(costs))
                remaining.remove(gene)
                coverage = coverage + self.pure.gene_coverage(gene)

    def test_children_cover_better_than_their_parents_on_average(self) -> None:
        for name in BENCHES:
            with self.subTest(bench=name):
                instance = bench(name)
                generator = RandomBlockInitializer(instance, self.encoding)
                evaluator = CostEvaluator(instance)
                crossover = GreedyCoverageCrossover(instance)
                rng = random.Random(SEED)
                parent_costs: list[int] = []
                child_costs: list[int] = []
                for _ in range(PAIR_COUNT):
                    parents = generator.random_genome(rng), generator.random_genome(rng)
                    parent_costs.extend(int(evaluator.cell_costs(self.encoding.decode(p)).total.sum())
                                        for p in parents)
                    child_costs.extend(int(evaluator.cell_costs(self.encoding.decode(c)).total.sum())
                                       for c in crossover.recombine(parents, rng))
                self.assertLess(np.mean(child_costs), np.mean(parent_costs))

    def test_an_intact_gene_is_chosen_before_its_broken_copy(self) -> None:
        # Le quart cassé couvre encore ses trois autres blocs : il peut être choisi, mais sa pénalité structurelle le
        # fait passer après la copie intacte, qui couvre au moins autant.
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first = self.generator.random_genome(rng)
            intact_gene = first[BROKEN_GENE_INDEX]
            broken_gene = self.broken(intact_gene)
            second = (broken_gene,) + first[BROKEN_GENE_INDEX + 1:]
            for child in self.pure.recombine((first, second), rng):
                if broken_gene in child:
                    self.assertIn(intact_gene, child)
                    self.assertLess(child.index(intact_gene), child.index(broken_gene))

    def test_the_same_random_state_gives_the_same_children(self) -> None:
        first, second = self.parents(random.Random(SEED))
        self.assertEqual(self.crossover.recombine((first, second), random.Random(SEED)),
                         self.crossover.recombine((first, second), random.Random(SEED)))

    def test_the_two_children_usually_differ(self) -> None:
        rng = random.Random(SEED)
        identical = 0
        for _ in range(PAIR_COUNT):
            first_child, second_child = self.crossover.recombine(self.parents(rng), rng)
            identical += Counter(first_child) == Counter(second_child)
        self.assertLess(identical, PAIR_COUNT // 2)

    def test_parents_are_not_modified(self) -> None:
        first, second = self.parents(random.Random(SEED))
        first_copy, second_copy = tuple(first), tuple(second)
        self.crossover.recombine((first, second), random.Random(SEED))
        self.assertEqual(first, first_copy)
        self.assertEqual(second, second_copy)


class TestGreedyCrossoverContract(GreedyCrossoverFixture, unittest.TestCase):

    def test_returns_the_configured_number_of_children(self) -> None:
        children = self.crossover.recombine(self.parents(random.Random(SEED)), random.Random(SEED))
        self.assertEqual(len(children), OperatorDefaults.GREEDY_CHILD_COUNT)

    def test_takes_two_parents_and_the_block_encoding(self) -> None:
        self.assertEqual(self.crossover.parent_count(), OperatorDefaults.CROSSOVER_PARENT_COUNT)
        self.assertTrue(GreedyCoverageCrossover.is_compatible_with(self.encoding))

    def test_wrong_parent_count_is_rejected(self) -> None:
        genome = self.generator.random_genome(random.Random(SEED))
        with self.assertRaises(WrongParentCountError) as context:
            self.crossover.recombine((genome,) * THREE_PARENTS, random.Random(SEED))
        self.assertIn(GreedyCoverageCrossover.__name__, str(context.exception))

    def test_parents_of_different_lengths_are_rejected(self) -> None:
        first, second = self.parents(random.Random(SEED))
        with self.assertRaises(ParentLengthMismatchError) as context:
            self.crossover.recombine((first, second[:-SHORTER_BY]), random.Random(SEED))
        self.assertIn(GreedyCoverageCrossover.__name__, str(context.exception))

    def test_a_candidate_count_below_one_is_rejected(self) -> None:
        with self.assertRaises(InvalidOperatorParameterError) as context:
            GreedyCoverageCrossover(self.instance, candidate_count=INVALID_CANDIDATE_COUNT)
        self.assertIn(str(INVALID_CANDIDATE_COUNT), str(context.exception))

    def test_catalog_builds_the_crossover_with_its_parameter(self) -> None:
        context = BuildContext(instance=self.instance, encoding=self.encoding)
        crossover = CROSSOVER_FACTORIES[StrategyNames.GREEDY_COVERAGE](context, candidate_count=PURE_GREEDY)
        self.assertIsInstance(crossover, GreedyCoverageCrossover)
        self.assertEqual(crossover.candidate_count, PURE_GREEDY)


if __name__ == "__main__":
    unittest.main()
