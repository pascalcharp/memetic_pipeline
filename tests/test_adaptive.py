"""Tests du choix adaptatif des voisinages (src/memetic/adaptive.py) — étape 10k, stratégie hybride, étape 2 (ALNS).

Tests écrits par Claude. Sans MiniZinc, sauf ``TestAdaptiveEndToEnd`` (exécution courte sur bench_1). Les voisinages
du portefeuille sont des faux qui rendent une libération fixe ; les événements sont construits à la main.
"""

import random
import unittest
from datetime import timedelta

from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding
from src.memetic.adaptive import (
    AdaptiveContexts,
    AdaptiveDefaults,
    AdaptiveFields,
    AdaptiveNeighborhood,
    AdaptiveRecordNames,
    InvalidAdaptiveParameterError,
    needs_repair,
)
from src.memetic.assembly import AssemblySettings, build_block_memetic_config
from src.memetic.catalog import (
    AdaptiveOperatorNames,
    BuildContext,
    MissingBuildContextError,
    StrategyCatalog,
    StrategyChoice,
    StrategyChoices,
    StrategyNames,
    StrategyRoles,
)
from src.memetic.engine import Memetic
from src.memetic.local_search import (
    LocalSearchResult,
    Neighborhood,
    RandomEmployeesNeighborhood,
    Release,
    TimeWindowNeighborhood,
)
from src.memetic.solver import SolveOutcome, SolverStatistics
from src.model.evaluation import CostBreakdown
from src.model.horaire import Horaire
from src.observability.events import GenerationEnded, LocalSearchDone, Origins, RunStarted
from src.observability.hub import ObservationHub
from src.observability.sinks import MemorySink
from src.utils.io import load_instance
from tests.test_catalog import FEASIBLE_BENCH_3
from tests.test_local_search import bench, uncovered_bench_3_schedule

SEED: int = 3
DRAWS: int = 4000
PLACES: int = 9
TOLERANCE: float = 0.03
REACTION: float = 0.5
FLOOR: float = 0.2
MEMORY: float = 0.5
NO_MEMORY: float = 0.0


class FixedNeighborhood(Neighborhood):
    """Rend toujours ``Release.of_employees({employee})`` et compte ses appels."""

    def __init__(self, employee: int) -> None:
        self.employee = employee
        self.calls = 0

    def select(self, horaire: Horaire, rng: random.Random) -> Release:
        self.calls += 1
        return Release.of_employees({self.employee})


def cost(total_penalty: int = 0, over: int = 0, quasi_hard: int = 0) -> CostBreakdown:
    return CostBreakdown(under_coverage_cost=0, over_coverage_cost=over, quasi_hard_cells=quasi_hard,
                         coverage_violations=total_penalty, structural_violations=0,
                         penalty_cost=total_penalty * 1_000_000)


def done(operator: str | None, before: CostBreakdown, after: CostBreakdown, effort: float | None) -> LocalSearchDone:
    result = LocalSearchResult(horaire=Horaire.from_model_variables(FEASIBLE_BENCH_3), outcome=SolveOutcome.FEASIBLE,
                               release=Release(operator=operator),
                               statistics=SolverStatistics(deterministic_time=effort, solve_time=timedelta(0)))
    return LocalSearchDone(generation=1, origin=Origins.MUTATION.value, operator="ShiftStartMutation",
                           cost_before=before, cost_after=after, result=result)


class TestAdaptiveNeighborhood(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = bench("bench_3")
        cls.covered = Horaire.from_model_variables(FEASIBLE_BENCH_3)
        cls.uncovered = uncovered_bench_3_schedule(cls.instance)

    def setUp(self) -> None:
        self.repair = {"r_a": FixedNeighborhood(1), "r_b": FixedNeighborhood(2)}
        self.improve = {"i_a": FixedNeighborhood(3), "i_b": FixedNeighborhood(4)}
        # λ = 0 : ces tests décrivent la règle de base, génération par génération ; la mémoire de la récompense
        # (défaut 0,9 depuis le 2026-12-01) a ses propres tests, dans TestRewardMemory.
        self.neighborhood = AdaptiveNeighborhood(self.instance, self.repair, self.improve,
                                                 probability_floor=FLOOR, reaction=REACTION, reward_memory=NO_MEMORY)

    # Paramètres

    def test_defaults(self) -> None:
        neighborhood = AdaptiveNeighborhood(self.instance, self.repair, self.improve)
        self.assertEqual(neighborhood.probability_floor, AdaptiveDefaults.PROBABILITY_FLOOR)
        self.assertEqual(neighborhood.reaction, AdaptiveDefaults.REACTION)
        self.assertEqual(neighborhood.reward_memory, AdaptiveDefaults.REWARD_MEMORY)

    def test_invalid_parameters_are_rejected_with_the_value_in_the_message(self) -> None:
        cases = (
            ({"repair_operators": {}}, "repair"),
            ({"improve_operators": {}}, "improve"),
            ({"improve_operators": {"r_a": FixedNeighborhood(1)}}, "r_a"),
            ({"probability_floor": 1.5}, "1.5"),
            ({"probability_floor": -0.1}, "-0.1"),
            ({"reaction": 0.0}, "0.0"),
            ({"reaction": 1.2}, "1.2"),
            ({"reward_memory": -0.1}, "-0.1"),
            ({"reward_memory": 1.0}, "1.0"),
        )
        for overrides, expected in cases:
            arguments = {"repair_operators": self.repair, "improve_operators": self.improve} | overrides
            with self.subTest(overrides=overrides):
                with self.assertRaises(InvalidAdaptiveParameterError) as raised:
                    AdaptiveNeighborhood(self.instance, **arguments)
                self.assertIn(expected, str(raised.exception))

    # Sélection

    def test_context_follows_the_repair_criterion(self) -> None:
        self.assertEqual(self.neighborhood.context_of(self.covered), AdaptiveContexts.IMPROVE)
        self.assertEqual(self.neighborhood.context_of(self.uncovered), AdaptiveContexts.REPAIR)
        self.assertTrue(needs_repair(cost(quasi_hard=1)))
        self.assertTrue(needs_repair(cost(total_penalty=1)))
        self.assertFalse(needs_repair(cost(over=5)))

    def test_initial_probabilities_are_uniform_and_sum_to_one(self) -> None:
        for context in AdaptiveContexts.ALL:
            probabilities = self.neighborhood.probabilities(context)
            self.assertAlmostEqual(sum(probabilities.values()), 1.0, places=PLACES)
            for probability in probabilities.values():
                self.assertAlmostEqual(probability, 0.5, places=PLACES)

    def test_probability_floor_keeps_a_zero_weight_operator_possible(self) -> None:
        self.neighborhood.weights["r_a"] = 0.0
        probabilities = self.neighborhood.probabilities(AdaptiveContexts.REPAIR)
        self.assertAlmostEqual(probabilities["r_a"], FLOOR / 2, places=PLACES)
        self.assertAlmostEqual(probabilities["r_b"], FLOOR / 2 + (1 - FLOOR), places=PLACES)

    def test_draws_follow_the_probabilities(self) -> None:
        self.neighborhood.weights["i_a"] = 3.0
        expected = self.neighborhood.probabilities(AdaptiveContexts.IMPROVE)["i_a"]
        rng = random.Random(SEED)
        share = sum(self.neighborhood.choose(AdaptiveContexts.IMPROVE, rng) == "i_a" for _ in range(DRAWS)) / DRAWS
        self.assertAlmostEqual(share, expected, delta=TOLERANCE)

    def test_select_delegates_to_the_portfolio_of_the_context_and_labels_the_release(self) -> None:
        rng = random.Random(SEED)
        for horaire, portfolio in ((self.covered, self.improve), (self.uncovered, self.repair)):
            release = self.neighborhood.select(horaire, rng)
            with self.subTest(operator=release.operator):
                self.assertIn(release.operator, portfolio)
                self.assertEqual(release, Release.of_employees({portfolio[release.operator].employee}))

    def test_same_rng_state_gives_the_same_choice(self) -> None:
        first = self.neighborhood.select(self.covered, random.Random(SEED))
        second = self.neighborhood.select(self.covered, random.Random(SEED))
        self.assertEqual((first, first.operator), (second, second.operator))

    # Apprentissage

    def test_weights_change_only_at_the_end_of_a_generation(self) -> None:
        self.neighborhood.on_event(done("i_a", cost(over=30), cost(over=20), 1.0))
        self.assertEqual(self.neighborhood.weights["i_a"], AdaptiveDefaults.INITIAL_WEIGHT)
        self.neighborhood.on_event(GenerationEnded(generation=1, population=()))
        self.assertEqual(self.neighborhood.weights["i_a"], AdaptiveDefaults.INITIAL_WEIGHT)

    def test_scores_are_gain_per_effort_normalized_by_the_best_of_the_context(self) -> None:
        # i_a : gain 10 pour 1 unité (score 10) ; i_b : gain 10 pour 4 unités (score 2,5), normalisé à 0,25.
        self.neighborhood.on_event(done("i_a", cost(over=30), cost(over=20), 1.0))
        self.neighborhood.on_event(done("i_b", cost(over=30), cost(over=25), 2.0))
        self.neighborhood.on_event(done("i_b", cost(over=30), cost(over=25), 2.0))
        self.neighborhood.on_event(GenerationEnded(generation=1, population=()))
        self.assertAlmostEqual(self.neighborhood.weights["i_a"], (1 - REACTION) * 1.0 + REACTION * 1.0, places=PLACES)
        self.assertAlmostEqual(self.neighborhood.weights["i_b"], (1 - REACTION) * 1.0 + REACTION * 0.25,
                               places=PLACES)

    def test_contexts_are_normalized_separately_and_unused_operators_keep_their_weight(self) -> None:
        # Une réparation gagne 10⁶ ; elle ne doit pas écraser le score des améliorations.
        self.neighborhood.on_event(done("r_a", cost(total_penalty=1), cost(over=40), 1.0))
        self.neighborhood.on_event(done("i_a", cost(over=30), cost(over=29), 1.0))
        self.neighborhood.on_event(GenerationEnded(generation=1, population=()))
        self.assertAlmostEqual(self.neighborhood.weights["i_a"], 1.0, places=PLACES)
        self.assertAlmostEqual(self.neighborhood.weights["r_a"], 1.0, places=PLACES)
        self.assertEqual(self.neighborhood.weights["r_b"], AdaptiveDefaults.INITIAL_WEIGHT)

    def test_a_call_that_worsens_or_gains_nothing_scores_zero(self) -> None:
        self.neighborhood.on_event(done("i_a", cost(over=30), cost(over=20), 1.0))
        self.neighborhood.on_event(done("i_b", cost(over=30), cost(over=35), 1.0))
        self.neighborhood.on_event(GenerationEnded(generation=1, population=()))
        self.assertAlmostEqual(self.neighborhood.weights["i_b"], 1 - REACTION, places=PLACES)

    def test_calls_without_effort_or_from_other_neighborhoods_are_handled(self) -> None:
        self.neighborhood.on_event(done("i_a", cost(over=30), cost(over=20), None))
        self.neighborhood.on_event(done(None, cost(over=30), cost(over=20), 1.0))
        self.neighborhood.on_event(done("inconnu", cost(over=30), cost(over=20), 1.0))
        self.assertEqual(self.neighborhood.totals["i_a"].calls, 1)
        self.assertEqual(self.neighborhood.totals["i_a"].effort, 0.0)
        self.neighborhood.on_event(GenerationEnded(generation=1, population=()))
        self.assertAlmostEqual(self.neighborhood.weights["i_a"], 1.0, places=PLACES)

    def test_generation_record_has_weights_probabilities_and_totals_then_totals_restart(self) -> None:
        self.neighborhood.on_event(done("i_a", cost(over=30), cost(over=20), 1.5))
        (record,) = self.neighborhood.on_event(GenerationEnded(generation=4, population=()))
        self.assertEqual(record["event"], AdaptiveRecordNames.WEIGHTS)
        self.assertEqual(record[AdaptiveFields.GENERATION], 4)
        operators = record[AdaptiveFields.OPERATORS]
        self.assertEqual(set(operators), {"r_a", "r_b", "i_a", "i_b"})
        self.assertEqual(operators["i_a"][AdaptiveFields.CONTEXT], AdaptiveContexts.IMPROVE)
        self.assertEqual((operators["i_a"][AdaptiveFields.CALLS], operators["i_a"][AdaptiveFields.GAIN],
                          operators["i_a"][AdaptiveFields.EFFORT]), (1, 10.0, 1.5))
        self.assertAlmostEqual(sum(operators[name][AdaptiveFields.PROBABILITY] for name in ("i_a", "i_b")), 1.0,
                               places=PLACES)
        self.assertEqual(self.neighborhood.totals["i_a"].calls, 0)

    def test_run_started_resets_weights_and_totals(self) -> None:
        self.neighborhood.on_event(done("i_b", cost(over=30), cost(over=35), 1.0))
        self.neighborhood.on_event(GenerationEnded(generation=1, population=()))
        self.neighborhood.on_event(done("i_a", cost(over=30), cost(over=20), 1.0))
        self.neighborhood.on_event(RunStarted(master_seed=SEED, population_size=1, crossover_count=1, mutation_count=1))
        self.assertEqual(self.neighborhood.weights["i_b"], AdaptiveDefaults.INITIAL_WEIGHT)
        self.assertEqual(self.neighborhood.totals["i_a"].calls, 0)


class TestRewardMemory(unittest.TestCase):
    """Mémoire de la récompense (``reward_memory``), ajoutée le 2026-12-01 : gain et effort cumulés avec escompte
    (bench3_alns.md, point 3). Tests écrits par Claude."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = bench("bench_3")

    def build(self, reward_memory: float) -> AdaptiveNeighborhood:
        return AdaptiveNeighborhood(self.instance, {"r_a": FixedNeighborhood(1)},
                                    {"i_a": FixedNeighborhood(3), "i_b": FixedNeighborhood(4)},
                                    probability_floor=FLOOR, reaction=REACTION, reward_memory=reward_memory)

    @staticmethod
    def play(neighborhood: AdaptiveNeighborhood) -> None:
        """Génération 1 : i_a gagne 1 pour 0,1 unité (score 10), i_b gagne 2 pour 1 unité (score 2).
        Génération 2 : i_a ne gagne rien pour 0,1 unité, i_b gagne 2 pour 1 unité ; seule, cette génération donne
        le score maximal à i_b."""
        neighborhood.on_event(done("i_a", cost(over=30), cost(over=29), 0.1))
        neighborhood.on_event(done("i_b", cost(over=30), cost(over=28), 1.0))
        neighborhood.on_event(GenerationEnded(generation=1, population=()))
        neighborhood.on_event(done("i_a", cost(over=30), cost(over=30), 0.1))
        neighborhood.on_event(done("i_b", cost(over=30), cost(over=28), 1.0))
        neighborhood.on_event(GenerationEnded(generation=2, population=()))

    def test_without_memory_the_last_generation_alone_decides(self) -> None:
        neighborhood = self.build(NO_MEMORY)
        self.play(neighborhood)
        # Génération 1 : i_a → 1, i_b → 0,2 ; génération 2 : i_a → 0, i_b → 1.
        weight_a = (1 - REACTION) * ((1 - REACTION) * 1.0 + REACTION * 1.0) + REACTION * 0.0
        weight_b = (1 - REACTION) * ((1 - REACTION) * 1.0 + REACTION * 0.2) + REACTION * 1.0
        self.assertAlmostEqual(neighborhood.weights["i_a"], weight_a, places=PLACES)
        self.assertAlmostEqual(neighborhood.weights["i_b"], weight_b, places=PLACES)
        self.assertGreater(neighborhood.weights["i_b"], neighborhood.weights["i_a"])

    def test_with_memory_the_score_is_the_ratio_of_discounted_sums(self) -> None:
        neighborhood = self.build(MEMORY)
        self.play(neighborhood)
        # Génération 2, cumuls : i_a gain 0,5 × 1 + 0 = 0,5, effort 0,5 × 0,1 + 0,1 = 0,15 (score 3,33) ;
        # i_b gain 0,5 × 2 + 2 = 3, effort 0,5 × 1 + 1 = 1,5 (score 2), normalisé à 0,6.
        weight_a = (1 - REACTION) * ((1 - REACTION) * 1.0 + REACTION * 1.0) + REACTION * 1.0
        weight_b = (1 - REACTION) * ((1 - REACTION) * 1.0 + REACTION * 0.2) + REACTION * 0.6
        self.assertAlmostEqual(neighborhood.weights["i_a"], weight_a, places=PLACES)
        self.assertAlmostEqual(neighborhood.weights["i_b"], weight_b, places=PLACES)
        self.assertGreater(neighborhood.weights["i_a"], neighborhood.weights["i_b"])

    def test_with_memory_an_operator_not_called_this_generation_is_still_scored(self) -> None:
        neighborhood = self.build(MEMORY)
        neighborhood.on_event(done("i_a", cost(over=30), cost(over=29), 0.1))
        neighborhood.on_event(done("i_b", cost(over=30), cost(over=28), 1.0))
        neighborhood.on_event(GenerationEnded(generation=1, population=()))
        neighborhood.on_event(done("i_b", cost(over=30), cost(over=28), 1.0))
        neighborhood.on_event(GenerationEnded(generation=2, population=()))
        # Génération 2 : i_a cumule gain 0,5 pour 0,05 unité (score 10), i_b gain 3 pour 1,5 unité (score 2).
        self.assertAlmostEqual(neighborhood.weights["i_a"], 1.0, places=PLACES)
        self.assertAlmostEqual(neighborhood.memory["i_a"].calls, MEMORY, places=PLACES)

    def test_never_called_operators_keep_their_weight_and_run_started_clears_the_memory(self) -> None:
        neighborhood = self.build(MEMORY)
        self.play(neighborhood)
        self.assertEqual(neighborhood.weights["r_a"], AdaptiveDefaults.INITIAL_WEIGHT)
        neighborhood.on_event(RunStarted(master_seed=SEED, population_size=1, crossover_count=1, mutation_count=1))
        self.assertEqual(neighborhood.memory["i_b"].calls, 0)
        self.assertEqual(neighborhood.memory["i_b"].gain, 0.0)


class TestAdaptiveCatalog(unittest.TestCase):
    """Le nom ``adaptive`` au catalogue : portefeuilles, paramètres, abonnement au hub."""

    def setUp(self) -> None:
        self.instance = bench("bench_3")
        self.hub = ObservationHub()
        self.context = BuildContext(self.instance, BlockEncoding(), dispatcher=self.hub, neighborhood_size=1)
        self.catalog = StrategyCatalog()

    def test_default_portfolios_and_subscription(self) -> None:
        neighborhood = self.catalog.create(StrategyRoles.NEIGHBORHOOD, StrategyChoice(StrategyNames.ADAPTIVE),
                                           self.context)
        self.assertIsInstance(neighborhood, AdaptiveNeighborhood)
        self.assertIn(neighborhood, self.hub.collectors)
        repair = neighborhood.portfolios[AdaptiveContexts.REPAIR]
        improve = neighborhood.portfolios[AdaptiveContexts.IMPROVE]
        self.assertEqual(set(repair), {AdaptiveOperatorNames.REPAIR_WINDOW.format(target=target)
                                       for target in AdaptiveDefaults.REPAIR_TARGETS}
                         | {AdaptiveOperatorNames.REPAIR_EMPLOYEES.format(count=count)
                            for count in AdaptiveDefaults.REPAIR_EMPLOYEE_COUNTS})
        window = repair[AdaptiveOperatorNames.REPAIR_WINDOW.format(target=8)]
        self.assertIsInstance(window, TimeWindowNeighborhood)
        self.assertEqual(window.repair_target_variables, 8)
        employees = repair[AdaptiveOperatorNames.REPAIR_EMPLOYEES.format(count=1)]
        self.assertIsInstance(employees, RandomEmployeesNeighborhood)
        self.assertEqual(employees.size, 1)
        self.assertEqual(improve[AdaptiveOperatorNames.IMPROVE_WINDOW.format(target=24)].target_variables, 24)

    def test_parameters_shape_the_portfolios(self) -> None:
        choice = StrategyChoice(StrategyNames.ADAPTIVE, {"repair_targets": [12], "repair_employee_counts": [2],
                                                         "improve_targets": [20], "probability_floor": 0.5,
                                                         "reaction": 0.1, "reward_memory": 0.8})
        neighborhood = self.catalog.create(StrategyRoles.NEIGHBORHOOD, choice, self.context)
        self.assertEqual(list(neighborhood.portfolios[AdaptiveContexts.REPAIR]),
                         ["repair_window_12", "repair_employees_2"])
        self.assertEqual(list(neighborhood.portfolios[AdaptiveContexts.IMPROVE]), ["improve_window_20"])
        self.assertEqual((neighborhood.probability_floor, neighborhood.reaction, neighborhood.reward_memory),
                         (0.5, 0.1, 0.8))

    def test_missing_context_fields_are_named(self) -> None:
        for field_name in ("dispatcher", "neighborhood_size"):
            context = BuildContext(self.instance, BlockEncoding(),
                                   dispatcher=None if field_name == "dispatcher" else self.hub,
                                   neighborhood_size=None if field_name == "neighborhood_size" else 1)
            with self.subTest(field=field_name):
                with self.assertRaises(MissingBuildContextError) as raised:
                    self.catalog.create(StrategyRoles.NEIGHBORHOOD, StrategyChoice(StrategyNames.ADAPTIVE), context)
                self.assertIn(field_name, str(raised.exception))


class TestAdaptiveEndToEnd(unittest.TestCase):
    """Deux exécutions courtes et identiques sur bench_1 avec CP-SAT : reproductibilité, enregistrements par
    génération, libérations étiquetées."""

    SETTINGS: AssemblySettings = AssemblySettings(population_size=4, crossover_count=1, mutation_count=2,
                                                  generations=3, master_seed=SEED, free_search=True)

    def run_once(self) -> tuple:
        instance = load_instance(ProjectPaths.DATA_DIR / "bench_1.json")
        sink = MemorySink()
        hub = ObservationHub(sinks=(sink,))
        strategies = StrategyChoices(neighborhood=StrategyChoice(StrategyNames.ADAPTIVE))
        operators: list[str | None] = []
        hub.subscribe(OperatorSpy(operators))
        result = Memetic(build_block_memetic_config(instance, self.SETTINGS, hub, strategies=strategies)).run()
        return result, sink.records, operators

    def test_two_runs_with_the_same_seed_are_identical(self) -> None:
        first_result, first_records, first_operators = self.run_once()
        second_result, second_records, second_operators = self.run_once()
        self.assertEqual(first_result.best.cost, second_result.best.cost)
        self.assertEqual(first_operators, second_operators)
        weights = [record for record in first_records if record["event"] == AdaptiveRecordNames.WEIGHTS]
        self.assertEqual([record[AdaptiveFields.GENERATION] for record in weights],
                         list(range(self.SETTINGS.generations + 1)))
        self.assertEqual(weights, [record for record in second_records
                                   if record["event"] == AdaptiveRecordNames.WEIGHTS])
        self.assertTrue(first_operators)
        self.assertTrue(all(operator is not None for operator in first_operators))


class OperatorSpy:
    """Collecteur qui relève le voisinage de chaque appel au ``LocalSolver``."""

    def __init__(self, operators: list[str | None]) -> None:
        self.operators = operators

    def on_event(self, event) -> list:
        if isinstance(event, LocalSearchDone):
            self.operators.append(event.result.release.operator)
        return []


if __name__ == "__main__":
    unittest.main()
