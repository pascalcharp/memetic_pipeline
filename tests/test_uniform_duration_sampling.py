"""Tests du tirage uniforme des structures de quart (``DurationSampling.UNIFORM``, étape 10i).

Tests écrits par Claude. Sans MiniZinc. L'ensemble des structures valides (début et quatre durées) de bench_4 est
énuméré et vérifié avec ``FeasibilityChecker`` ; le tirage uniforme doit en couvrir toutes les durées totales dans la
bonne proportion, et ne jamais en sortir.
"""

import itertools
import math
import random
import unittest
from collections import Counter
from dataclasses import replace

from src.config import ProjectPaths
from src.ga.chromosome import ActivityBlock, BlockEncoding, BlockGene
from src.ga.initialization import (
    DurationSampling,
    InvalidDurationSamplingError,
    RandomBlockInitializer,
)
from src.memetic.assembly import AssemblyDefaults, AssemblySettings, build_block_memetic_config
from src.model.feasibility import FeasibilityChecker
from src.model.shift_rules import ShiftStructure
from src.utils.io import load_instance

SEED: int = 2026
BENCH_FILE: str = "bench_4.json"
DRAW_COUNT: int = 20000
FEASIBILITY_DRAWS: int = 3000
SHARE_TOLERANCE: float = 0.012
# Une répartition de 2 périodes de surplus entre 4 blocs : C(5, 3) = 10 répartitions, chacune environ 1/10.
SMALL_SURPLUS: int = 2
SMALL_SPLIT_COUNT: int = 10
SPLIT_DRAWS: int = 5000
SPLIT_TOLERANCE: float = 0.02
ACTIVITY_FOR_ENUMERATION: int = 1


def structure_of(gene: BlockGene) -> tuple[int, tuple[int, ...]]:
    return gene.start, tuple(block.duration for block in gene.blocks)


class UniformSamplingFixture:

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = load_instance(ProjectPaths.DATA_DIR / BENCH_FILE)
        cls.encoding = BlockEncoding()
        cls.checker = FeasibilityChecker(cls.instance)
        cls.uniform = RandomBlockInitializer(cls.instance, cls.encoding, duration_sampling=DurationSampling.UNIFORM)
        cls.reference = RandomBlockInitializer(cls.instance, cls.encoding)
        cls.valid = cls.enumerate_valid_structures()

    @classmethod
    def enumerate_valid_structures(cls) -> set[tuple[int, tuple[int, ...]]]:
        """Toutes les structures (début, durées) sans violation, pour les durées totales de l'initialiseur."""
        minimum_total, maximum_total = cls.uniform.total_duration_bounds()
        minimum = ShiftStructure.MIN_ACTIVITY_DURATION
        valid: set[tuple[int, tuple[int, ...]]] = set()
        for start in range(cls.instance.first_useful_period, cls.instance.last_useful_period + 1):
            for durations in itertools.product(range(minimum, maximum_total - 3 * minimum + 1), repeat=4):
                if not minimum_total <= sum(durations) <= maximum_total:
                    continue
                gene = BlockGene(start, tuple(ActivityBlock(ACTIVITY_FOR_ENUMERATION, d) for d in durations))
                if not cls.checker.employee_violations(1, cls.encoding.decode_gene(gene)):
                    valid.add((start, durations))
        return valid


class TestStructureCounts(UniformSamplingFixture, unittest.TestCase):

    def test_counts_match_the_enumeration_of_valid_structures(self) -> None:
        counts = self.uniform.structure_counts()
        by_total = Counter(sum(durations) for _, durations in self.valid)
        self.assertEqual(counts, dict(by_total))

    def test_every_drawn_gene_is_structurally_feasible(self) -> None:
        rng = random.Random(SEED)
        for _ in range(FEASIBILITY_DRAWS):
            gene = self.uniform.random_gene(rng)
            self.assertEqual(self.checker.employee_violations(1, self.encoding.decode_gene(gene)), [])
            self.assertIn(structure_of(gene), self.valid)


class TestUniformLaw(UniformSamplingFixture, unittest.TestCase):

    def test_total_durations_in_proportion_to_their_structures(self) -> None:
        counts = self.uniform.structure_counts()
        overall = sum(counts.values())
        rng = random.Random(SEED)
        drawn = Counter(sum(structure_of(self.uniform.random_gene(rng))[1]) for _ in range(DRAW_COUNT))
        for total, count in counts.items():
            with self.subTest(total=total):
                self.assertAlmostEqual(drawn[total] / DRAW_COUNT, count / overall, delta=SHARE_TOLERANCE)

    def test_split_is_uniform_among_all_splits(self) -> None:
        rng = random.Random(SEED)
        splits = Counter(tuple(RandomBlockInitializer.uniform_split(SMALL_SURPLUS, rng)) for _ in range(SPLIT_DRAWS))
        self.assertEqual(len(splits), SMALL_SPLIT_COUNT)
        self.assertEqual(SMALL_SPLIT_COUNT, math.comb(SMALL_SURPLUS + 3, 3))
        for split, count in splits.items():
            self.assertEqual(sum(split), SMALL_SURPLUS)
            self.assertAlmostEqual(count / SPLIT_DRAWS, 1 / SMALL_SPLIT_COUNT, delta=SPLIT_TOLERANCE)

    def test_unbalanced_structures_are_drawn_unlike_the_reference(self) -> None:
        # Un bloc portant tout le surplus maximal : la référence ne le tire presque jamais.
        minimum_total, maximum_total = self.uniform.total_duration_bounds()
        longest = maximum_total - 3 * ShiftStructure.MIN_ACTIVITY_DURATION
        rng_uniform, rng_reference = random.Random(SEED), random.Random(SEED)
        uniform_hits = sum(max(structure_of(self.uniform.random_gene(rng_uniform))[1]) >= longest - 2
                           for _ in range(DRAW_COUNT))
        reference_hits = sum(max(structure_of(self.reference.random_gene(rng_reference))[1]) >= longest - 2
                             for _ in range(DRAW_COUNT))
        self.assertGreater(uniform_hits, 10 * max(reference_hits, 1))


class TestDurationSamplingOption(UniformSamplingFixture, unittest.TestCase):

    def test_reference_is_the_default_and_unchanged(self) -> None:
        explicit = RandomBlockInitializer(self.instance, self.encoding, duration_sampling=DurationSampling.MULTINOMIAL)
        self.assertEqual(self.reference.random_genome(random.Random(SEED)), explicit.random_genome(random.Random(SEED)))
        self.assertEqual(self.reference.random_gene(random.Random(SEED)),
                         self.reference.multinomial_gene(random.Random(SEED)))

    def test_unknown_sampling_is_rejected_with_its_name(self) -> None:
        with self.assertRaises(InvalidDurationSamplingError) as context:
            RandomBlockInitializer(self.instance, self.encoding, duration_sampling="gaussienne")
        self.assertIn("gaussienne", str(context.exception))

    def test_same_seed_same_genome(self) -> None:
        self.assertEqual(self.uniform.random_genome(random.Random(SEED)), self.uniform.random_genome(random.Random(SEED)))

    def test_assembly_passes_the_setting_to_the_initializer(self) -> None:
        self.assertEqual(AssemblyDefaults.DURATION_SAMPLING, DurationSampling.MULTINOMIAL)
        settings = replace(AssemblySettings(), duration_sampling=DurationSampling.UNIFORM, local_search=False)
        config = build_block_memetic_config(self.instance, settings)
        self.assertEqual(config.initializer.duration_sampling, DurationSampling.UNIFORM)
        self.assertIs(config.restart.initializer, config.initializer)


if __name__ == "__main__":
    unittest.main()
