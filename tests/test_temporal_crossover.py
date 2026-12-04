"""Tests du croisement temporel (``TemporalCutCrossover``, étape 10i), à une coupe et à deux coupes.

Tests écrits par Claude. Sans MiniZinc. Les parents sont des génomes tirés selon la loi de l'initialisation
(``RandomBlockInitializer.random_genome``) sur les vraies instances, ou des permutations de ceux-ci.
"""

import random
import unittest

from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding, BlockGenome
from src.ga.initialization import RandomBlockInitializer
from src.ga.operators import (
    AlignedUniformCrossover,
    InvalidOperatorParameterError,
    JunctionModes,
    OperatorDefaults,
    ParentLengthMismatchError,
    TemporalCutCrossover,
    WrongParentCountError,
)
from src.memetic.catalog import CROSSOVER_FACTORIES, BuildContext, StrategyNames
from src.model.feasibility import FeasibilityChecker
from src.model.horaire import HoraireEmploye
from src.utils.io import ProblemInstance, load_instance

SEED: int = 2026
PAIR_COUNT: int = 60
DRAW_COUNT: int = 500
INSTANCE_EXTENSION: str = ".json"
THREE_PARENTS: int = 3
SHORTER_BY: int = 1
BEFORE_EVERY_PERIOD: int = 0
ACTIVITIES_BEFORE: tuple[int, ...] = (1, 1, 1, 1)
ACTIVITIES_AFTER: tuple[int, ...] = (2, 2, 2, 2)
# Deux quarts faisables de bench_4 (jalons début, pause 1, dîner, pause 2, fin) et des coupes choisies à la main.
SHIFT_BEFORE: tuple[int, ...] = (5, 11, 18, 27, 36)
SHIFT_AFTER: tuple[int, ...] = (9, 14, 22, 31, 40)
CUT_AFTER_LUNCH_BEFORE: int = 20
CUT_BEFORE_START: int = 3
CUT_AFTER_END: int = 37
# Deux coupes : début et pause 1 du premier quart (avant 12), dîner du second (22 < 25), puis pause 2 et fin du
# premier (27 et 36). Les blocs 1 et 2 commencent à des jalons du premier quart, le bloc 3 au dîner du second, le bloc 4
# à la pause 2 du premier.
FIRST_OF_TWO_CUTS: int = 12
SECOND_OF_TWO_CUTS: int = 25
SHIFT_TWO_CUTS: tuple[int, ...] = (5, 11, 22, 27, 36)
ACTIVITIES_TWO_CUTS: tuple[int, ...] = (1, 1, 2, 1)
TWO_CUTS: int = 2
INVALID_CUT_COUNTS: tuple[int, ...] = (0, 3)
UNKNOWN_JUNCTION: str = "soudure"
# Valeurs refusées pour align : un texte JSON mal écrit et un entier.
INVALID_ALIGNS: tuple[object, ...] = ("false", 0)
CUT_COUNTS: tuple[int, ...] = (1, 2)
BENCHES: tuple[str, ...] = ("bench_3", "bench_4", "bench_5")
# Une activité hors du domaine rend un quart structurellement infaisable, quel que soit son découpage.
OUT_OF_DOMAIN_ACTIVITIES: tuple[int, ...] = (99, 99, 99, 99)


def bench(name: str) -> ProblemInstance:
    return load_instance(ProjectPaths.DATA_DIR / (name + INSTANCE_EXTENSION))


def shift(milestones: tuple[int, ...], activities: tuple[int, ...]) -> HoraireEmploye:
    start, break1, lunch, break2, end = milestones
    return HoraireEmploye(start=start, break1=break1, lunch=lunch, break2=break2, end=end, activities=activities)


def shuffled(genome: BlockGenome, rng: random.Random) -> BlockGenome:
    order = list(range(len(genome)))
    rng.shuffle(order)
    return tuple(genome[index] for index in order)


class TemporalCrossoverFixture:
    """Instance, encodage et tirage des parents, communs aux classes de tests."""

    BENCH: str = "bench_4"

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = bench(cls.BENCH)
        cls.encoding = BlockEncoding()
        cls.generator = RandomBlockInitializer(cls.instance, cls.encoding)
        cls.crossover = TemporalCutCrossover(cls.instance)
        cls.alignment = AlignedUniformCrossover(cls.instance)

    def parents(self, rng: random.Random) -> tuple[BlockGenome, BlockGenome]:
        return self.generator.random_genome(rng), self.generator.random_genome(rng)

    def grid(self, genome: BlockGenome) -> list:
        return self.encoding.decode(genome).to_grid(self.instance.period_count).tolist()


class TestShiftCut(TemporalCrossoverFixture, unittest.TestCase):

    def setUp(self) -> None:
        self.before = shift(SHIFT_BEFORE, ACTIVITIES_BEFORE)
        self.after = shift(SHIFT_AFTER, ACTIVITIES_AFTER)

    def test_milestones_before_the_cut_come_from_the_first_shift(self) -> None:
        child = self.crossover.cut_shift(self.before, self.after, CUT_AFTER_LUNCH_BEFORE)
        # Début, pause 1 et dîner du premier quart tombent avant la coupe ; pause 2 et fin viennent du second.
        self.assertEqual((child.start, child.break1, child.lunch), SHIFT_BEFORE[:3])
        self.assertEqual((child.break2, child.end), SHIFT_AFTER[3:])

    def test_each_block_takes_the_activity_of_the_shift_that_gives_its_first_milestone(self) -> None:
        child = self.crossover.cut_shift(self.before, self.after, CUT_AFTER_LUNCH_BEFORE)
        self.assertEqual(child.activities, ACTIVITIES_BEFORE[:3] + ACTIVITIES_AFTER[3:])

    def test_a_cut_before_the_shift_copies_the_second_shift(self) -> None:
        self.assertEqual(self.crossover.cut_shift(self.before, self.after, CUT_BEFORE_START), self.after)

    def test_a_cut_after_the_shift_copies_the_first_shift(self) -> None:
        self.assertEqual(self.crossover.cut_shift(self.before, self.after, CUT_AFTER_END), self.before)


class TestTwoCutShift(TemporalCrossoverFixture, unittest.TestCase):

    def setUp(self) -> None:
        self.before = shift(SHIFT_BEFORE, ACTIVITIES_BEFORE)
        self.after = shift(SHIFT_AFTER, ACTIVITIES_AFTER)

    def test_the_middle_of_the_shift_comes_from_the_second_shift(self) -> None:
        child = self.crossover.cut_shift(self.before, self.after, FIRST_OF_TWO_CUTS, SECOND_OF_TWO_CUTS)
        self.assertEqual((child.start, child.break1, child.lunch, child.break2, child.end), SHIFT_TWO_CUTS)
        self.assertEqual(child.activities, ACTIVITIES_TWO_CUTS)

    def test_cuts_around_the_whole_shift_copy_the_second_shift(self) -> None:
        child = self.crossover.cut_shift(self.before, self.after, CUT_BEFORE_START, CUT_AFTER_END + SHIFT_AFTER[-1])
        self.assertEqual(child, self.after)

    def test_cuts_after_the_shift_copy_the_first_shift(self) -> None:
        child = self.crossover.cut_shift(self.before, self.after, CUT_AFTER_END, CUT_AFTER_END + 1)
        self.assertEqual(child, self.before)

    def test_cuts_before_the_shift_copy_the_first_shift(self) -> None:
        child = self.crossover.cut_shift(self.before, self.after, BEFORE_EVERY_PERIOD, CUT_BEFORE_START)
        self.assertEqual(child, self.before)


class TestTwoCutRecombination(TemporalCrossoverFixture, unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.two_cuts = TemporalCutCrossover(cls.instance, cut_count=TWO_CUTS)

    def test_two_distinct_increasing_cuts_in_the_useful_range(self) -> None:
        rng = random.Random(SEED)
        firsts, seconds = set(), set()
        for _ in range(DRAW_COUNT):
            first_cut, second_cut = self.two_cuts.draw_cuts(rng)
            self.assertLess(first_cut, second_cut)
            firsts.add(first_cut)
            seconds.add(second_cut)
        self.assertEqual(min(firsts), self.instance.first_useful_period + OperatorDefaults.CUT_MARGIN)
        self.assertEqual(max(seconds), self.instance.last_useful_period)

    def test_a_second_cut_after_every_period_gives_the_single_cut(self) -> None:
        rng = random.Random(SEED)
        after_every_period = self.instance.period_count + 1
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            cut = self.crossover.draw_cut(rng)
            self.assertEqual(self.two_cuts.cut_genomes(first, second, cut, after_every_period),
                             self.crossover.cut_genomes(first, second, cut))

    def test_children_are_the_two_cuts_of_the_aligned_parents(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            seed = rng.random()
            children = self.two_cuts.recombine((first, second), random.Random(seed))
            cuts = self.two_cuts.draw_cuts(random.Random(seed))
            aligned = self.alignment.aligned(first, second)
            self.assertEqual(children, (self.two_cuts.cut_genomes(first, aligned, *cuts),
                                        self.two_cuts.cut_genomes(aligned, first, *cuts)))

    def test_parents_equal_up_to_the_order_of_employees_give_copies(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            genome = self.generator.random_genome(rng)
            for child in self.two_cuts.recombine((genome, shuffled(genome, rng)), rng):
                self.assertEqual(self.grid(child), self.grid(genome))

    def test_the_same_random_state_gives_the_same_children(self) -> None:
        first, second = self.parents(random.Random(SEED))
        self.assertEqual(self.two_cuts.recombine((first, second), random.Random(SEED)),
                         self.two_cuts.recombine((first, second), random.Random(SEED)))


class TestCleanJunction(TemporalCrossoverFixture, unittest.TestCase):
    """Raccord propre (``junction = "clean"``)."""

    def clean(self, instance: ProblemInstance, cut_count: int) -> TemporalCutCrossover:
        return TemporalCutCrossover(instance, cut_count=cut_count, junction=JunctionModes.CLEAN)

    def test_children_of_feasible_parents_are_structurally_feasible(self) -> None:
        for name in BENCHES:
            instance = bench(name)
            generator = RandomBlockInitializer(instance, self.encoding)
            checker = FeasibilityChecker(instance)
            for cut_count in CUT_COUNTS:
                with self.subTest(bench=name, cut_count=cut_count):
                    crossover = self.clean(instance, cut_count)
                    rng = random.Random(SEED)
                    for _ in range(PAIR_COUNT):
                        parents = generator.random_genome(rng), generator.random_genome(rng)
                        for child in crossover.recombine(parents, rng):
                            self.assertTrue(checker.is_feasible(self.encoding.decode(child)))

    def test_a_feasible_free_junction_is_kept(self) -> None:
        free = TemporalCutCrossover(self.instance)
        clean = self.clean(self.instance, OperatorDefaults.MIN_CUT_COUNT)
        rng = random.Random(SEED)
        kept = 0
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            cut = free.draw_cut(rng)
            for gene_first, gene_second in zip(first, second):
                before, after = self.encoding.decode_gene(gene_first), self.encoding.decode_gene(gene_second)
                free_shift = free.cut_shift(before, after, cut)
                if free.is_feasible_shift(free_shift):
                    kept += 1
                    self.assertEqual(clean.cut_shift(before, after, cut), free_shift)
        self.assertGreater(kept, 0)

    def test_an_infeasible_free_junction_becomes_the_closest_feasible_one(self) -> None:
        clean = self.clean(self.instance, OperatorDefaults.MIN_CUT_COUNT)
        rng = random.Random(SEED)
        repaired = 0
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            cut = clean.draw_cut(rng)
            for gene_first, gene_second in zip(first, second):
                before, after = self.encoding.decode_gene(gene_first), self.encoding.decode_gene(gene_second)
                free_segments = clean.free_segments(before, after, cut)
                if clean.is_feasible_shift(clean.shift_from_segments(before, after, free_segments)):
                    continue
                repaired += 1
                chosen = clean.cut_shift(before, after, cut)
                self.assertTrue(clean.is_feasible_shift(chosen))
                # Aucun découpage faisable ne change de parent moins de jalons que celui choisi.
                changes = self.changes_of(clean, before, after, free_segments, chosen)
                for segments in self.all_segmentations(len(free_segments), OperatorDefaults.MIN_CUT_COUNT):
                    candidate = clean.shift_from_segments(before, after, segments)
                    if clean.is_feasible_shift(candidate):
                        self.assertGreaterEqual(self.source_changes(segments, free_segments), changes)
        self.assertGreater(repaired, 0)

    def test_parents_with_no_feasible_segmentation_keep_the_free_junction(self) -> None:
        clean = self.clean(self.instance, OperatorDefaults.MIN_CUT_COUNT)
        before = shift(SHIFT_BEFORE, OUT_OF_DOMAIN_ACTIVITIES)
        after = shift(SHIFT_AFTER, OUT_OF_DOMAIN_ACTIVITIES)
        free = TemporalCutCrossover(self.instance)
        self.assertEqual(clean.cut_shift(before, after, CUT_AFTER_LUNCH_BEFORE),
                         free.cut_shift(before, after, CUT_AFTER_LUNCH_BEFORE))

    def test_the_clean_junction_uses_the_same_random_draws(self) -> None:
        first, second = self.parents(random.Random(SEED))
        free_rng = random.Random(SEED)
        clean_rng = random.Random(SEED)
        TemporalCutCrossover(self.instance).recombine((first, second), free_rng)
        self.clean(self.instance, OperatorDefaults.MIN_CUT_COUNT).recombine((first, second), clean_rng)
        self.assertEqual(free_rng.random(), clean_rng.random())

    @staticmethod
    def all_segmentations(length: int, cut_count: int) -> list[tuple[int, ...]]:
        """Toutes les suites croissantes de numéros de segment, une par jalon."""
        segmentations: list[tuple[int, ...]] = [()]
        for _ in range(length):
            segmentations = [prefix + (segment,) for prefix in segmentations
                             for segment in range(cut_count + 1) if not prefix or segment >= prefix[-1]]
        return segmentations

    @staticmethod
    def source_changes(segments: tuple[int, ...], free_segments: tuple[int, ...]) -> int:
        parent_count = OperatorDefaults.CROSSOVER_PARENT_COUNT
        return sum(segment % parent_count != free % parent_count for segment, free in zip(segments, free_segments))

    def changes_of(self, crossover: TemporalCutCrossover, before: HoraireEmploye, after: HoraireEmploye,
                   free_segments: tuple[int, ...], chosen: HoraireEmploye) -> int:
        """Nombre de jalons changés de parent par le découpage qui donne ``chosen`` (le moins coûteux s'il y en a
        plusieurs)."""
        return min(self.source_changes(segments, free_segments)
                   for segments in self.all_segmentations(len(free_segments), OperatorDefaults.MIN_CUT_COUNT)
                   if crossover.shift_from_segments(before, after, segments) == chosen)


class TestTemporalRecombination(TemporalCrossoverFixture, unittest.TestCase):

    def test_the_cut_lies_in_the_useful_range_with_both_sides_non_empty(self) -> None:
        rng = random.Random(SEED)
        cuts = {self.crossover.draw_cut(rng) for _ in range(DRAW_COUNT)}
        self.assertEqual(min(cuts), self.instance.first_useful_period + OperatorDefaults.CUT_MARGIN)
        self.assertEqual(max(cuts), self.instance.last_useful_period)

    def test_a_cut_before_every_period_gives_the_second_parent(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            self.assertEqual(self.crossover.cut_genomes(first, second, BEFORE_EVERY_PERIOD), second)

    def test_a_cut_after_every_period_gives_the_first_parent(self) -> None:
        rng = random.Random(SEED)
        after_every_period = self.instance.period_count + 1
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            self.assertEqual(self.crossover.cut_genomes(first, second, after_every_period), first)

    def test_children_are_the_two_cuts_of_the_aligned_parents(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            seed = rng.random()
            children = self.crossover.recombine((first, second), random.Random(seed))
            cut = self.crossover.draw_cut(random.Random(seed))
            aligned = self.alignment.aligned(first, second)
            self.assertEqual(children, (self.crossover.cut_genomes(first, aligned, cut),
                                        self.crossover.cut_genomes(aligned, first, cut)))

    def test_parents_equal_up_to_the_order_of_employees_give_copies(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            genome = self.generator.random_genome(rng)
            for child in self.crossover.recombine((genome, shuffled(genome, rng)), rng):
                self.assertEqual(self.grid(child), self.grid(genome))

    def test_only_one_random_draw_per_recombination(self) -> None:
        first, second = self.parents(random.Random(SEED))
        used = random.Random(SEED)
        self.crossover.recombine((first, second), used)
        reference = random.Random(SEED)
        self.crossover.draw_cut(reference)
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


class TestTemporalCrossoverContract(TemporalCrossoverFixture, unittest.TestCase):

    def test_returns_two_children_of_the_parents_length(self) -> None:
        first, second = self.parents(random.Random(SEED))
        children = self.crossover.recombine((first, second), random.Random(SEED))
        self.assertEqual(len(children), OperatorDefaults.CROSSOVER_PARENT_COUNT)
        for child in children:
            self.assertEqual(len(child), len(first))

    def test_takes_two_parents_and_the_block_encoding(self) -> None:
        self.assertEqual(self.crossover.parent_count(), OperatorDefaults.CROSSOVER_PARENT_COUNT)
        self.assertTrue(TemporalCutCrossover.is_compatible_with(self.encoding))

    def test_wrong_parent_count_is_rejected(self) -> None:
        genome = self.generator.random_genome(random.Random(SEED))
        with self.assertRaises(WrongParentCountError) as context:
            self.crossover.recombine((genome,) * THREE_PARENTS, random.Random(SEED))
        self.assertIn(TemporalCutCrossover.__name__, str(context.exception))

    def test_parents_of_different_lengths_are_rejected(self) -> None:
        first, second = self.parents(random.Random(SEED))
        with self.assertRaises(ParentLengthMismatchError) as context:
            self.crossover.recombine((first, second[:-SHORTER_BY]), random.Random(SEED))
        self.assertIn(TemporalCutCrossover.__name__, str(context.exception))

    def test_catalog_builds_the_crossover(self) -> None:
        context = BuildContext(instance=self.instance, encoding=self.encoding)
        crossover = CROSSOVER_FACTORIES[StrategyNames.TEMPORAL_CUT](context)
        self.assertIsInstance(crossover, TemporalCutCrossover)
        self.assertEqual(crossover.cut_count, OperatorDefaults.CUT_COUNT)

    def test_catalog_builds_the_two_cut_crossover(self) -> None:
        context = BuildContext(instance=self.instance, encoding=self.encoding)
        crossover = CROSSOVER_FACTORIES[StrategyNames.TEMPORAL_CUT](context, cut_count=TWO_CUTS)
        self.assertEqual(crossover.cut_count, TWO_CUTS)

    def test_catalog_builds_the_clean_junction(self) -> None:
        context = BuildContext(instance=self.instance, encoding=self.encoding)
        crossover = CROSSOVER_FACTORIES[StrategyNames.TEMPORAL_CUT](context, junction=JunctionModes.CLEAN)
        self.assertEqual(crossover.junction, JunctionModes.CLEAN)
        self.assertEqual(CROSSOVER_FACTORIES[StrategyNames.TEMPORAL_CUT](context).junction, JunctionModes.FREE)

    def test_an_unknown_junction_is_rejected(self) -> None:
        with self.assertRaises(InvalidOperatorParameterError) as context:
            TemporalCutCrossover(self.instance, junction=UNKNOWN_JUNCTION)
        self.assertIn(UNKNOWN_JUNCTION, str(context.exception))

    def test_a_cut_count_other_than_one_or_two_is_rejected(self) -> None:
        for value in INVALID_CUT_COUNTS:
            with self.subTest(cut_count=value):
                with self.assertRaises(InvalidOperatorParameterError) as context:
                    TemporalCutCrossover(self.instance, cut_count=value)
                self.assertIn(str(value), str(context.exception))


if __name__ == "__main__":
    unittest.main()


class TestUnalignedRecombination(TemporalCrossoverFixture, unittest.TestCase):
    """Croisement temporel sans appariement des employés (``align = False``, témoin)."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.unaligned = TemporalCutCrossover(cls.instance, align=False)

    def test_children_are_the_cuts_of_the_parents_in_their_own_order(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            seed = rng.random()
            children = self.unaligned.recombine((first, second), random.Random(seed))
            cut = self.unaligned.draw_cut(random.Random(seed))
            self.assertEqual(children, (self.unaligned.cut_genomes(first, second, cut),
                                        self.unaligned.cut_genomes(second, first, cut)))

    def test_children_differ_from_the_aligned_crossover(self) -> None:
        # Sur des parents aléatoires, l'appariement réordonne presque toujours le second parent.
        rng = random.Random(SEED)
        differing = 0
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            seed = rng.random()
            if (self.unaligned.recombine((first, second), random.Random(seed))
                    != self.crossover.recombine((first, second), random.Random(seed))):
                differing += 1
        self.assertGreater(differing, PAIR_COUNT // 2)

    def test_shuffled_copies_are_not_reassembled(self) -> None:
        # Avec appariement, une copie permutée donne deux copies ; sans appariement, presque jamais.
        rng = random.Random(SEED)
        copies = 0
        for _ in range(PAIR_COUNT):
            genome = self.generator.random_genome(rng)
            children = self.unaligned.recombine((genome, shuffled(genome, rng)), rng)
            copies += sum(self.grid(child) == self.grid(genome) for child in children)
        self.assertLess(copies, PAIR_COUNT)

    def test_the_same_random_draws_as_the_aligned_crossover(self) -> None:
        first, second = self.parents(random.Random(SEED))
        unaligned_rng, aligned_rng = random.Random(SEED), random.Random(SEED)
        self.unaligned.recombine((first, second), unaligned_rng)
        self.crossover.recombine((first, second), aligned_rng)
        self.assertEqual(unaligned_rng.random(), aligned_rng.random())

    def test_two_cuts_without_alignment(self) -> None:
        crossover = TemporalCutCrossover(self.instance, cut_count=TWO_CUTS, align=False)
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            first, second = self.parents(rng)
            seed = rng.random()
            children = crossover.recombine((first, second), random.Random(seed))
            cuts = crossover.draw_cuts(random.Random(seed))
            self.assertEqual(children, (crossover.cut_genomes(first, second, *cuts),
                                        crossover.cut_genomes(second, first, *cuts)))

    def test_default_is_aligned(self) -> None:
        self.assertTrue(self.crossover.align)

    def test_catalog_builds_the_unaligned_crossover(self) -> None:
        context = BuildContext(instance=self.instance, encoding=self.encoding)
        self.assertFalse(CROSSOVER_FACTORIES[StrategyNames.TEMPORAL_CUT](context, align=False).align)
        self.assertTrue(CROSSOVER_FACTORIES[StrategyNames.TEMPORAL_CUT](context).align)

    def test_a_non_boolean_align_is_rejected(self) -> None:
        for value in INVALID_ALIGNS:
            with self.subTest(align=value):
                with self.assertRaises(InvalidOperatorParameterError) as context:
                    TemporalCutCrossover(self.instance, align=value)
                self.assertIn(repr(value), str(context.exception))
