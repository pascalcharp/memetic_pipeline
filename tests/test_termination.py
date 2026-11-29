"""Tests du critère d'arrêt à l'effort ``EffortBudget`` (étape 10k), de son abonnement au hub et de son entrée au
catalogue.

Tests écrits par un agent de codage (Claude), relus par le membre responsable.

``GenerationLimit`` est testé dans ``test_engine.py`` (étape 9).
"""

import random
import unittest
from dataclasses import replace

from src.ga.chromosome import BlockEncoding
from src.memetic.catalog import (
    BuildContext,
    MissingBuildContextError,
    StrategyCatalog,
    StrategyChoice,
    StrategyNames,
    StrategyRoles,
)
from src.memetic.engine import Memetic
from src.memetic.local_search import LocalSearchResult
from src.memetic.solver import SolveOutcome, SolverStatistics
from src.memetic.termination import (
    EffortBudget,
    EffortMetrics,
    GenerationLimit,
    InvalidTerminationParameterError,
)
from src.model.horaire import Horaire
from src.observability.collectors import SolverEffortCollector
from src.observability.events import GenerationEnded, Origins, RunStarted
from src.observability.hub import ObservationHub
from src.observability.sinks import MemorySink
from tests.fixtures import FakeLocalSolver, RecordingCollector, synthetic_instance
from tests.test_collectors import local_search_done
from tests.test_engine import CROSSOVER_COUNT, MUTATION_COUNT, real_operators_config

BUDGET: float = 10.0
CAP: int = 4
NO_POPULATION: tuple = ()
UNITS_PER_CALL: float = 1.0
PROPAGATIONS_PER_CALL: int = 1000
# Un lot de croisements donne deux enfants par tâche (UniformGeneCrossover) ; chaque enfant et chaque mutant passe
# par la recherche locale ; l'initialiseur de real_operators_config n'en fait pas.
CALLS_PER_GENERATION: int = 2 * CROSSOVER_COUNT + MUTATION_COUNT


def run_started() -> RunStarted:
    return RunStarted(master_seed=0, population_size=1, crossover_count=1, mutation_count=1)


def search(deterministic_time: float | None = None, propagations: int | None = None):
    return local_search_done(1, Origins.CROSSOVER, "UniformGeneCrossover", statistics=SolverStatistics(
        deterministic_time=deterministic_time, propagations=propagations
    ))


class MeteredLocalSolver(FakeLocalSolver):
    """Faux ``LocalSolver`` qui rapporte un effort fixe par appel."""

    def improve(self, horaire: Horaire, rng: random.Random) -> LocalSearchResult:
        result = super().improve(horaire, rng)
        return replace(result, outcome=SolveOutcome.FEASIBLE, statistics=SolverStatistics(
            deterministic_time=UNITS_PER_CALL, propagations=PROPAGATIONS_PER_CALL
        ))


class TestEffortBudgetParameters(unittest.TestCase):
    """Domaine des paramètres ; messages qui donnent la valeur en cause."""

    def test_givenDefaults_whenConstructed_thenDeterministicTimeWithoutCap(self) -> None:
        criterion = EffortBudget(BUDGET)
        self.assertEqual((criterion.budget, criterion.metric, criterion.maximum_generations),
                         (BUDGET, EffortMetrics.DETERMINISTIC_TIME, None))
        self.assertEqual(criterion.cumulative_effort, 0.0)

    def test_givenZeroOrNegativeBudget_whenConstructed_thenRaisesWithValue(self) -> None:
        for budget in (0.0, -3.5):
            with self.subTest(budget=budget), self.assertRaises(InvalidTerminationParameterError) as raised:
                EffortBudget(budget)
            self.assertIn(str(budget), str(raised.exception))

    def test_givenUnknownMetric_whenConstructed_thenRaisesWithMetricAndKnownNames(self) -> None:
        with self.assertRaises(InvalidTerminationParameterError) as raised:
            EffortBudget(BUDGET, metric="solve_time_seconds")
        self.assertIn("solve_time_seconds", str(raised.exception))
        self.assertIn(EffortMetrics.PROPAGATIONS, str(raised.exception))

    def test_givenCapBelowOne_whenConstructed_thenRaisesWithValue(self) -> None:
        with self.assertRaises(InvalidTerminationParameterError) as raised:
            EffortBudget(BUDGET, maximum_generations=0)
        self.assertIn("0", str(raised.exception))


class TestEffortBudgetEvents(unittest.TestCase):
    """Cumul de l'effort à partir des événements, seuil, plafond."""

    def test_givenSearches_whenDeterministicTime_thenSumsTheirUnits(self) -> None:
        criterion = EffortBudget(BUDGET)
        for units in (2.5, 4.0):
            criterion.on_event(search(deterministic_time=units, propagations=999))
        self.assertEqual(criterion.cumulative_effort, 6.5)

    def test_givenSearches_whenPropagations_thenSumsPropagations(self) -> None:
        criterion = EffortBudget(BUDGET, metric=EffortMetrics.PROPAGATIONS)
        for propagations in (300, 700):
            criterion.on_event(search(deterministic_time=1.0, propagations=propagations))
        self.assertEqual(criterion.cumulative_effort, 1000)

    def test_givenUnreportedMetric_whenSearch_thenNotCounted(self) -> None:
        criterion = EffortBudget(BUDGET)
        criterion.on_event(search(deterministic_time=None, propagations=500))
        self.assertEqual(criterion.cumulative_effort, 0.0)

    def test_givenAnyEvent_whenOnEvent_thenNoRecord(self) -> None:
        criterion = EffortBudget(BUDGET)
        for event in (run_started(), search(deterministic_time=1.0), GenerationEnded(generation=1, population=())):
            self.assertEqual(criterion.on_event(event), [])

    def test_givenOtherEvents_whenOnEvent_thenEffortUnchanged(self) -> None:
        criterion = EffortBudget(BUDGET)
        criterion.on_event(GenerationEnded(generation=1, population=()))
        self.assertEqual(criterion.cumulative_effort, 0.0)

    def test_givenRunStarted_whenEffortAccumulated_thenReset(self) -> None:
        criterion = EffortBudget(BUDGET)
        criterion.on_event(search(deterministic_time=7.0))
        criterion.on_event(run_started())
        self.assertEqual(criterion.cumulative_effort, 0.0)

    def test_givenEffortBelowBudget_whenIsDone_thenFalse(self) -> None:
        criterion = EffortBudget(BUDGET)
        criterion.on_event(search(deterministic_time=BUDGET - 0.5))
        self.assertFalse(criterion.is_done(1, NO_POPULATION))

    def test_givenEffortExactlyAtBudget_whenIsDone_thenTrue(self) -> None:
        criterion = EffortBudget(BUDGET)
        criterion.on_event(search(deterministic_time=BUDGET))
        self.assertTrue(criterion.is_done(1, NO_POPULATION))

    def test_givenNoEffortYet_whenIsDoneAtGenerationZero_thenFalse(self) -> None:
        self.assertFalse(EffortBudget(BUDGET).is_done(0, NO_POPULATION))

    def test_givenCap_whenReachedBeforeBudget_thenTrue(self) -> None:
        criterion = EffortBudget(BUDGET, maximum_generations=CAP)
        self.assertFalse(criterion.is_done(CAP - 1, NO_POPULATION))
        self.assertTrue(criterion.is_done(CAP, NO_POPULATION))


class TestHubSubscription(unittest.TestCase):
    """``ObservationHub.subscribe`` : le collecteur ajouté reçoit les événements suivants, après les autres."""

    def test_givenSubscribedCollector_whenEmit_thenReceivesEventsAfterExistingOnes(self) -> None:
        first = RecordingCollector()
        hub = ObservationHub((first,))
        criterion = EffortBudget(BUDGET)
        hub.subscribe(criterion)
        hub.emit(search(deterministic_time=3.0))
        self.assertEqual(criterion.cumulative_effort, 3.0)
        self.assertEqual(len(first.events), 1)
        self.assertIs(hub.collectors[-1], criterion)

    def test_givenSubscribedCollector_whenEventsBefore_thenNotReplayed(self) -> None:
        hub = ObservationHub()
        hub.emit(search(deterministic_time=3.0))
        criterion = EffortBudget(BUDGET)
        hub.subscribe(criterion)
        self.assertEqual(criterion.cumulative_effort, 0.0)


class TestTerminationCatalog(unittest.TestCase):
    """Rôle ``termination`` du catalogue : noms, contexte nécessaire, paramètres."""

    def setUp(self) -> None:
        self.catalog = StrategyCatalog()
        self.hub = ObservationHub()
        self.context = BuildContext(synthetic_instance(), BlockEncoding(), dispatcher=self.hub, generations=CAP)

    def test_givenCatalog_whenNames_thenBothCriteria(self) -> None:
        self.assertEqual(self.catalog.names(StrategyRoles.TERMINATION),
                         tuple(sorted((StrategyNames.EFFORT_BUDGET, StrategyNames.GENERATION_LIMIT))))

    def test_givenGenerationLimit_whenCreate_thenUsesContextGenerations(self) -> None:
        criterion = self.catalog.create(
            StrategyRoles.TERMINATION, StrategyChoice(StrategyNames.GENERATION_LIMIT), self.context
        )
        self.assertIsInstance(criterion, GenerationLimit)
        self.assertEqual(criterion.maximum_generations, CAP)

    def test_givenEffortBudget_whenCreate_thenCappedAndSubscribed(self) -> None:
        choice = StrategyChoice(StrategyNames.EFFORT_BUDGET, {"budget": BUDGET, "metric": EffortMetrics.PROPAGATIONS})
        criterion = self.catalog.create(StrategyRoles.TERMINATION, choice, self.context)
        self.assertIsInstance(criterion, EffortBudget)
        self.assertEqual((criterion.budget, criterion.metric, criterion.maximum_generations),
                         (BUDGET, EffortMetrics.PROPAGATIONS, CAP))
        self.assertIn(criterion, self.hub.collectors)

    def test_givenEffortBudgetWithoutBudget_whenCheck_thenRejected(self) -> None:
        with self.assertRaises(Exception) as raised:
            self.catalog.check(StrategyRoles.TERMINATION, StrategyChoice(StrategyNames.EFFORT_BUDGET))
        self.assertIn(StrategyNames.EFFORT_BUDGET, str(raised.exception))

    def test_givenEffortBudgetWithoutHub_whenCreate_thenMissingContextNamesField(self) -> None:
        context = replace(self.context, dispatcher=None)
        with self.assertRaises(MissingBuildContextError) as raised:
            self.catalog.create(StrategyRoles.TERMINATION,
                                StrategyChoice(StrategyNames.EFFORT_BUDGET, {"budget": BUDGET}), context)
        self.assertIn("dispatcher", str(raised.exception))

    def test_givenNoGenerations_whenCreate_thenMissingContextNamesField(self) -> None:
        context = replace(self.context, generations=None)
        for choice in (StrategyChoice(StrategyNames.GENERATION_LIMIT),
                       StrategyChoice(StrategyNames.EFFORT_BUDGET, {"budget": BUDGET})):
            with self.subTest(name=choice.name), self.assertRaises(MissingBuildContextError) as raised:
                self.catalog.create(StrategyRoles.TERMINATION, choice, context)
            self.assertIn("generations", str(raised.exception))

    def test_givenInvalidBudget_whenCreate_thenTerminationError(self) -> None:
        with self.assertRaises(InvalidTerminationParameterError):
            self.catalog.create(StrategyRoles.TERMINATION,
                                StrategyChoice(StrategyNames.EFFORT_BUDGET, {"budget": 0.0}), self.context)


class TestEffortBudgetInEngine(unittest.TestCase):
    """Le moteur finit la génération où le budget est franchi ; l'effort compté est celui du collecteur."""

    def run_with(self, budget: float, cap: int | None = None) -> tuple[int, float, list[dict]]:
        memory = MemorySink()
        hub = ObservationHub((SolverEffortCollector(),), (memory,))
        criterion = EffortBudget(budget, maximum_generations=cap)
        hub.subscribe(criterion)
        config = replace(real_operators_config(), local_solver=MeteredLocalSolver(), termination=criterion,
                         dispatcher=hub)
        result = Memetic(config).run()
        return result.generations, criterion.cumulative_effort, memory.records

    def test_givenBudgetInsideAGeneration_whenRun_thenFinishesThatGeneration(self) -> None:
        # Budget franchi pendant la 3e génération (5 appels d'une unité par génération).
        budget = 2 * CALLS_PER_GENERATION * UNITS_PER_CALL + 1
        generations, effort, _ = self.run_with(budget)
        self.assertEqual(generations, 3)
        self.assertEqual(effort, 3 * CALLS_PER_GENERATION * UNITS_PER_CALL)

    def test_givenBudgetOnGenerationBoundary_whenRun_thenStopsExactlyThere(self) -> None:
        generations, effort, _ = self.run_with(2 * CALLS_PER_GENERATION * UNITS_PER_CALL)
        self.assertEqual((generations, effort), (2, 2 * CALLS_PER_GENERATION * UNITS_PER_CALL))

    def test_givenCapBeforeBudget_whenRun_thenStopsAtCap(self) -> None:
        generations, _, _ = self.run_with(budget=1e9, cap=2)
        self.assertEqual(generations, 2)

    def test_givenRun_whenFinished_thenEffortMatchesSolverEffortCollector(self) -> None:
        _, effort, records = self.run_with(2 * CALLS_PER_GENERATION * UNITS_PER_CALL + 1)
        (cumulative,) = [r for r in records if r["event"] == "solver_effort" and r["scope"] == "cumulative"]
        self.assertEqual(cumulative["deterministic_time"], effort)

    def test_givenSameCriterion_whenRunTwice_thenResetBetweenRuns(self) -> None:
        hub = ObservationHub()
        criterion = EffortBudget(CALLS_PER_GENERATION * UNITS_PER_CALL)
        hub.subscribe(criterion)
        first = Memetic(replace(real_operators_config(), local_solver=MeteredLocalSolver(), termination=criterion,
                                dispatcher=hub)).run()
        second = Memetic(replace(real_operators_config(), local_solver=MeteredLocalSolver(), termination=criterion,
                                 dispatcher=hub)).run()
        self.assertEqual((first.generations, second.generations), (1, 1))


if __name__ == "__main__":
    unittest.main()
