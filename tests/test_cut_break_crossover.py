"""Tests du témoin du croisement temporel (``CutBreakCrossover``, étape 10i).

Tests écrits par Claude. Sans MiniZinc. Les parents sont des génomes tirés selon la loi de l'initialisation
(``RandomBlockInitializer.random_genome``, structurellement faisables) sur les vraies instances.
"""

import random
import unittest

from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding, BlockGenome
from src.ga.initialization import RandomBlockInitializer
from src.ga.operators import (
    CutBreakCrossover,
    InvalidOperatorParameterError,
    OperatorDefaults,
    ParentLengthMismatchError,
    TemporalCutCrossover,
    WrongParentCountError,
)
from src.memetic.catalog import CROSSOVER_FACTORIES, BuildContext, StrategyNames
from src.model.feasibility import FeasibilityChecker
from src.model.horaire import HoraireEmploye
from src.model.shift_rules import ModelIndexing
from src.utils.io import ProblemInstance, load_instance

SEED: int = 2026
PAIR_COUNT: int = 60
INSTANCE_EXTENSION: str = ".json"
THREE_PARENTS: int = 3
SHORTER_BY: int = 1
TWO_BREAKS: int = 2
EVERY_SHIFT: int = 100
INVALID_BREAK_COUNT: int = 0
# Un quart faisable de bench_4 (jalons début, pause 1, dîner, pause 2, fin), écrit à la main.
SHIFT: tuple[int, ...] = (5, 11, 18, 27, 36)
ACTIVITIES: tuple[int, ...] = (1, 2, 3, 4)
# Coupe à 20 : le dîner (18) tombe avant, la pause 2 (27) est le premier jalon à 20 ou après ; elle prend la valeur 18.
CUT_INSIDE: int = 20
BROKEN_SHIFT: tuple[int, ...] = (5, 11, 18, 18, 36)
# Coupe à la fin du quart (fin incluse) : la fin prend la valeur de la pause 2.
CUT_AT_END: int = 36
BROKEN_AT_END: tuple[int, ...] = (5, 11, 18, 27, 27)
# Une période où aucun quart ne peut commencer avant : la coupe au tout début de la plage ne chevauche aucun quart.
NO_SHIFT_SPANS: int = 1


def bench(name: str) -> ProblemInstance:
    return load_instance(ProjectPaths.DATA_DIR / (name + INSTANCE_EXTENSION))


def shift(milestones: tuple[int, ...], activities: tuple[int, ...]) -> HoraireEmploye:
    start, break1, lunch, break2, end = milestones
    return HoraireEmploye(start=start, break1=break1, lunch=lunch, break2=break2, end=end, activities=activities)


def milestones_of(schedule: HoraireEmploye) -> tuple[int, ...]:
    return schedule.start, schedule.break1, schedule.lunch, schedule.break2, schedule.end


class CutBreakFixture:
    """Instance, encodage, vérificateur et tirage des parents, communs aux classes de tests."""

    BENCH: str = "bench_4"

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = bench(cls.BENCH)
        cls.encoding = BlockEncoding()
        cls.checker = FeasibilityChecker(cls.instance)
        cls.generator = RandomBlockInitializer(cls.instance, cls.encoding)
        cls.crossover = CutBreakCrossover(cls.instance)

    def parents(self, rng: random.Random) -> tuple[BlockGenome, BlockGenome]:
        return self.generator.random_genome(rng), self.generator.random_genome(rng)

    def broken_employees(self, genome: BlockGenome) -> set[int]:
        """Indices (à partir de 0) des employés structurellement infaisables."""
        violations = self.checker.violations(self.encoding.decode(genome))
        return {violation.employee - ModelIndexing.FIRST_INDEX for violation in violations}


class TestBreakShift(CutBreakFixture, unittest.TestCase):

    def test_the_first_milestone_at_or_after_the_cut_takes_the_previous_value(self) -> None:
        broken = CutBreakCrossover.break_shift(shift(SHIFT, ACTIVITIES), CUT_INSIDE)
        self.assertEqual(milestones_of(broken), BROKEN_SHIFT)
        self.assertEqual(broken.activities, ACTIVITIES)

    def test_a_cut_at_the_last_period_breaks_the_end(self) -> None:
        broken = CutBreakCrossover.break_shift(shift(SHIFT, ACTIVITIES), CUT_AT_END)
        self.assertEqual(milestones_of(broken), BROKEN_AT_END)

    def test_a_broken_shift_is_structurally_infeasible(self) -> None:
        intact = shift(SHIFT, ACTIVITIES)
        self.assertEqual(self.checker.employee_violations(ModelIndexing.FIRST_INDEX, intact), [])
        broken = CutBreakCrossover.break_shift(intact, CUT_INSIDE)
        self.assertNotEqual(self.checker.employee_violations(ModelIndexing.FIRST_INDEX, broken), [])


class TestCutBreakRecombination(CutBreakFixture, unittest.TestCase):

    def test_each_child_is_its_parent_with_one_spanning_shift_broken(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            parents = self.parents(rng)
            seed = rng.random()
            children = self.crossover.recombine(parents, random.Random(seed))
            cut = self.crossover.cutter.draw_cut(random.Random(seed))
            for parent, child in zip(parents, children):
                spanning = self.crossover.spanning_employees(parent, cut)
                changed = {index for index, (gene_parent, gene_child) in enumerate(zip(parent, child))
                           if gene_parent != gene_child}
                self.assertEqual(len(changed), min(OperatorDefaults.BREAK_COUNT, len(spanning)))
                self.assertTrue(changed <= set(spanning))
                self.assertEqual(self.broken_employees(child), changed)

    def test_a_large_break_count_breaks_every_spanning_shift(self) -> None:
        crossover = CutBreakCrossover(self.instance, break_count=EVERY_SHIFT)
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            parent = self.generator.random_genome(rng)
            cut = crossover.cutter.draw_cut(rng)
            child = crossover.broken_copy(parent, cut, rng)
            self.assertEqual(self.broken_employees(child), set(crossover.spanning_employees(parent, cut)))

    def test_two_breaks_break_two_shifts_when_possible(self) -> None:
        crossover = CutBreakCrossover(self.instance, break_count=TWO_BREAKS)
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            parent = self.generator.random_genome(rng)
            cut = crossover.cutter.draw_cut(rng)
            child = crossover.broken_copy(parent, cut, rng)
            expected = min(TWO_BREAKS, len(crossover.spanning_employees(parent, cut)))
            self.assertEqual(len(self.broken_employees(child)), expected)

    def test_a_cut_spanning_no_shift_gives_an_exact_copy(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            parent = self.generator.random_genome(rng)
            self.assertEqual(self.crossover.spanning_employees(parent, NO_SHIFT_SPANS), [])
            self.assertEqual(self.crossover.broken_copy(parent, NO_SHIFT_SPANS, rng), parent)

    def test_the_cut_follows_the_law_of_the_temporal_crossover(self) -> None:
        temporal = TemporalCutCrossover(self.instance)
        self.assertEqual(self.crossover.cutter.draw_cut(random.Random(SEED)), temporal.draw_cut(random.Random(SEED)))

    def test_random_draws_are_the_cut_then_each_child(self) -> None:
        first, second = self.parents(random.Random(SEED))
        used = random.Random(SEED)
        children = self.crossover.recombine((first, second), used)
        reference = random.Random(SEED)
        cut = self.crossover.cutter.draw_cut(reference)
        expected = (self.crossover.broken_copy(first, cut, reference), self.crossover.broken_copy(second, cut, reference))
        self.assertEqual(children, expected)
        self.assertEqual(used.random(), reference.random())

    def test_parents_are_not_modified(self) -> None:
        first, second = self.parents(random.Random(SEED))
        first_copy, second_copy = tuple(first), tuple(second)
        self.crossover.recombine((first, second), random.Random(SEED))
        self.assertEqual(first, first_copy)
        self.assertEqual(second, second_copy)


class TestCutBreakContract(CutBreakFixture, unittest.TestCase):

    def test_returns_two_children_of_the_parents_length(self) -> None:
        first, second = self.parents(random.Random(SEED))
        children = self.crossover.recombine((first, second), random.Random(SEED))
        self.assertEqual(len(children), OperatorDefaults.CROSSOVER_PARENT_COUNT)
        for child in children:
            self.assertEqual(len(child), len(first))

    def test_takes_two_parents_and_the_block_encoding(self) -> None:
        self.assertEqual(self.crossover.parent_count(), OperatorDefaults.CROSSOVER_PARENT_COUNT)
        self.assertTrue(CutBreakCrossover.is_compatible_with(self.encoding))

    def test_wrong_parent_count_is_rejected(self) -> None:
        genome = self.generator.random_genome(random.Random(SEED))
        with self.assertRaises(WrongParentCountError) as context:
            self.crossover.recombine((genome,) * THREE_PARENTS, random.Random(SEED))
        self.assertIn(CutBreakCrossover.__name__, str(context.exception))

    def test_parents_of_different_lengths_are_rejected(self) -> None:
        first, second = self.parents(random.Random(SEED))
        with self.assertRaises(ParentLengthMismatchError) as context:
            self.crossover.recombine((first, second[:-SHORTER_BY]), random.Random(SEED))
        self.assertIn(CutBreakCrossover.__name__, str(context.exception))

    def test_a_break_count_below_one_is_rejected(self) -> None:
        with self.assertRaises(InvalidOperatorParameterError) as context:
            CutBreakCrossover(self.instance, break_count=INVALID_BREAK_COUNT)
        self.assertIn(str(INVALID_BREAK_COUNT), str(context.exception))

    def test_catalog_builds_the_witness_with_its_parameter(self) -> None:
        context = BuildContext(instance=self.instance, encoding=self.encoding)
        crossover = CROSSOVER_FACTORIES[StrategyNames.CUT_BREAK](context, break_count=TWO_BREAKS)
        self.assertIsInstance(crossover, CutBreakCrossover)
        self.assertEqual(crossover.break_count, TWO_BREAKS)


if __name__ == "__main__":
    unittest.main()
