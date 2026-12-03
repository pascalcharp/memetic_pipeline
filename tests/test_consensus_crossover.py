"""Tests du croisement par extrapolation du consensus (``ConsensusCrossover``), du mélange de croisements
(``MixedCrossover``) et de ``Crossover.recombine_focused`` (étape 10i).

Tests écrits par Claude. Sans MiniZinc. Les parents sont des génomes tirés selon la loi de l'initialisation
(``RandomBlockInitializer.random_genome``) sur les vraies instances.
"""

import random
import unittest
from collections import Counter
from collections.abc import Sequence

from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding, BlockGenome, Encoding
from src.ga.initialization import RandomBlockInitializer
from src.ga.operators import (
    AlignedUniformCrossover,
    ConsensusCrossover,
    Crossover,
    FocusedChild,
    InvalidOperatorParameterError,
    MixedCrossover,
    OperatorDefaults,
    ParentLengthMismatchError,
    TemporalCutCrossover,
    UniformGeneCrossover,
    WrongParentCountError,
)
from src.ga.registry import InvalidOperatorParametersError, UnknownOperatorError
from src.memetic.catalog import (
    CROSSOVER_FACTORIES,
    BuildContext,
    InvalidMixedCrossoverError,
    StrategyKeys,
    StrategyNames,
)
from src.memetic.local_search import Release, activity_blocks, milestone_values, window_release
from src.model.horaire import Horaire, HoraireEmploye
from src.model.shift_rules import ModelIndexing
from src.utils.io import ProblemInstance, load_instance

SEED: int = 2026
PAIR_COUNT: int = 60
INSTANCE_EXTENSION: str = ".json"
BENCHES: tuple[str, ...] = ("bench_3", "bench_4", "bench_5")
THREE_PARENTS: int = 3
SHORTER_BY: int = 1
SMALL_TARGET: int = 4
HUGE_TARGET: int = 10_000
INVALID_TARGET: int = 0
# Deux quarts écrits à la main (jalons début, pause 1, dîner, pause 2, fin) : même début, même dîner et même fin,
# activités communes aux blocs 1 et 4.
FIRST_SHIFT: HoraireEmploye = HoraireEmploye(start=5, break1=11, lunch=18, break2=27, end=36, activities=(1, 2, 3, 4))
SECOND_SHIFT: HoraireEmploye = HoraireEmploye(start=5, break1=12, lunch=18, break2=28, end=36, activities=(1, 3, 2, 4))
COMMON_MILESTONES: frozenset[tuple[int, str]] = frozenset({(1, "debut"), (1, "diner"), (1, "fin")})
COMMON_BLOCKS: frozenset[tuple[int, int]] = frozenset({(1, 1), (1, 4)})
# Aucun jalon ni aucune activité en commun avec FIRST_SHIFT.
DISJOINT_SHIFT: HoraireEmploye = HoraireEmploye(start=6, break1=12, lunch=19, break2=28, end=37, activities=(2, 1, 4, 3))
# Mélanges
HEAVY_WEIGHT: float = 3.0
LIGHT_WEIGHT: float = 1.0
NON_POSITIVE_WEIGHTS: tuple[float, ...] = (0.0, -1.0)
DRAW_COUNT: int = 400
# Part attendue du croisement lourd : 3 / 4, à 0,1 près sur 400 tirages.
HEAVY_SHARE: float = 0.75
SHARE_TOLERANCE: float = 0.1


def bench(name: str) -> ProblemInstance:
    return load_instance(ProjectPaths.DATA_DIR / (name + INSTANCE_EXTENSION))


def single(schedule: HoraireEmploye) -> Horaire:
    return Horaire(employees=(schedule,))


class ConsensusFixture:
    """Instance, encodage et tirage des parents, communs aux classes de tests."""

    BENCH: str = "bench_4"

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = bench(cls.BENCH)
        cls.encoding = BlockEncoding()
        cls.generator = RandomBlockInitializer(cls.instance, cls.encoding)
        cls.crossover = ConsensusCrossover(cls.instance)

    def parents(self, rng: random.Random) -> tuple[BlockGenome, BlockGenome]:
        return self.generator.random_genome(rng), self.generator.random_genome(rng)


class TestConsensus(unittest.TestCase):

    def test_consensus_holds_the_variables_with_the_same_value(self) -> None:
        consensus = ConsensusCrossover.consensus(single(FIRST_SHIFT), single(SECOND_SHIFT))
        self.assertEqual(consensus.milestones, COMMON_MILESTONES)
        self.assertEqual(consensus.activities, COMMON_BLOCKS)
        self.assertEqual(consensus.employees, frozenset())

    def test_identical_schedules_agree_everywhere(self) -> None:
        consensus = ConsensusCrossover.consensus(single(FIRST_SHIFT), single(FIRST_SHIFT))
        self.assertEqual(len(consensus.milestones), len(milestone_values(FIRST_SHIFT)))
        self.assertEqual(len(consensus.activities), len(FIRST_SHIFT.activities))

    def test_disjoint_schedules_have_no_consensus(self) -> None:
        consensus = ConsensusCrossover.consensus(single(FIRST_SHIFT), single(DISJOINT_SHIFT))
        self.assertEqual(consensus.freed_variable_count, 0)

    def test_periods_are_milestone_values_then_first_periods_of_blocks(self) -> None:
        consensus = ConsensusCrossover.consensus(single(FIRST_SHIFT), single(SECOND_SHIFT))
        blocks = activity_blocks(FIRST_SHIFT)
        milestones = dict(milestone_values(FIRST_SHIFT))
        expected = [milestones[name] for _, name in sorted(COMMON_MILESTONES)]
        expected += [blocks[block - ModelIndexing.FIRST_INDEX][0] for _, block in sorted(COMMON_BLOCKS)]
        self.assertEqual(ConsensusCrossover.periods_of(single(FIRST_SHIFT), consensus), expected)


class TestConsensusWindow(ConsensusFixture, unittest.TestCase):

    def consensus_of(self, rng: random.Random) -> tuple[Horaire, Release]:
        first, second = self.parents(rng)
        second = AlignedUniformCrossover(self.instance).aligned(first, second)
        first_horaire = self.encoding.decode(first)
        return first_horaire, ConsensusCrossover.consensus(first_horaire, self.encoding.decode(second))

    def test_window_is_a_part_of_the_consensus_within_the_target(self) -> None:
        crossover = ConsensusCrossover(self.instance, target_variables=SMALL_TARGET)
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            horaire, consensus = self.consensus_of(rng)
            center = crossover.draw_center(horaire, consensus, rng)
            window = crossover.window_on(horaire, consensus, center)
            self.assertTrue(window.milestones <= consensus.milestones)
            self.assertTrue(window.activities <= consensus.activities)
            single_period = ConsensusCrossover.consensus_in_window(
                horaire, consensus, center, OperatorDefaults.INITIAL_WINDOW_RADIUS
            )
            self.assertGreater(single_period.freed_variable_count, 0)
            if window != single_period:
                self.assertLessEqual(window.freed_variable_count, SMALL_TARGET)
            self.assertTrue(single_period.milestones <= window.milestones)
            self.assertTrue(single_period.activities <= window.activities)

    def test_window_is_the_largest_within_the_target(self) -> None:
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            horaire, consensus = self.consensus_of(rng)
            center = self.crossover.draw_center(horaire, consensus, rng)
            window = self.crossover.window_on(horaire, consensus, center)
            radius = next(
                radius for radius in range(self.instance.period_count + 1)
                if ConsensusCrossover.consensus_in_window(horaire, consensus, center, radius) == window
            )
            wider = ConsensusCrossover.consensus_in_window(horaire, consensus, center, radius + 1)
            self.assertTrue(wider == window or wider.freed_variable_count > self.crossover.target_variables)

    def test_a_huge_target_frees_the_whole_consensus(self) -> None:
        crossover = ConsensusCrossover(self.instance, target_variables=HUGE_TARGET)
        horaire, consensus = self.consensus_of(random.Random(SEED))
        center = crossover.draw_center(horaire, consensus, random.Random(SEED))
        self.assertEqual(crossover.window_on(horaire, consensus, center), consensus)

    def test_window_matches_window_release_on_the_consensus(self) -> None:
        horaire, consensus = self.consensus_of(random.Random(SEED))
        center = self.crossover.draw_center(horaire, consensus, random.Random(SEED))
        window = window_release(horaire, center, center)
        expected = Release(milestones=window.milestones & consensus.milestones,
                           activities=window.activities & consensus.activities)
        self.assertEqual(ConsensusCrossover.consensus_in_window(horaire, consensus, center, 0), expected)


class TestConsensusRecombination(ConsensusFixture, unittest.TestCase):

    def test_children_are_the_parents_with_a_shared_focus_on_the_consensus(self) -> None:
        for name in BENCHES:
            with self.subTest(bench=name):
                instance = bench(name)
                generator = RandomBlockInitializer(instance, self.encoding)
                crossover = ConsensusCrossover(instance)
                alignment = AlignedUniformCrossover(instance)
                rng = random.Random(SEED)
                for _ in range(PAIR_COUNT):
                    first, second = generator.random_genome(rng), generator.random_genome(rng)
                    children = crossover.recombine_focused((first, second), rng)
                    aligned = alignment.aligned(first, second)
                    self.assertEqual([child.genome for child in children], [first, aligned])
                    self.assertEqual({child.operator for child in children}, {ConsensusCrossover.__name__})
                    focus = children[0].focus
                    self.assertEqual(children[1].focus, focus)
                    consensus = ConsensusCrossover.consensus(self.encoding.decode(first), self.encoding.decode(aligned))
                    if consensus.freed_variable_count == 0:
                        self.assertIsNone(focus)
                        continue
                    self.assertGreater(focus.freed_variable_count, 0)
                    self.assertEqual(focus.employees, frozenset())
                    self.assertTrue(focus.milestones <= consensus.milestones)
                    self.assertTrue(focus.activities <= consensus.activities)

    def test_no_consensus_gives_children_without_focus(self) -> None:
        class NoConsensus(ConsensusCrossover):
            @staticmethod
            def consensus(first: Horaire, second: Horaire) -> Release:
                return Release()

        crossover = NoConsensus(self.instance)
        first, second = self.parents(random.Random(SEED))
        used = random.Random(SEED)
        children = crossover.recombine_focused((first, second), used)
        self.assertEqual([child.focus for child in children], [None, None])
        self.assertEqual(used.random(), random.Random(SEED).random())

    def test_the_only_random_draw_is_the_central_variable(self) -> None:
        first, second = self.parents(random.Random(SEED))
        used = random.Random(SEED)
        children = self.crossover.recombine_focused((first, second), used)
        reference = random.Random(SEED)
        aligned = self.crossover.alignment.aligned(first, second)
        horaire = self.encoding.decode(first)
        consensus = ConsensusCrossover.consensus(horaire, self.encoding.decode(aligned))
        center = self.crossover.draw_center(horaire, consensus, reference)
        self.assertEqual(children[0].focus, self.crossover.window_on(horaire, consensus, center))
        self.assertEqual(used.random(), reference.random())

    def test_recombine_gives_the_genomes_of_recombine_focused(self) -> None:
        first, second = self.parents(random.Random(SEED))
        genomes = self.crossover.recombine((first, second), random.Random(SEED))
        focused = self.crossover.recombine_focused((first, second), random.Random(SEED))
        self.assertEqual(genomes, tuple(child.genome for child in focused))

    def test_parents_are_not_modified(self) -> None:
        first, second = self.parents(random.Random(SEED))
        first_copy, second_copy = tuple(first), tuple(second)
        self.crossover.recombine_focused((first, second), random.Random(SEED))
        self.assertEqual((first, second), (first_copy, second_copy))


class TestConsensusContract(ConsensusFixture, unittest.TestCase):

    def test_takes_two_parents_and_the_block_encoding(self) -> None:
        self.assertEqual(self.crossover.parent_count(), OperatorDefaults.CROSSOVER_PARENT_COUNT)
        self.assertTrue(ConsensusCrossover.is_compatible_with(self.encoding))

    def test_wrong_parent_count_is_rejected(self) -> None:
        genome = self.generator.random_genome(random.Random(SEED))
        with self.assertRaises(WrongParentCountError) as context:
            self.crossover.recombine_focused((genome,) * THREE_PARENTS, random.Random(SEED))
        self.assertIn(ConsensusCrossover.__name__, str(context.exception))

    def test_parents_of_different_lengths_are_rejected(self) -> None:
        first, second = self.parents(random.Random(SEED))
        with self.assertRaises(ParentLengthMismatchError) as context:
            self.crossover.recombine((first, second[:-SHORTER_BY]), random.Random(SEED))
        self.assertIn(ConsensusCrossover.__name__, str(context.exception))

    def test_a_target_below_one_is_rejected(self) -> None:
        with self.assertRaises(InvalidOperatorParameterError) as context:
            ConsensusCrossover(self.instance, target_variables=INVALID_TARGET)
        self.assertIn(str(INVALID_TARGET), str(context.exception))

    def test_catalog_builds_the_crossover_with_its_parameter(self) -> None:
        context = BuildContext(instance=self.instance, encoding=self.encoding)
        crossover = CROSSOVER_FACTORIES[StrategyNames.CONSENSUS](context, target_variables=SMALL_TARGET)
        self.assertIsInstance(crossover, ConsensusCrossover)
        self.assertEqual(crossover.target_variables, SMALL_TARGET)


class TestDefaultRecombineFocused(ConsensusFixture, unittest.TestCase):

    def test_default_gives_the_children_of_recombine_without_focus(self) -> None:
        temporal = TemporalCutCrossover(self.instance)
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            parents = self.parents(rng)
            seed = rng.random()
            used = random.Random(seed)
            focused = temporal.recombine_focused(parents, used)
            reference = random.Random(seed)
            self.assertEqual(tuple(child.genome for child in focused), temporal.recombine(parents, reference))
            self.assertEqual({child.operator for child in focused}, {TemporalCutCrossover.__name__})
            self.assertEqual({child.focus for child in focused}, {None})
            self.assertEqual(used.random(), reference.random())


class OtherEncoding(Encoding[str]):
    """Encodage fictif, pour un croisement qui ne manipule pas les génomes de ``BlockEncoding``."""

    def encode(self, horaire: Horaire) -> str:
        return ""

    def decode(self, genome: str) -> Horaire:
        return Horaire(employees=())


class OtherEncodingCrossover(Crossover[str]):
    """Croisement fictif sur ``OtherEncoding``."""

    @classmethod
    def encoding_type(cls) -> type[Encoding[str]]:
        return OtherEncoding

    def parent_count(self) -> int:
        return OperatorDefaults.CROSSOVER_PARENT_COUNT

    def recombine(self, parents: Sequence[str], rng: random.Random) -> tuple[str, ...]:
        return tuple(parents)


class ThreeParentCrossover(UniformGeneCrossover):
    """Croisement fictif qui attend trois parents."""

    def parent_count(self) -> int:
        return THREE_PARENTS


class TestMixedCrossover(ConsensusFixture, unittest.TestCase):

    def mix(self) -> MixedCrossover:
        return MixedCrossover([TemporalCutCrossover(self.instance), self.crossover], [HEAVY_WEIGHT, LIGHT_WEIGHT])

    def test_draws_crossovers_in_proportion_to_their_weights(self) -> None:
        mix = self.mix()
        rng = random.Random(SEED)
        drawn = Counter(type(mix.draw(rng)).__name__ for _ in range(DRAW_COUNT))
        self.assertAlmostEqual(drawn[TemporalCutCrossover.__name__] / DRAW_COUNT, HEAVY_SHARE, delta=SHARE_TOLERANCE)

    def test_children_come_from_the_drawn_crossover_with_its_name(self) -> None:
        mix = self.mix()
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT):
            parents = self.parents(rng)
            seed = rng.random()
            children = mix.recombine_focused(parents, random.Random(seed))
            reference = random.Random(seed)
            drawn = mix.draw(reference)
            self.assertEqual(children, drawn.recombine_focused(parents, reference))
            self.assertEqual({child.operator for child in children}, {type(drawn).__name__})

    def test_recombine_gives_the_genomes_of_recombine_focused(self) -> None:
        mix = self.mix()
        parents = self.parents(random.Random(SEED))
        genomes = mix.recombine(parents, random.Random(SEED))
        focused = mix.recombine_focused(parents, random.Random(SEED))
        self.assertEqual(genomes, tuple(child.genome for child in focused))

    def test_takes_the_parent_count_of_its_crossovers_and_the_block_encoding(self) -> None:
        self.assertEqual(self.mix().parent_count(), OperatorDefaults.CROSSOVER_PARENT_COUNT)
        self.assertTrue(MixedCrossover.is_compatible_with(self.encoding))

    def test_invalid_mixes_are_rejected(self) -> None:
        temporal = TemporalCutCrossover(self.instance)
        cases = {
            "aucun croisement": ([], []),
            "poids manquant": ([temporal, self.crossover], [LIGHT_WEIGHT]),
            "poids en trop": ([temporal], [LIGHT_WEIGHT, LIGHT_WEIGHT]),
        }
        for weight in NON_POSITIVE_WEIGHTS:
            cases["poids " + str(weight)] = ([temporal, self.crossover], [LIGHT_WEIGHT, weight])
        for label, (crossovers, weights) in cases.items():
            with self.subTest(case=label):
                with self.assertRaises(InvalidOperatorParameterError) as context:
                    MixedCrossover(crossovers, weights)
                self.assertIn(MixedCrossover.__name__, str(context.exception))

    def test_a_crossover_of_another_encoding_is_rejected(self) -> None:
        with self.assertRaises(InvalidOperatorParameterError) as context:
            MixedCrossover([self.crossover, OtherEncodingCrossover()], [LIGHT_WEIGHT, LIGHT_WEIGHT])
        self.assertIn(OtherEncodingCrossover.__name__, str(context.exception))

    def test_crossovers_with_different_parent_counts_are_rejected(self) -> None:
        with self.assertRaises(InvalidOperatorParameterError) as context:
            MixedCrossover([self.crossover, ThreeParentCrossover()], [LIGHT_WEIGHT, LIGHT_WEIGHT])
        self.assertIn(str(THREE_PARENTS), str(context.exception))


class TestMixedCatalog(ConsensusFixture, unittest.TestCase):

    def context(self) -> BuildContext:
        return BuildContext(instance=self.instance, encoding=self.encoding)

    def entry(self, name: str, weight: float, **parameters: object) -> dict:
        entry = {StrategyKeys.NAME: name, StrategyKeys.WEIGHT: weight}
        if parameters:
            entry[StrategyKeys.PARAMETERS] = parameters
        return entry

    def test_catalog_builds_each_crossover_with_its_parameters_and_weight(self) -> None:
        mix = CROSSOVER_FACTORIES[StrategyNames.MIXED](self.context(), crossovers=[
            self.entry(StrategyNames.TEMPORAL_CUT, HEAVY_WEIGHT),
            self.entry(StrategyNames.CONSENSUS, LIGHT_WEIGHT, target_variables=SMALL_TARGET),
        ])
        self.assertIsInstance(mix, MixedCrossover)
        self.assertEqual([type(crossover) for crossover in mix.crossovers], [TemporalCutCrossover, ConsensusCrossover])
        self.assertEqual(mix.crossovers[1].target_variables, SMALL_TARGET)
        self.assertEqual(mix.weights, (HEAVY_WEIGHT, LIGHT_WEIGHT))

    def test_malformed_entries_are_rejected(self) -> None:
        cases = {
            "pas un objet": StrategyNames.CONSENSUS,
            "sans poids": {StrategyKeys.NAME: StrategyNames.CONSENSUS},
            "sans nom": {StrategyKeys.WEIGHT: LIGHT_WEIGHT},
            "clé inconnue": {StrategyKeys.NAME: StrategyNames.CONSENSUS, StrategyKeys.WEIGHT: LIGHT_WEIGHT,
                             "probability": LIGHT_WEIGHT},
        }
        for label, entry in cases.items():
            with self.subTest(case=label):
                with self.assertRaises(InvalidMixedCrossoverError) as context:
                    CROSSOVER_FACTORIES[StrategyNames.MIXED](self.context(), crossovers=[entry])
                self.assertIn(StrategyKeys.WEIGHT, str(context.exception))

    def test_unknown_names_and_parameters_are_rejected(self) -> None:
        with self.assertRaises(UnknownOperatorError):
            CROSSOVER_FACTORIES[StrategyNames.MIXED](self.context(), crossovers=[self.entry("edx", LIGHT_WEIGHT)])
        with self.assertRaises(InvalidOperatorParametersError):
            CROSSOVER_FACTORIES[StrategyNames.MIXED](self.context(), crossovers=[
                self.entry(StrategyNames.CONSENSUS, LIGHT_WEIGHT, width=SMALL_TARGET)
            ])


class TestFocusedChild(unittest.TestCase):

    def test_a_child_has_no_focus_by_default(self) -> None:
        child = FocusedChild(genome=(), operator=ConsensusCrossover.__name__)
        self.assertIsNone(child.focus)


if __name__ == "__main__":
    unittest.main()
