"""Tests du croisement temporel à coupe guidée par le coût (``GuidedCutCrossover``, étape 10i).

Tests écrits par Claude. Sans MiniZinc. Les parents sont des génomes tirés selon la loi de l'initialisation
(``RandomBlockInitializer.random_genome``) sur bench_4 ; les scores sont aussi testés sur des coûts construits.
"""

import random
import unittest

import numpy as np

from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding, BlockGenome
from src.ga.initialization import RandomBlockInitializer
from src.ga.operators import (
    GuidedCutCrossover,
    InvalidOperatorParameterError,
    OperatorDefaults,
    ParentLengthMismatchError,
    TemporalCutCrossover,
    WrongParentCountError,
)
from src.memetic.catalog import CROSSOVER_FACTORIES, BuildContext, StrategyNames
from src.model.evaluation import CostEvaluator
from src.utils.io import load_instance

SEED: int = 2026
PAIR_COUNT: int = 40
DRAW_COUNT: int = 2000
BENCH_FILE: str = "bench_4.json"
THREE_PARENTS: int = 3
SHORTER_BY: int = 1
CANDIDATE_COUNT: int = 3
# Coût construit : une seule période chère, chez un seul parent.
EXPENSIVE_PERIOD: int = 20
EXPENSIVE_COST: int = 100


class GuidedCutFixture:
    """Instance, encodage, croisements et tirage des parents."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = load_instance(ProjectPaths.DATA_DIR / BENCH_FILE)
        cls.encoding = BlockEncoding()
        cls.generator = RandomBlockInitializer(cls.instance, cls.encoding)
        cls.evaluator = CostEvaluator(cls.instance)
        cls.crossover = GuidedCutCrossover(cls.instance, candidate_count=CANDIDATE_COUNT, align=False)
        cls.aligned_crossover = GuidedCutCrossover(cls.instance, candidate_count=CANDIDATE_COUNT, align=True)
        cls.temporal = TemporalCutCrossover(cls.instance, align=False)

    def parents(self, rng: random.Random) -> tuple[BlockGenome, BlockGenome]:
        return self.generator.random_genome(rng), self.generator.random_genome(rng)

    def zero_costs(self) -> np.ndarray:
        return np.zeros(self.instance.period_count, dtype=int)

    def costs_with_one_expensive_period(self) -> np.ndarray:
        costs = self.zero_costs()
        costs[EXPENSIVE_PERIOD - 1] = EXPENSIVE_COST
        return costs


class TestCutScores(GuidedCutFixture, unittest.TestCase):
    """Le score d'une coupe : début du premier parent, fin du second."""

    def test_candidate_cuts_are_those_of_the_temporal_crossover(self) -> None:
        first_useful = self.instance.first_useful_period + OperatorDefaults.CUT_MARGIN
        self.assertEqual(self.crossover.candidate_cuts(), range(first_useful, self.instance.last_useful_period + 1))

    def test_score_matches_its_definition(self) -> None:
        rng = np.random.default_rng(SEED)
        before = rng.integers(0, 50, self.instance.period_count)
        after = rng.integers(0, 50, self.instance.period_count)
        scores = self.crossover.cut_scores(before, after)
        for cut, score in scores.items():
            expected = sum(int(before[p - 1]) for p in range(1, cut)) + sum(
                int(after[p - 1]) for p in range(cut, self.instance.period_count + 1))
            self.assertEqual(score, expected)

    def test_expensive_period_of_the_first_parent_pushes_the_cut_before_it(self) -> None:
        # La période chère vient du premier parent seulement si la coupe tombe après elle.
        scores = self.crossover.cut_scores(self.costs_with_one_expensive_period(), self.zero_costs())
        for cut, score in scores.items():
            self.assertEqual(score, EXPENSIVE_COST if cut > EXPENSIVE_PERIOD else 0)

    def test_expensive_period_of_the_second_parent_pushes_the_cut_after_it(self) -> None:
        scores = self.crossover.cut_scores(self.zero_costs(), self.costs_with_one_expensive_period())
        for cut, score in scores.items():
            self.assertEqual(score, EXPENSIVE_COST if cut <= EXPENSIVE_PERIOD else 0)

    def test_ties_with_the_last_candidate_are_all_kept(self) -> None:
        # Score nul pour toute coupe après la période chère : elles sont toutes à égalité, et toutes gardées.
        best = self.crossover.best_cuts(self.zero_costs(), self.costs_with_one_expensive_period())
        self.assertEqual(best, list(range(EXPENSIVE_PERIOD + 1, self.instance.last_useful_period + 1)))

    def test_candidate_count_best_cuts_without_ties(self) -> None:
        # Coûts croissants du premier parent : plus la coupe est tardive, plus le score est grand.
        before = np.arange(self.instance.period_count) + 1
        best = self.crossover.best_cuts(before, self.zero_costs())
        start = self.crossover.candidate_cuts().start
        self.assertEqual(best, list(range(start, start + CANDIDATE_COUNT)))

    def test_single_candidate_is_the_best_cut(self) -> None:
        crossover = GuidedCutCrossover(self.instance, candidate_count=1)
        before = np.arange(self.instance.period_count) + 1
        self.assertEqual(crossover.best_cuts(before, self.zero_costs()), [crossover.candidate_cuts().start])

    def test_candidate_count_larger_than_the_cuts_keeps_every_cut(self) -> None:
        crossover = GuidedCutCrossover(self.instance, candidate_count=self.instance.period_count * 2)
        best = crossover.best_cuts(self.zero_costs(), self.zero_costs())
        self.assertEqual(best, list(crossover.candidate_cuts()))


class TestGuidedDraw(GuidedCutFixture, unittest.TestCase):
    """Le tirage de la coupe parmi les meilleures."""

    def test_every_best_cut_is_drawn_and_nothing_else(self) -> None:
        before = self.zero_costs()
        after = self.costs_with_one_expensive_period()
        rng = random.Random(SEED)
        drawn = {self.crossover.draw_guided_cut(before, after, rng) for _ in range(DRAW_COUNT)}
        self.assertEqual(drawn, set(self.crossover.best_cuts(before, after)))

    def test_one_draw_per_child(self) -> None:
        first, second = self.parents(random.Random(SEED))
        used = random.Random(SEED)
        self.crossover.recombine((first, second), used)
        reference = random.Random(SEED)
        first_costs, second_costs = self.crossover.period_costs(first), self.crossover.period_costs(second)
        self.crossover.draw_guided_cut(first_costs, second_costs, reference)
        self.crossover.draw_guided_cut(second_costs, first_costs, reference)
        self.assertEqual(used.random(), reference.random())


class TestGuidedRecombination(GuidedCutFixture, unittest.TestCase):
    """Les enfants sur des parents aléatoires de bench_4."""

    def test_children_are_temporal_cuts_at_their_own_guided_cut(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            seed = rng.random()
            children = self.crossover.recombine((first, second), random.Random(seed))
            replay = random.Random(seed)
            first_costs, second_costs = self.crossover.period_costs(first), self.crossover.period_costs(second)
            first_cut = self.crossover.draw_guided_cut(first_costs, second_costs, replay)
            second_cut = self.crossover.draw_guided_cut(second_costs, first_costs, replay)
            self.assertEqual(children, (self.temporal.cut_genomes(first, second, first_cut),
                                        self.temporal.cut_genomes(second, first, second_cut)))

    def test_drawn_cuts_are_among_the_best_for_each_child(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            first_costs, second_costs = self.crossover.period_costs(first), self.crossover.period_costs(second)
            first_scores = self.crossover.cut_scores(first_costs, second_costs)
            second_scores = self.crossover.cut_scores(second_costs, first_costs)
            replay = random.Random(SEED)
            first_cut = self.crossover.draw_guided_cut(first_costs, second_costs, replay)
            second_cut = self.crossover.draw_guided_cut(second_costs, first_costs, replay)
            self.assertLessEqual(first_scores[first_cut], sorted(first_scores.values())[CANDIDATE_COUNT - 1])
            self.assertLessEqual(second_scores[second_cut], sorted(second_scores.values())[CANDIDATE_COUNT - 1])

    def test_period_costs_are_those_of_the_evaluator(self) -> None:
        genome = self.generator.random_genome(random.Random(SEED))
        expected = self.evaluator.period_costs(self.encoding.decode(genome))
        self.assertTrue(np.array_equal(self.crossover.period_costs(genome), expected))

    def test_aligned_variant_cuts_the_aligned_second_parent(self) -> None:
        first, second = self.parents(random.Random(SEED))
        aligned = self.aligned_crossover.alignment.aligned(first, second)
        self.assertEqual(self.aligned_crossover.recombine((first, second), random.Random(SEED)),
                         self.crossover.recombine((first, aligned), random.Random(SEED)))

    def test_children_keep_the_genome_length(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            for child in self.crossover.recombine((first, second), rng):
                self.assertEqual(len(child), len(first))

    def test_the_same_random_state_gives_the_same_children(self) -> None:
        first, second = self.parents(random.Random(SEED))
        self.assertEqual(self.crossover.recombine((first, second), random.Random(SEED)),
                         self.crossover.recombine((first, second), random.Random(SEED)))

    def test_parents_are_not_modified(self) -> None:
        first, second = self.parents(random.Random(SEED))
        first_copy, second_copy = tuple(first), tuple(second)
        self.crossover.recombine((first, second), random.Random(SEED))
        self.assertEqual((first, second), (first_copy, second_copy))


class TestGuidedContract(GuidedCutFixture, unittest.TestCase):

    def test_takes_two_parents_and_the_block_encoding(self) -> None:
        self.assertEqual(self.crossover.parent_count(), OperatorDefaults.CROSSOVER_PARENT_COUNT)
        self.assertTrue(GuidedCutCrossover.is_compatible_with(self.encoding))

    def test_zero_candidates_is_rejected(self) -> None:
        with self.assertRaises(InvalidOperatorParameterError) as context:
            GuidedCutCrossover(self.instance, candidate_count=0)
        self.assertIn(GuidedCutCrossover.__name__, str(context.exception))
        self.assertIn("0", str(context.exception))

    def test_non_boolean_align_is_rejected(self) -> None:
        with self.assertRaises(InvalidOperatorParameterError) as context:
            GuidedCutCrossover(self.instance, align="non")
        self.assertIn(GuidedCutCrossover.__name__, str(context.exception))

    def test_wrong_parent_count_is_rejected(self) -> None:
        genome = self.generator.random_genome(random.Random(SEED))
        with self.assertRaises(WrongParentCountError) as context:
            self.crossover.recombine((genome,) * THREE_PARENTS, random.Random(SEED))
        self.assertIn(GuidedCutCrossover.__name__, str(context.exception))

    def test_parents_of_different_lengths_are_rejected(self) -> None:
        first, second = self.parents(random.Random(SEED))
        with self.assertRaises(ParentLengthMismatchError) as context:
            self.crossover.recombine((first, second[:-SHORTER_BY]), random.Random(SEED))
        self.assertIn(GuidedCutCrossover.__name__, str(context.exception))

    def test_catalog_builds_the_crossover_with_its_parameters(self) -> None:
        context = BuildContext(instance=self.instance, encoding=self.encoding)
        crossover = CROSSOVER_FACTORIES[StrategyNames.GUIDED_CUT](context, candidate_count=CANDIDATE_COUNT,
                                                                  align=False)
        self.assertIsInstance(crossover, GuidedCutCrossover)
        self.assertEqual((crossover.candidate_count, crossover.align), (CANDIDATE_COUNT, False))

    def test_catalog_defaults(self) -> None:
        context = BuildContext(instance=self.instance, encoding=self.encoding)
        crossover = CROSSOVER_FACTORIES[StrategyNames.GUIDED_CUT](context)
        self.assertEqual(crossover.candidate_count, OperatorDefaults.GUIDED_CUT_CANDIDATE_COUNT)


if __name__ == "__main__":
    unittest.main()
