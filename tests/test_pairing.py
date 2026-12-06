"""Tests de l'interdiction de l'inceste ``src/memetic/pairing.py`` (étape 10i).

Tests écrits par Claude. Sans MiniZinc, sauf la dernière classe (exécution réelle sur bench_1) :
    - ``employeewise_distance`` : la distance sans appariement des employés ;
    - ``DistantPairSelector`` : validation des paramètres ; choix du second parent avec un sélecteur scripté (premier
      candidat assez éloigné, repli sur le plus éloigné, égalité, nombre de tirages) ; ``min_distance = 0`` redonne
      le tournoi ; distance avec ou sans appariement ; totaux publiés à chaque génération ;
    - catalogue : rôle ``parent_selector``, ``tournament`` par défaut, ``distant_pairs`` abonné au hub ;
    - exécution réelle : les totaux arrivent dans le fichier de résultats.
"""

import json
import random
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path
from unittest import mock

from experiments.drivers.run_experiment import ConfigKeys, ResultKeys, main
from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding
from src.ga.individual import Individu
from src.ga.registry import InvalidOperatorParametersError
from src.ga.selection import EmptyPopulationError, ParentSelector, TournamentSelector, check_selectable
from src.memetic.catalog import (
    BuildContext,
    CatalogDefaults,
    MissingBuildContextError,
    StrategyCatalog,
    StrategyChoice,
    StrategyChoices,
    StrategyKeys,
    StrategyNames,
    StrategyRoles,
)
from src.memetic.pairing import (
    DistantPairSelector,
    InvalidPairingParameterError,
    PairingDefaults,
    PairingFields,
    PairingRecordNames,
    employeewise_distance,
)
from src.model.distance import schedule_distance
from src.model.horaire import Horaire
from src.observability.events import GenerationEnded, IndividualCreated, RunStarted
from src.observability.hub import ObservationHub
from src.observability.sinks import MemorySink
from src.utils.io import load_instance
from tests import test_run_experiment as run_experiment_tests
from tests.fixtures import cost_with_total
from tests.test_catalog import FEASIBLE_BENCH_3

INSTANCE_FILE: str = "bench_3.json"
PERIODS: int = 48
SEED: int = 11
TOURNAMENT_SIZE: int = 2
PAIR_COUNT: int = 3
REPRODUCIBILITY_RUNS: int = 2
SMALL_SHIFT: int = 1
LARGE_SHIFT: int = 4
SHIFTED_EMPLOYEE: int = 0
UNREACHABLE_DISTANCE: float = 1.0
PERMUTATION: tuple[int, ...] = (5, 4, 3, 2, 1, 0)
MILESTONES: tuple[str, ...] = ("debut", "pause1", "diner", "pause2", "fin")


def variables_with_start(employee: int, shift: int) -> dict[str, list]:
    """Les variables de ``FEASIBLE_BENCH_3``, avec le quart de ``employee`` décalé de ``shift`` périodes."""
    copy = {name: list(column) for name, column in FEASIBLE_BENCH_3.items()}
    for name in MILESTONES:
        copy[name][employee] += shift
    return copy


def permuted_variables(order: Sequence[int]) -> dict[str, list]:
    """Les mêmes employés que ``FEASIBLE_BENCH_3``, dans l'ordre ``order``."""
    return {name: [column[index] for index in order] for name, column in FEASIBLE_BENCH_3.items()}


def base_horaire() -> Horaire:
    return Horaire.from_model_variables(FEASIBLE_BENCH_3)


def shifted_horaire(shift: int) -> Horaire:
    return Horaire.from_model_variables(variables_with_start(SHIFTED_EMPLOYEE, shift))


def permuted_horaire() -> Horaire:
    return Horaire.from_model_variables(permuted_variables(PERMUTATION))


def individual(label: str, horaire: Horaire, total: int = 10) -> Individu[str]:
    """Individu évalué ; le génome est une étiquette, pour reconnaître l'individu tiré."""
    return Individu(genome=label, horaire=horaire, cost=cost_with_total(total))


class ScriptedSelector(ParentSelector[str]):
    """Faux sélecteur : rend, à chaque appel, les individus suivants du script (sans regarder ``rng``), et note le
    nombre demandé à chaque appel."""

    def __init__(self, script: Sequence[Individu[str]]) -> None:
        self.script = list(script)
        self.position = 0
        self.requested: list[int] = []

    def select(self, population: Sequence[Individu[str]], count: int, rng: random.Random) -> tuple[Individu[str], ...]:
        check_selectable(population, count)
        self.requested.append(count)
        chosen = tuple(self.script[self.position:self.position + count])
        self.position += count
        return chosen


class TestEmployeewiseDistance(unittest.TestCase):

    def test_givenIdenticalSchedules_whenDistance_thenZero(self) -> None:
        self.assertEqual(employeewise_distance(base_horaire(), base_horaire(), PERIODS), 0.0)

    def test_givenPermutedEmployees_whenDistance_thenPositiveWhileTheAlignedDistanceIsZero(self) -> None:
        self.assertGreater(employeewise_distance(base_horaire(), permuted_horaire(), PERIODS), 0.0)
        self.assertEqual(schedule_distance(base_horaire(), permuted_horaire(), PERIODS).normalized, 0.0)

    def test_givenOneShiftedEmployee_whenDistance_thenPartOfDifferingCells(self) -> None:
        first = base_horaire().to_grid(PERIODS)
        second = shifted_horaire(SMALL_SHIFT).to_grid(PERIODS)
        expected = int((first != second).sum()) / first.size
        self.assertGreater(expected, 0.0)
        self.assertAlmostEqual(employeewise_distance(base_horaire(), shifted_horaire(SMALL_SHIFT), PERIODS), expected)

    def test_givenNonPositivePeriods_whenDistance_thenError(self) -> None:
        with self.assertRaises(InvalidPairingParameterError) as raised:
            employeewise_distance(base_horaire(), base_horaire(), 0)
        self.assertIn("0", str(raised.exception))


class TestDistantPairSelectorParameters(unittest.TestCase):

    def test_givenDefaults_whenBuilt_thenDocumentedValues(self) -> None:
        selector = DistantPairSelector(TournamentSelector(), PERIODS)
        self.assertEqual(selector.min_distance, PairingDefaults.MIN_DISTANCE)
        self.assertEqual(selector.max_tries, PairingDefaults.MAX_TRIES)
        self.assertEqual(selector.align, PairingDefaults.ALIGN)

    def test_givenBoundaryDistances_whenBuilt_thenAccepted(self) -> None:
        for value in (PairingDefaults.MIN_DISTANCE_LOWER_BOUND, PairingDefaults.MIN_DISTANCE_UPPER_BOUND):
            with self.subTest(value=value):
                self.assertEqual(DistantPairSelector(TournamentSelector(), PERIODS, min_distance=value).min_distance,
                                 value)

    def test_givenDistanceOutsideZeroOne_whenBuilt_thenErrorWithTheValue(self) -> None:
        for value in (-0.01, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(InvalidPairingParameterError) as raised:
                    DistantPairSelector(TournamentSelector(), PERIODS, min_distance=value)
                self.assertIn(str(value), str(raised.exception))

    def test_givenTooFewTries_whenBuilt_thenErrorWithTheValue(self) -> None:
        for value in (0, -3, True):
            with self.subTest(value=value):
                with self.assertRaises(InvalidPairingParameterError) as raised:
                    DistantPairSelector(TournamentSelector(), PERIODS, max_tries=value)
                self.assertIn(str(value), str(raised.exception))

    def test_givenNonBooleanAlign_whenBuilt_thenError(self) -> None:
        with self.assertRaises(InvalidPairingParameterError) as raised:
            DistantPairSelector(TournamentSelector(), PERIODS, align="non")
        self.assertIn("non", str(raised.exception))

    def test_givenNonPositivePeriods_whenBuilt_thenError(self) -> None:
        with self.assertRaises(InvalidPairingParameterError):
            DistantPairSelector(TournamentSelector(), 0)


class TestDistantPairSelection(unittest.TestCase):
    """Choix du second parent, avec un sélecteur scripté : seul l'ordre des candidats compte."""

    def setUp(self) -> None:
        self.first = individual("premier", base_horaire())
        self.copy = individual("copie", base_horaire())
        self.near = individual("proche", shifted_horaire(SMALL_SHIFT))
        self.far = individual("loin", shifted_horaire(LARGE_SHIFT))
        self.population = (self.first, self.copy, self.near, self.far)
        self.near_distance = schedule_distance(base_horaire(), shifted_horaire(SMALL_SHIFT), PERIODS).normalized
        self.far_distance = schedule_distance(base_horaire(), shifted_horaire(LARGE_SHIFT), PERIODS).normalized
        # Un seuil entre « proche » et « loin » : seul « loin » passe.
        self.threshold = (self.near_distance + self.far_distance) / 2

    def selector(self, script: Sequence[Individu[str]], **parameters) -> tuple[DistantPairSelector, ScriptedSelector]:
        base = ScriptedSelector(script)
        return DistantPairSelector(base, PERIODS, **parameters), base

    def test_givenDistancesOfTheFixture_whenCompared_thenNearIsCloserThanFar(self) -> None:
        self.assertLess(0.0, self.near_distance)
        self.assertLess(self.near_distance, self.far_distance)

    def test_givenACloseThenAFarCandidate_whenSelect_thenTheFarCandidateIsTheSecondParent(self) -> None:
        selector, base = self.selector([self.first, self.near, self.far], min_distance=self.threshold)
        parents = selector.select(self.population, 2, random.Random(SEED))
        self.assertEqual([parent.genome for parent in parents], ["premier", "loin"])
        self.assertEqual(base.requested, [1, 1, 1])
        self.assertEqual(selector.totals.pairs, 1)
        self.assertEqual(selector.totals.rejected_draws, 1)
        self.assertEqual(selector.totals.fallbacks, 0)
        self.assertAlmostEqual(selector.totals.distance_sum, self.far_distance)

    def test_givenACandidateExactlyAtTheThreshold_whenSelect_thenAccepted(self) -> None:
        selector, _ = self.selector([self.first, self.near], min_distance=self.near_distance)
        parents = selector.select(self.population, 2, random.Random(SEED))
        self.assertEqual(parents[1].genome, "proche")
        self.assertEqual(selector.totals.rejected_draws, 0)

    def test_givenNoCandidateFarEnough_whenSelect_thenFallbackOnTheFarthestAfterMaxTries(self) -> None:
        script = [self.first, self.copy, self.far, self.near, self.far]
        selector, base = self.selector(script, min_distance=UNREACHABLE_DISTANCE, max_tries=3)
        parents = selector.select(self.population, 2, random.Random(SEED))
        self.assertEqual([parent.genome for parent in parents], ["premier", "loin"])
        # Le premier parent, puis exactement max_tries candidats : le cinquième du script n'est jamais tiré.
        self.assertEqual(len(base.requested), 1 + 3)
        self.assertEqual(selector.totals.rejected_draws, 3)
        self.assertEqual(selector.totals.fallbacks, 1)
        self.assertEqual(selector.totals.pairs, 1)
        self.assertAlmostEqual(selector.totals.distance_sum, self.far_distance)

    def test_givenTiedCandidates_whenFallback_thenTheFirstDrawnIsKept(self) -> None:
        other_far = individual("loin_bis", shifted_horaire(LARGE_SHIFT))
        selector, _ = self.selector([self.first, self.far, other_far], min_distance=UNREACHABLE_DISTANCE, max_tries=2)
        parents = selector.select(self.population + (other_far,), 2, random.Random(SEED))
        self.assertEqual(parents[1].genome, "loin")

    def test_givenOnlyCopies_whenFallback_thenACopyIsStillReturned(self) -> None:
        selector, _ = self.selector([self.first, self.copy], min_distance=self.threshold, max_tries=1)
        parents = selector.select(self.population, 2, random.Random(SEED))
        self.assertEqual([parent.genome for parent in parents], ["premier", "copie"])
        self.assertEqual(selector.totals.fallbacks, 1)
        self.assertEqual(selector.totals.distance_sum, 0.0)

    def test_givenSeveralPairs_whenSelect_thenConsecutiveCouples(self) -> None:
        near_copy = individual("proche_bis", shifted_horaire(SMALL_SHIFT))
        script = [self.first, self.far, self.near, near_copy, self.first]
        # Second couple : « proche », puis sa copie (refusée, distance nulle), puis « premier » (au seuil).
        near_to_first = schedule_distance(shifted_horaire(SMALL_SHIFT), base_horaire(), PERIODS).normalized
        selector, _ = self.selector(script, min_distance=near_to_first)
        parents = selector.select(self.population + (near_copy,), 4, random.Random(SEED))
        self.assertEqual([parent.genome for parent in parents], ["premier", "loin", "proche", "premier"])
        self.assertEqual(selector.totals.pairs, 2)

    def test_givenAnOddCount_whenSelect_thenErrorWithTheCount(self) -> None:
        selector, _ = self.selector([self.first] * 3)
        with self.assertRaises(InvalidPairingParameterError) as raised:
            selector.select(self.population, 3, random.Random(SEED))
        self.assertIn("3", str(raised.exception))

    def test_givenAnEmptyPopulation_whenSelect_thenCommonCheck(self) -> None:
        selector, _ = self.selector([])
        with self.assertRaises(EmptyPopulationError):
            selector.select((), 2, random.Random(SEED))

    def test_givenPermutedEmployees_whenAligned_thenRefusedButAcceptedWithoutAlignment(self) -> None:
        permuted = individual("permuté", permuted_horaire())
        aligned, _ = self.selector([self.first, permuted, self.far], min_distance=self.threshold, align=True)
        self.assertEqual(aligned.select(self.population, 2, random.Random(SEED))[1].genome, "loin")
        unaligned, _ = self.selector([self.first, permuted, self.far], min_distance=self.threshold, align=False)
        self.assertEqual(unaligned.select(self.population, 2, random.Random(SEED))[1].genome, "permuté")


class TestDistantPairSelectorWithTournament(unittest.TestCase):
    """Avec le vrai tournoi : équivalence à seuil nul, reproductibilité, population intacte."""

    def setUp(self) -> None:
        horaires = [base_horaire(), shifted_horaire(SMALL_SHIFT), shifted_horaire(LARGE_SHIFT), permuted_horaire()]
        self.population = tuple(individual(str(index), horaire, total=10 + index)
                                for index, horaire in enumerate(horaires))

    def test_givenZeroThreshold_whenSelect_thenSameParentsAsTheTournament(self) -> None:
        count = PAIR_COUNT * PairingDefaults.PARENTS_PER_PAIR
        expected = TournamentSelector(TOURNAMENT_SIZE).select(self.population, count, random.Random(SEED))
        selector = DistantPairSelector(TournamentSelector(TOURNAMENT_SIZE), PERIODS, min_distance=0.0)
        self.assertEqual(selector.select(self.population, count, random.Random(SEED)), expected)
        self.assertEqual(selector.totals.rejected_draws, 0)

    def test_givenSameSeed_whenSelectTwice_thenSameParentsAndPopulationUnchanged(self) -> None:
        count = PAIR_COUNT * PairingDefaults.PARENTS_PER_PAIR
        before = tuple(self.population)
        draws = [DistantPairSelector(TournamentSelector(TOURNAMENT_SIZE), PERIODS).select(
            self.population, count, random.Random(SEED)) for _ in range(REPRODUCIBILITY_RUNS)]
        self.assertEqual(draws[0], draws[1])
        self.assertEqual(len(draws[0]), count)
        self.assertEqual(self.population, before)

    def test_givenDefaultThreshold_whenSelectMany_thenEveryNonFallbackPairIsFarEnough(self) -> None:
        selector = DistantPairSelector(TournamentSelector(TOURNAMENT_SIZE), PERIODS)
        rng = random.Random(SEED)
        for _ in range(PAIR_COUNT * 10):
            fallbacks_before = selector.totals.fallbacks
            first, second = selector.select(self.population, 2, rng)
            if selector.totals.fallbacks == fallbacks_before:
                with self.subTest(first=first.genome, second=second.genome):
                    self.assertGreaterEqual(selector.pair_distance(first, second), selector.min_distance)


class TestPairingRecords(unittest.TestCase):

    def setUp(self) -> None:
        self.first = individual("premier", base_horaire())
        self.copy = individual("copie", base_horaire())
        self.population = (self.first, self.copy)
        base = ScriptedSelector([self.first, self.copy] * 4)
        self.selector = DistantPairSelector(base, PERIODS, min_distance=UNREACHABLE_DISTANCE, max_tries=1)

    def test_givenAGeneration_whenItEnds_thenOneRecordWithItsTotalsAndTheTotalsAreReset(self) -> None:
        self.selector.select(self.population, 4, random.Random(SEED))
        records = self.selector.on_event(GenerationEnded(generation=2, population=self.population))
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["event"], PairingRecordNames.PARENT_PAIRING)
        self.assertEqual(record[PairingFields.GENERATION], 2)
        self.assertEqual(record[PairingFields.PAIRS], 2)
        self.assertEqual(record[PairingFields.REJECTED_DRAWS], 2)
        self.assertEqual(record[PairingFields.FALLBACKS], 2)
        self.assertEqual(record[PairingFields.DISTANCE_SUM], 0.0)
        self.assertEqual(self.selector.totals.pairs, 0)

    def test_givenARunStart_whenReceived_thenTotalsAreResetAndNothingIsRecorded(self) -> None:
        self.selector.select(self.population, 2, random.Random(SEED))
        started = RunStarted(master_seed=0, population_size=2, crossover_count=1, mutation_count=0)
        self.assertEqual(self.selector.on_event(started), [])
        self.assertEqual(self.selector.totals.pairs, 0)

    def test_givenAnotherEvent_whenReceived_thenNoRecord(self) -> None:
        event = IndividualCreated(generation=0, origin="initialization", operator=None, individual=self.first)
        self.assertEqual(self.selector.on_event(event), [])


class TestParentSelectorCatalog(unittest.TestCase):
    """Rôle ``parent_selector`` : noms, défaut, contexte, abonnement au hub."""

    def setUp(self) -> None:
        self.instance = load_instance(ProjectPaths.DATA_DIR / INSTANCE_FILE)
        self.sink = MemorySink()
        self.hub = ObservationHub(sinks=(self.sink,))
        self.context = BuildContext(self.instance, BlockEncoding(), dispatcher=self.hub,
                                    tournament_size=TOURNAMENT_SIZE)
        self.catalog = StrategyCatalog()

    def test_givenCatalog_whenListingNames_thenAllParentSelectors(self) -> None:
        self.assertIn(StrategyRoles.PARENT_SELECTOR, self.catalog.roles())
        self.assertEqual(set(self.catalog.names(StrategyRoles.PARENT_SELECTOR)),
                         {StrategyNames.TOURNAMENT, StrategyNames.DISTANT_PAIRS, StrategyNames.COMPLEMENTARY_PAIRS,
                          StrategyNames.AGE_LAYERED_TOURNAMENT})

    def test_givenNoChoice_whenBuildingChoices_thenTournamentByDefault(self) -> None:
        self.assertEqual(CatalogDefaults.PARENT_SELECTOR, StrategyNames.TOURNAMENT)
        self.assertEqual(StrategyChoices().parent_selector, StrategyChoice(StrategyNames.TOURNAMENT))

    def test_givenTournament_whenCreate_thenSizeFromTheContext(self) -> None:
        selector = self.catalog.create(StrategyRoles.PARENT_SELECTOR, StrategyChoice(StrategyNames.TOURNAMENT),
                                       self.context)
        self.assertIsInstance(selector, TournamentSelector)
        self.assertEqual(selector.size, TOURNAMENT_SIZE)

    def test_givenNoTournamentSize_whenCreate_thenMissingContextError(self) -> None:
        context = BuildContext(self.instance, BlockEncoding(), dispatcher=self.hub)
        for name in (StrategyNames.TOURNAMENT, StrategyNames.DISTANT_PAIRS):
            with self.subTest(name=name):
                with self.assertRaises(MissingBuildContextError) as raised:
                    self.catalog.create(StrategyRoles.PARENT_SELECTOR, StrategyChoice(name), context)
                self.assertIn("tournament_size", str(raised.exception))

    def test_givenDistantPairs_whenCreate_thenParametersPeriodsAndTournamentBase(self) -> None:
        choice = StrategyChoice(StrategyNames.DISTANT_PAIRS,
                                {"min_distance": 0.2, "max_tries": 4, "align": False})
        selector = self.catalog.create(StrategyRoles.PARENT_SELECTOR, choice, self.context)
        self.assertIsInstance(selector, DistantPairSelector)
        self.assertEqual((selector.min_distance, selector.max_tries, selector.align), (0.2, 4, False))
        self.assertEqual(selector.period_count, self.instance.period_count)
        self.assertIsInstance(selector.base, TournamentSelector)
        self.assertEqual(selector.base.size, TOURNAMENT_SIZE)

    def test_givenDistantPairs_whenCreate_thenSubscribedToTheHub(self) -> None:
        selector = self.catalog.create(StrategyRoles.PARENT_SELECTOR, StrategyChoice(StrategyNames.DISTANT_PAIRS),
                                       self.context)
        self.assertIn(selector, self.hub.collectors)
        self.hub.emit(GenerationEnded(generation=0, population=()))
        self.assertEqual([record["event"] for record in self.sink.records], [PairingRecordNames.PARENT_PAIRING])

    def test_givenDistantPairsWithoutHub_whenCreate_thenMissingContextError(self) -> None:
        context = BuildContext(self.instance, BlockEncoding(), tournament_size=TOURNAMENT_SIZE)
        with self.assertRaises(MissingBuildContextError) as raised:
            self.catalog.create(StrategyRoles.PARENT_SELECTOR, StrategyChoice(StrategyNames.DISTANT_PAIRS), context)
        self.assertIn("dispatcher", str(raised.exception))

    def test_givenUnknownParameter_whenCheck_thenRefused(self) -> None:
        with self.assertRaises(InvalidOperatorParametersError):
            self.catalog.check(StrategyRoles.PARENT_SELECTOR,
                               StrategyChoice(StrategyNames.DISTANT_PAIRS, {"max_distance": 0.3}))


class TestDistantPairsEndToEnd(unittest.TestCase):
    """Exécution réelle sur bench_1 (MiniZinc) : ``distant_pairs`` choisi dans la configuration ; ses totaux, un
    enregistrement par génération, sont dans le fichier de résultats."""

    def run_with(self, strategies: dict) -> dict:
        settings = run_experiment_tests.SHORT_SETTINGS | {"generations": 2}
        content = run_experiment_tests.valid_content(**settings) | {ConfigKeys.STRATEGIES: strategies}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = run_experiment_tests.write_config(root, content)
            with mock.patch("builtins.print"):
                results_path = main([str(config_path), "--results-dir", str(root), "--log", str(root / "EXPLOG.md")],
                                    clock=lambda: run_experiment_tests.FIXED_TIME)
            return json.loads(results_path.read_text(encoding="utf-8"))

    def test_givenDistantPairs_whenRun_thenOnePairingRecordPerGenerationWithOnePairPerCrossover(self) -> None:
        strategies = {StrategyRoles.PARENT_SELECTOR: {
            StrategyKeys.NAME: StrategyNames.DISTANT_PAIRS,
            StrategyKeys.PARAMETERS: {"min_distance": 0.1, "align": False},
        }}
        document = self.run_with(strategies)
        records = document[ResultKeys.PARENT_PAIRING]
        generations = document[ResultKeys.GENERATIONS]
        self.assertEqual([record[PairingFields.GENERATION] for record in records], list(range(generations + 1)))
        # Génération 0 : l'initialisation, sans croisement.
        self.assertEqual(records[0][PairingFields.PAIRS], 0)
        crossover_count = run_experiment_tests.SHORT_SETTINGS["crossover_count"]
        for record in records[1:]:
            with self.subTest(generation=record[PairingFields.GENERATION]):
                self.assertEqual(record[PairingFields.PAIRS], crossover_count)
                self.assertLessEqual(record[PairingFields.FALLBACKS], record[PairingFields.PAIRS])
        self.assertEqual(document[ResultKeys.STRATEGIES][StrategyRoles.PARENT_SELECTOR][StrategyKeys.NAME],
                         StrategyNames.DISTANT_PAIRS)

    def test_givenDefaultStrategies_whenRun_thenTournamentAndNoPairingRecord(self) -> None:
        document = self.run_with({})
        self.assertEqual(document[ResultKeys.PARENT_PAIRING], [])
        self.assertEqual(document[ResultKeys.STRATEGIES][StrategyRoles.PARENT_SELECTOR][StrategyKeys.NAME],
                         StrategyNames.TOURNAMENT)


if __name__ == "__main__":
    unittest.main()
