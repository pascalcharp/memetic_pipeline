"""Tests du mélange de mutations (``MixedMutation``, étape 10i).

Tests écrits par Claude. Sans MiniZinc. Les génomes sont tirés selon la loi de l'initialisation sur bench_4.
"""

import random
import unittest
from collections import Counter

from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding, BlockGenome
from src.ga.initialization import RandomBlockInitializer
from src.ga.operators import (
    ActivityMutation,
    InvalidOperatorParameterError,
    MixedMutation,
    Mutation,
    ShiftStartMutation,
)
from src.memetic.catalog import (
    MUTATION_FACTORIES,
    BuildContext,
    InvalidMixedCrossoverError,
    StrategyNames,
)
from src.ga.registry import UnknownOperatorError
from src.utils.io import load_instance

SEED: int = 2026
DRAW_COUNT: int = 4000
BENCH_FILE: str = "bench_4.json"
# Poids 3 : 1 → la première mutation est tirée trois fois sur quatre.
HEAVY_WEIGHT: float = 3.0
LIGHT_WEIGHT: float = 1.0
EXPECTED_HEAVY_SHARE: float = 0.75
SHARE_TOLERANCE: float = 0.03


class Recorder(Mutation[BlockGenome]):
    """Mutation témoin : rend le génome inchangé et note son nom."""

    def __init__(self, name: str, calls: list[str]) -> None:
        self.name = name
        self.calls = calls

    @classmethod
    def encoding_type(cls):
        return BlockEncoding

    def mutate(self, genome: BlockGenome, rng: random.Random) -> BlockGenome:
        self.calls.append(self.name)
        return genome


class TestMixedMutation(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = load_instance(ProjectPaths.DATA_DIR / BENCH_FILE)
        cls.encoding = BlockEncoding()
        cls.genome = RandomBlockInitializer(cls.instance, cls.encoding).random_genome(random.Random(SEED))

    def test_mutations_are_drawn_according_to_the_weights(self) -> None:
        calls: list[str] = []
        mixed = MixedMutation([Recorder("lourde", calls), Recorder("légère", calls)], [HEAVY_WEIGHT, LIGHT_WEIGHT])
        rng = random.Random(SEED)
        for _ in range(DRAW_COUNT):
            mixed.mutate(self.genome, rng)
        share = Counter(calls)["lourde"] / DRAW_COUNT
        self.assertAlmostEqual(share, EXPECTED_HEAVY_SHARE, delta=SHARE_TOLERANCE)

    def test_result_is_the_drawn_mutation_applied_with_the_same_random_state(self) -> None:
        shift, activity = ShiftStartMutation(self.instance), ActivityMutation(self.instance)
        mixed = MixedMutation([shift, activity], [LIGHT_WEIGHT, LIGHT_WEIGHT])
        for seed in range(20):
            replay = random.Random(seed)
            drawn = mixed.draw(replay)
            self.assertEqual(mixed.mutate(self.genome, random.Random(seed)), drawn.mutate(self.genome, replay))

    def test_the_genome_is_not_modified(self) -> None:
        copy = tuple(self.genome)
        MixedMutation([ShiftStartMutation(self.instance)], [LIGHT_WEIGHT]).mutate(self.genome, random.Random(SEED))
        self.assertEqual(self.genome, copy)

    def test_no_mutation_is_rejected(self) -> None:
        with self.assertRaises(InvalidOperatorParameterError) as context:
            MixedMutation([], [])
        self.assertIn(MixedMutation.__name__, str(context.exception))

    def test_weights_must_match_and_be_positive(self) -> None:
        shift = ShiftStartMutation(self.instance)
        for weights in ([LIGHT_WEIGHT, LIGHT_WEIGHT], [0.0], [-LIGHT_WEIGHT]):
            with self.subTest(weights=weights):
                with self.assertRaises(InvalidOperatorParameterError) as context:
                    MixedMutation([shift], weights)
                self.assertIn(str(weights), str(context.exception))

    def test_component_must_handle_block_genomes(self) -> None:
        class OtherEncodingMutation(Recorder):
            @classmethod
            def encoding_type(cls):
                return type("AutreEncodage", (), {})

        with self.assertRaises(InvalidOperatorParameterError) as context:
            MixedMutation([OtherEncodingMutation("autre", [])], [LIGHT_WEIGHT])
        self.assertIn("OtherEncodingMutation", str(context.exception))


class TestMixedMutationCatalog(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.context = BuildContext(instance=load_instance(ProjectPaths.DATA_DIR / BENCH_FILE), encoding=BlockEncoding())

    def test_catalog_builds_the_components_and_weights(self) -> None:
        mixed = MUTATION_FACTORIES[StrategyNames.MIXED](self.context, mutations=[
            {"name": StrategyNames.SHIFT_START, "weight": HEAVY_WEIGHT},
            {"name": StrategyNames.ACTIVITY, "weight": LIGHT_WEIGHT},
        ])
        self.assertIsInstance(mixed, MixedMutation)
        self.assertEqual([type(m) for m in mixed.mutations], [ShiftStartMutation, ActivityMutation])
        self.assertEqual(mixed.weights, (HEAVY_WEIGHT, LIGHT_WEIGHT))

    def test_entry_without_weight_names_its_position_and_role(self) -> None:
        with self.assertRaises(InvalidMixedCrossoverError) as context:
            MUTATION_FACTORIES[StrategyNames.MIXED](self.context, mutations=[
                {"name": StrategyNames.SHIFT_START, "weight": LIGHT_WEIGHT}, {"name": StrategyNames.ACTIVITY},
            ])
        self.assertIn("2", str(context.exception))
        self.assertIn("mutation", str(context.exception))

    def test_a_crossover_name_is_not_a_mutation(self) -> None:
        with self.assertRaises(UnknownOperatorError):
            MUTATION_FACTORIES[StrategyNames.MIXED](self.context, mutations=[
                {"name": StrategyNames.TEMPORAL_CUT, "weight": LIGHT_WEIGHT},
            ])


if __name__ == "__main__":
    unittest.main()
