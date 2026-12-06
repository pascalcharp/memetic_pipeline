"""Tests de la structure par âge (étape 10i, d'après ALPS) : ``Individu.birth``, ``AgeLayeredSurvivorSelector``,
immigrants du moteur (``MemeticConfig.immigrant_count``) et réglages de l'assemblage.

Tests écrits par Claude. Sans MiniZinc : les exécutions sont des GA seuls (``local_search = False``) sur bench_1.
"""

import dataclasses
import random
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path

from experiments.drivers.run_experiment import settings_from
from src.config import ProjectPaths
from src.ga.individual import Individu
from src.ga.selection import AgeLayeredTournamentSelector, InvalidSelectionParameterError, TournamentSelector
from src.ga.population import (
    AgeLayeredSurvivorSelector,
    InvalidPopulationParameterError,
    PlusSurvivorSelector,
    PopulationDefaults,
)
from src.memetic.assembly import AssemblySettings, build_block_memetic_config
from src.memetic.catalog import BuildContext, StrategyCatalog, StrategyChoice, StrategyNames, StrategyRoles
from src.memetic.config import InvalidMemeticConfigError
from src.ga.chromosome import BlockEncoding
from src.memetic.engine import Memetic
from src.observability.collectors import MetricCollector
from src.observability.events import GenerationEnded, IndividualCreated, Origins
from src.observability.hub import ObservationHub
from src.utils.io import load_instance
from tests.fixtures import cost_with_total
from tests.test_pairing import base_horaire

INSTANCE_FILE: str = "bench_1.json"
SEED: int = 3
MAX_AGE: int = 5
YOUNG_SLOTS: int = 2
NOW: int = 10
GA_SETTINGS = AssemblySettings(population_size=10, crossover_count=3, mutation_count=2, generations=6,
                               local_search=False, initial_local_search=False, master_seed=SEED)
IMMIGRANTS: int = 3


def member(label: str, total: int, birth: int) -> Individu[str]:
    """Individu évalué dont le génome est une étiquette."""
    return Individu(genome=label, horaire=base_horaire(), cost=cost_with_total(total), birth=birth)


def labels(population) -> list[str]:
    return [individu.genome for individu in population]


class TestBirth(unittest.TestCase):

    def test_givenTwoBirths_whenComparing_thenSameIndividualAndSameHash(self) -> None:
        old, young = member("a", 5, 0), member("a", 5, 9)
        self.assertEqual(old, young)
        self.assertEqual(hash(old), hash(young))

    def test_givenWithBirth_whenCopying_thenOnlyTheBirthChanges(self) -> None:
        original = member("a", 5, 0)
        copy = original.with_birth(7)
        self.assertEqual((copy.birth, original.birth), (7, 0))
        self.assertEqual((copy.genome, copy.cost), (original.genome, original.cost))

    def test_givenDefault_whenCreated_thenBornAtGenerationZero(self) -> None:
        self.assertEqual(Individu(genome="a", horaire=base_horaire()).birth, 0)


class TestAgeLayeredParameters(unittest.TestCase):

    def test_givenInvalidYoungSlots_whenCreate_thenErrorNamingTheValue(self) -> None:
        for value in (0, -1, True, 2.0):
            with self.subTest(value=value):
                with self.assertRaises(InvalidPopulationParameterError) as context:
                    AgeLayeredSurvivorSelector(value)
                self.assertIn(repr(value), str(context.exception))

    def test_givenInvalidMaxAge_whenCreate_thenErrorNamingTheValue(self) -> None:
        for value in (0, False, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(InvalidPopulationParameterError) as context:
                    AgeLayeredSurvivorSelector(YOUNG_SLOTS, value)
                self.assertIn(repr(value), str(context.exception))


class TestAgeLayeredSelection(unittest.TestCase):

    def setUp(self) -> None:
        self.selector = AgeLayeredSurvivorSelector(YOUNG_SLOTS, MAX_AGE)
        self.rng = random.Random(0)

    def test_givenBetterOldIndividuals_whenSelect_thenYoungSlotsAreKept(self) -> None:
        population = [member("v1", 1, 0), member("v2", 2, 0), member("v3", 3, 0), member("v4", 4, 0),
                      member("j1", 50, NOW), member("j2", 60, NOW - 1), member("j3", 70, NOW)]
        survivors = self.selector.select_at(population, 4, self.rng, NOW)
        self.assertEqual(labels(survivors), ["v1", "v2", "j1", "j2"])

    def test_givenTheAgeLimit_whenSelect_thenAnIndividualOfMaxAgeIsNotYoung(self) -> None:
        population = [member("v1", 1, 0), member("v2", 2, 0), member("limite", 50, NOW - MAX_AGE),
                      member("juste", 60, NOW - MAX_AGE + 1)]
        self.assertEqual(labels(self.selector.select_at(population, 2, self.rng, NOW)), ["v1", "juste"])

    def test_givenFewerYoungThanSlots_whenSelect_thenTheBestOthersFillTheRest(self) -> None:
        population = [member("v1", 1, 0), member("v2", 2, 0), member("v3", 3, 0), member("j1", 50, NOW)]
        self.assertEqual(labels(self.selector.select_at(population, 3, self.rng, NOW)), ["v1", "v2", "j1"])

    def test_givenYoungAmongTheBest_whenSelect_thenSameAsThePlusSelector(self) -> None:
        population = [member("j1", 1, NOW), member("v1", 2, 0), member("j2", 3, NOW), member("v2", 4, 0),
                      member("v3", 5, 0)]
        plus = PlusSurvivorSelector().select(population, 3, self.rng)
        self.assertEqual(labels(self.selector.select_at(population, 3, self.rng, NOW)), labels(plus))

    def test_givenDuplicates_whenSelect_thenDistinctFirstThenDiscardedCopiesByCost(self) -> None:
        population = [member("a", 1, 0), member("a", 1, 0), member("b", 2, 0), member("j", 9, NOW)]
        self.assertEqual(labels(self.selector.select_at(population, 4, self.rng, NOW)), ["a", "a", "b", "j"])
        self.assertEqual(labels(self.selector.select_at(population, 3, self.rng, NOW)), ["a", "b", "j"])

    def test_givenNoGeneration_whenSelect_thenTheMostRecentBirthIsTheCurrentGeneration(self) -> None:
        population = [member("v1", 1, 0), member("v2", 2, 0), member("j1", 50, NOW)]
        self.assertEqual(labels(self.selector.select(population, 2, self.rng)),
                         labels(self.selector.select_at(population, 2, self.rng, NOW)))

    def test_givenAnySelector_whenSelectAt_thenTheDefaultIsSelect(self) -> None:
        population = [member("v1", 1, 0), member("j1", 50, NOW)]
        plus = PlusSurvivorSelector()
        self.assertEqual(plus.select_at(population, 1, self.rng, NOW), plus.select(population, 1, self.rng))


class TestAgeLayeredTournament(unittest.TestCase):

    def population(self) -> list[Individu[str]]:
        old = [member(f"v{k}", k, 0) for k in range(1, 7)]
        young = [member(f"j{k}", 100 + k, NOW) for k in range(1, 4)]
        return old + young

    def test_givenInvalidParameters_whenCreate_thenErrorNamingTheValue(self) -> None:
        for kwargs, shown in (({"young_share": 1.5}, "1.5"), ({"young_share": -0.1}, "-0.1"),
                              ({"young_share": True}, "True"), ({"max_age": 0}, "0"), ({"max_age": 2.5}, "2.5")):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(InvalidSelectionParameterError) as context:
                    AgeLayeredTournamentSelector(**kwargs)
                self.assertIn(shown, str(context.exception))

    def test_givenOddCount_whenSelect_thenErrorNamingTheCount(self) -> None:
        with self.assertRaises(InvalidSelectionParameterError) as context:
            AgeLayeredTournamentSelector().select(self.population(), 3, random.Random(0))
        self.assertIn("3", str(context.exception))

    def test_givenAllPairsYoung_whenSelect_thenEveryParentIsYoung(self) -> None:
        selector = AgeLayeredTournamentSelector(young_share=1.0, max_age=MAX_AGE)
        parents = selector.select(self.population(), 20, random.Random(SEED))
        self.assertTrue(all(parent.genome.startswith("j") for parent in parents))

    def test_givenNoYoungPair_whenSelect_thenYoungRarelyWinAgainstTheMature(self) -> None:
        selector = AgeLayeredTournamentSelector(size=6, young_share=0.0, max_age=MAX_AGE)
        parents = selector.select(self.population(), 200, random.Random(SEED))
        young_share = sum(parent.genome.startswith("j") for parent in parents) / len(parents)
        self.assertLess(young_share, 0.05)

    def test_givenAShare_whenSelect_thenAboutThatShareOfYoungPairs(self) -> None:
        selector = AgeLayeredTournamentSelector(young_share=0.3, max_age=MAX_AGE)
        parents = selector.select(self.population(), 4000, random.Random(SEED))
        pairs = list(zip(parents[0::2], parents[1::2]))
        young_pairs = sum(first.genome.startswith("j") and second.genome.startswith("j") for first, second in pairs)
        self.assertAlmostEqual(young_pairs / len(pairs), 0.3, delta=0.03)

    def test_givenNoYoung_whenSelect_thenTournamentInTheWholePopulation(self) -> None:
        old = [member(f"v{k}", k, NOW) for k in range(1, 5)]
        selector = AgeLayeredTournamentSelector(young_share=1.0, max_age=MAX_AGE)
        # Tous nés à la même génération : tous jeunes ; la couche jeune est toute la population.
        self.assertEqual(len(selector.select(old, 4, random.Random(0))), 4)

    def test_givenCatalog_whenCreate_thenTournamentSizeFromTheContextAndParameters(self) -> None:
        instance = load_instance(ProjectPaths.DATA_DIR / INSTANCE_FILE)
        context = BuildContext(instance, BlockEncoding(), tournament_size=3)
        choice = StrategyChoice(StrategyNames.AGE_LAYERED_TOURNAMENT, {"young_share": 0.4, "max_age": 7})
        selector = StrategyCatalog().create(StrategyRoles.PARENT_SELECTOR, choice, context)
        self.assertIsInstance(selector, AgeLayeredTournamentSelector)
        self.assertEqual((selector.tournament.size, selector.young_share, selector.max_age), (3, 0.4, 7))
        self.assertIsInstance(selector.tournament, TournamentSelector)


class BirthRecorder(MetricCollector):
    """Note les individus créés (origine, génération, lignée) et les populations de chaque génération."""

    def __init__(self) -> None:
        self.created: list[tuple[str, int, int]] = []
        self.populations: dict[int, tuple[Individu, ...]] = {}

    def on_event(self, event):
        if isinstance(event, IndividualCreated):
            self.created.append((event.origin, event.generation, event.individual.birth))
        elif isinstance(event, GenerationEnded):
            self.populations[event.generation] = tuple(event.population)
        return []


class TestEngineImmigration(unittest.TestCase):

    def run_with(self, settings: AssemblySettings) -> BirthRecorder:
        instance = load_instance(ProjectPaths.DATA_DIR / INSTANCE_FILE)
        recorder = BirthRecorder()
        Memetic(build_block_memetic_config(instance, settings, ObservationHub(collectors=(recorder,)))).run()
        return recorder

    def test_givenImmigrants_whenRun_thenThatManyNewcomersPerGenerationBornThere(self) -> None:
        recorder = self.run_with(replace(GA_SETTINGS, immigrant_count=IMMIGRANTS))
        immigrants = [(generation, birth) for origin, generation, birth in recorder.created
                      if origin == Origins.IMMIGRATION.value]
        self.assertEqual(Counter(generation for generation, _ in immigrants),
                         {generation: IMMIGRANTS for generation in range(1, GA_SETTINGS.generations + 1)})
        self.assertTrue(all(birth == generation for generation, birth in immigrants))

    def test_givenARun_whenChildrenAreBorn_thenTheirLineageIsOneOfThePreviousPopulation(self) -> None:
        recorder = self.run_with(replace(GA_SETTINGS, immigrant_count=IMMIGRANTS, young_slots=YOUNG_SLOTS))
        for origin, generation, birth in recorder.created:
            if origin in (Origins.CROSSOVER.value, Origins.MUTATION.value):
                with self.subTest(origin=origin, generation=generation):
                    previous_births = {individu.birth for individu in recorder.populations[generation - 1]}
                    self.assertIn(birth, previous_births)

    def test_givenNoImmigrant_whenRun_thenNoImmigrationAndEveryoneBornAtZero(self) -> None:
        recorder = self.run_with(GA_SETTINGS)
        self.assertNotIn(Origins.IMMIGRATION.value, {origin for origin, _, _ in recorder.created})
        # Sans restart dans ces 6 générations, toutes les lignées remontent à l'initialisation.
        self.assertEqual({birth for _, _, birth in recorder.created}, {0})

    def test_givenNegativeImmigrantCount_whenRun_thenErrorNamingTheField(self) -> None:
        instance = load_instance(ProjectPaths.DATA_DIR / INSTANCE_FILE)
        config = build_block_memetic_config(instance, GA_SETTINGS)
        with self.assertRaises(InvalidMemeticConfigError) as context:
            Memetic(dataclasses.replace(config, immigrant_count=-1)).run()
        self.assertIn("immigrant_count", str(context.exception))


class TestAssembly(unittest.TestCase):

    def setUp(self) -> None:
        self.instance = load_instance(ProjectPaths.DATA_DIR / INSTANCE_FILE)

    def test_givenDefaults_whenBuilding_thenPlusSelectorAndNoImmigrant(self) -> None:
        config = build_block_memetic_config(self.instance, GA_SETTINGS)
        self.assertIsInstance(config.survivor_selector, PlusSurvivorSelector)
        self.assertEqual(config.immigrant_count, 0)
        self.assertEqual(PopulationDefaults.YOUNG_SLOTS, 0)

    def test_givenYoungSlots_whenBuilding_thenAgeLayeredSelectorWithTheSettings(self) -> None:
        settings = replace(GA_SETTINGS, young_slots=YOUNG_SLOTS, young_max_age=MAX_AGE, immigrant_count=IMMIGRANTS)
        config = build_block_memetic_config(self.instance, settings)
        self.assertIsInstance(config.survivor_selector, AgeLayeredSurvivorSelector)
        self.assertEqual((config.survivor_selector.young_slots, config.survivor_selector.max_age),
                         (YOUNG_SLOTS, MAX_AGE))
        self.assertEqual(config.immigrant_count, IMMIGRANTS)

    def test_givenNegativeYoungSlots_whenBuilding_thenErrorNamingTheValue(self) -> None:
        with self.assertRaises(InvalidPopulationParameterError) as context:
            build_block_memetic_config(self.instance, replace(GA_SETTINGS, young_slots=-2))
        self.assertIn("-2", str(context.exception))

    def test_givenConfigurationSettings_whenRead_thenTheNewKeysAreAccepted(self) -> None:
        settings = settings_from(Path("essai.json"), {"immigrant_count": 5, "young_slots": 30, "young_max_age": 20})
        self.assertEqual((settings.immigrant_count, settings.young_slots, settings.young_max_age), (5, 30, 20))


if __name__ == "__main__":
    unittest.main()
