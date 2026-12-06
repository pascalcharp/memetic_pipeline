"""Tests de l'accouplement complémentaire ``src/memetic/complementary.py`` (étape 10i).

Tests écrits par Claude. Sans MiniZinc (l'exécution de bout en bout est un GA seul, sans recherche locale) :
    - validation des paramètres et du nombre de parents ;
    - gain prédit : calculé avec ``GuidedCutCrossover.cut_scores`` et ``CostEvaluator.period_costs``, dans les deux
      sens ; nul pour deux génomes identiques ;
    - choix du second parent avec des coûts par période scriptés (matin coûteux, après-midi coûteux) : plus grand
      gain, égalité, repli ; nombre de tirages ;
    - ``candidate_count = 1`` redonne le tournoi ;
    - totaux publiés à chaque génération ; catalogue ; exécution réelle d'un GA seul sur bench_1.
"""

import random
import unittest
from collections.abc import Sequence
from dataclasses import replace

import numpy as np

from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding
from src.ga.individual import Individu
from src.ga.operators import GuidedCutCrossover
from src.ga.selection import TournamentSelector
from src.memetic.assembly import AssemblySettings, build_block_memetic_config
from src.memetic.catalog import (
    BuildContext,
    MissingBuildContextError,
    StrategyCatalog,
    StrategyChoice,
    StrategyChoices,
    StrategyNames,
    StrategyRoles,
)
from src.memetic.complementary import (
    ComplementaryFields,
    ComplementaryPairSelector,
    ComplementaryRecordNames,
    InvalidComplementaryParameterError,
)
from src.memetic.engine import Memetic
from src.model.evaluation import CostEvaluator
from src.observability.events import GenerationEnded, IndividualCreated, RunStarted
from src.observability.hub import ObservationHub
from src.observability.sinks import MemorySink
from src.utils.io import load_instance
from tests.fixtures import cost_with_total
from tests.test_pairing import ScriptedSelector, base_horaire, shifted_horaire

SCRIPTED_INSTANCE: str = "bench_1.json"
REAL_INSTANCE: str = "bench_3.json"
TOURNAMENT_SIZE: int = 2
SEEDS: range = range(10)
PAIR_PARENTS: int = 6
CANDIDATES: int = 3
LARGE_SHIFT: int = 4
# bench_1 : 32 périodes, coupes de 2 à 32. Moitié de la journée : la coupe 17 sépare les périodes 1-16 et 17-32.
HALF: int = 16
LATE: int = 24
GA_GENERATIONS: int = 3
GA_POPULATION: int = 10
GA_CROSSOVERS: int = 4
GA_MUTATIONS: int = 2

# Coûts par période scriptés : A coûte le matin, B l'après-midi ; un enfant « début de B, fin de A » coûte 0.
MORNING = np.array([1] * HALF + [0] * HALF)
AFTERNOON = np.array([0] * HALF + [1] * HALF)
EVENING = np.array([0] * LATE + [1] * (2 * HALF - LATE))
SCRIPTED_COSTS: dict[str, np.ndarray] = {
    "A": MORNING, "A2": MORNING,             # A2 : autre génome, même profil que A (aucun gain)
    "B": AFTERNOON, "B2": AFTERNOON,         # gain 16 avec A
    "D": EVENING,                            # gain 8 avec A (coût 8, enfant prédit 0)
}


def labelled(label: str) -> Individu[str]:
    """Individu évalué dont le génome est une étiquette ; son horaire n'est pas lu (coûts scriptés)."""
    return Individu(genome=label, horaire=base_horaire(), cost=cost_with_total(int(SCRIPTED_COSTS[label].sum())))


def scripted_selector(script: Sequence[Individu[str]], candidate_count: int) -> ComplementaryPairSelector:
    instance = load_instance(ProjectPaths.DATA_DIR / SCRIPTED_INSTANCE)
    selector = ComplementaryPairSelector(ScriptedSelector(script), instance, candidate_count=candidate_count)
    selector.costs_of = lambda individual, cache: SCRIPTED_COSTS[individual.genome]
    return selector


class TestParameters(unittest.TestCase):

    def setUp(self) -> None:
        self.instance = load_instance(ProjectPaths.DATA_DIR / SCRIPTED_INSTANCE)

    def test_givenInvalidCandidateCount_whenCreate_thenErrorNamingTheValue(self) -> None:
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(InvalidComplementaryParameterError) as context:
                    ComplementaryPairSelector(TournamentSelector(), self.instance, candidate_count=value)
                self.assertIn(repr(value), str(context.exception))

    def test_givenOddCount_whenSelect_thenErrorNamingTheCount(self) -> None:
        selector = ComplementaryPairSelector(TournamentSelector(), self.instance)
        with self.assertRaises(InvalidComplementaryParameterError) as context:
            selector.select([labelled("A"), labelled("B")], 3, random.Random(0))
        self.assertIn("3", str(context.exception))


class TestPredictedGain(unittest.TestCase):

    def setUp(self) -> None:
        self.instance = load_instance(ProjectPaths.DATA_DIR / REAL_INSTANCE)
        self.selector = ComplementaryPairSelector(TournamentSelector(), self.instance)
        evaluator = CostEvaluator(self.instance)
        self.first = Individu(genome="base", horaire=base_horaire(),
                              cost=evaluator.evaluate(base_horaire()))
        shifted = shifted_horaire(LARGE_SHIFT)
        self.second = Individu(genome="décalé", horaire=shifted, cost=evaluator.evaluate(shifted))
        self.evaluator = evaluator

    def test_givenRealSchedules_whenGain_thenBestParentMinusBestCutInBothDirections(self) -> None:
        scorer = GuidedCutCrossover(self.instance)
        first_costs = self.evaluator.period_costs(self.first.horaire)
        second_costs = self.evaluator.period_costs(self.second.horaire)
        best_child = min(min(scorer.cut_scores(first_costs, second_costs).values()),
                         min(scorer.cut_scores(second_costs, first_costs).values()))
        expected = min(int(first_costs.sum()), int(second_costs.sum())) - best_child
        self.assertEqual(self.selector.predicted_gain(self.first, self.second, {}), expected)
        self.assertEqual(self.selector.predicted_gain(self.second, self.first, {}), expected)

    def test_givenIdenticalGenomes_whenGain_thenZero(self) -> None:
        self.assertEqual(self.selector.predicted_gain(self.first, self.first, {}), 0)

    def test_givenScriptedProfiles_whenGain_thenComplementaryHalvesGiveTheWholeCost(self) -> None:
        selector = scripted_selector([], 1)
        self.assertEqual(selector.predicted_gain(labelled("A"), labelled("B"), {}), int(MORNING.sum()))
        self.assertEqual(selector.predicted_gain(labelled("A"), labelled("D"), {}), int(EVENING.sum()))
        self.assertEqual(selector.predicted_gain(labelled("A"), labelled("A2"), {}), 0)


class TestChoice(unittest.TestCase):

    def test_givenCandidates_whenSelect_thenLargestGainAndOneBaseDrawPerIndividual(self) -> None:
        script = [labelled(label) for label in ("A", "A2", "D", "B")]
        selector = scripted_selector(script, CANDIDATES)
        first, second = selector.select(script, 2, random.Random(0))
        self.assertEqual((first.genome, second.genome), ("A", "B"))
        self.assertEqual(selector.base.requested, [1] * (1 + CANDIDATES))
        self.assertEqual((selector.totals.pairs, selector.totals.fallbacks), (1, 0))
        self.assertEqual(selector.totals.predicted_gain_sum, int(MORNING.sum()))

    def test_givenEqualGains_whenSelect_thenFirstCandidateDrawn(self) -> None:
        script = [labelled(label) for label in ("A", "B2", "B")]
        selector = scripted_selector(script, 2)
        self.assertEqual(selector.select(script, 2, random.Random(0))[1].genome, "B2")

    def test_givenNoComplementaryCandidate_whenSelect_thenFallbackOnTheFirstCandidate(self) -> None:
        script = [labelled(label) for label in ("A", "A2", "A")]
        selector = scripted_selector(script, 2)
        self.assertEqual(selector.select(script, 2, random.Random(0))[1].genome, "A2")
        self.assertEqual((selector.totals.pairs, selector.totals.fallbacks, selector.totals.predicted_gain_sum),
                         (1, 1, 0))

    def test_givenOneCandidate_whenSelect_thenSameParentsAsTheTournament(self) -> None:
        instance = load_instance(ProjectPaths.DATA_DIR / REAL_INSTANCE)
        population = [Individu(genome=f"i{k}", horaire=base_horaire(), cost=cost_with_total(k)) for k in range(8)]
        for seed in SEEDS:
            with self.subTest(seed=seed):
                selector = ComplementaryPairSelector(TournamentSelector(TOURNAMENT_SIZE), instance, candidate_count=1)
                expected = TournamentSelector(TOURNAMENT_SIZE).select(population, PAIR_PARENTS, random.Random(seed))
                self.assertEqual(selector.select(population, PAIR_PARENTS, random.Random(seed)), expected)


class TestRecords(unittest.TestCase):

    def setUp(self) -> None:
        script = [labelled(label) for label in ("A", "B", "A", "A2")]
        self.selector = scripted_selector(script, 1)
        self.selector.select(script, 4, random.Random(0))

    def test_givenAGeneration_whenItEnds_thenOneRecordWithItsTotalsAndTheTotalsAreReset(self) -> None:
        records = self.selector.on_event(GenerationEnded(generation=5, population=()))
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["event"], ComplementaryRecordNames.PARENT_PAIRING)
        self.assertEqual(record[ComplementaryFields.GENERATION], 5)
        self.assertEqual(record[ComplementaryFields.PAIRS], 2)
        self.assertEqual(record[ComplementaryFields.FALLBACKS], 1)
        self.assertEqual(record[ComplementaryFields.PREDICTED_GAIN_SUM], int(MORNING.sum()))
        self.assertEqual(self.selector.totals.pairs, 0)

    def test_givenARunStart_whenReceived_thenTotalsAreResetAndNothingIsRecorded(self) -> None:
        records = self.selector.on_event(RunStarted(master_seed=0, population_size=1, crossover_count=1,
                                                    mutation_count=1))
        self.assertEqual(records, [])
        self.assertEqual(self.selector.totals.pairs, 0)

    def test_givenAnotherEvent_whenReceived_thenNoRecord(self) -> None:
        event = IndividualCreated(generation=0, origin="initialization", operator=None, individual=labelled("A"))
        self.assertEqual(self.selector.on_event(event), [])


class TestCatalog(unittest.TestCase):

    def setUp(self) -> None:
        self.instance = load_instance(ProjectPaths.DATA_DIR / REAL_INSTANCE)
        self.hub = ObservationHub()
        self.context = BuildContext(self.instance, BlockEncoding(), dispatcher=self.hub,
                                    tournament_size=TOURNAMENT_SIZE)
        self.catalog = StrategyCatalog()

    def test_givenComplementaryPairs_whenCreate_thenParametersTournamentBaseAndSubscribed(self) -> None:
        choice = StrategyChoice(StrategyNames.COMPLEMENTARY_PAIRS, {"candidate_count": CANDIDATES})
        selector = self.catalog.create(StrategyRoles.PARENT_SELECTOR, choice, self.context)
        self.assertIsInstance(selector, ComplementaryPairSelector)
        self.assertEqual(selector.candidate_count, CANDIDATES)
        self.assertIsInstance(selector.base, TournamentSelector)
        self.assertEqual(selector.base.size, TOURNAMENT_SIZE)
        self.assertIn(selector, self.hub.collectors)

    def test_givenNoHub_whenCreate_thenMissingContextErrorNamingTheStrategy(self) -> None:
        context = replace(self.context, dispatcher=None)
        with self.assertRaises(MissingBuildContextError) as error:
            self.catalog.create(StrategyRoles.PARENT_SELECTOR, StrategyChoice(StrategyNames.COMPLEMENTARY_PAIRS),
                                context)
        self.assertIn(StrategyNames.COMPLEMENTARY_PAIRS, str(error.exception))
        self.assertIn("dispatcher", str(error.exception))


class TestGeneticAlgorithmRun(unittest.TestCase):
    """GA seul (sans recherche locale ni MiniZinc) sur bench_1 avec ``complementary_pairs`` : un enregistrement par
    génération, un couple par croisement."""

    def test_givenComplementaryPairs_whenRun_thenOneRecordPerGenerationWithOnePairPerCrossover(self) -> None:
        instance = load_instance(ProjectPaths.DATA_DIR / SCRIPTED_INSTANCE)
        sink = MemorySink()
        hub = ObservationHub(sinks=(sink,))
        settings = AssemblySettings(population_size=GA_POPULATION, crossover_count=GA_CROSSOVERS,
                                    mutation_count=GA_MUTATIONS, generations=GA_GENERATIONS, local_search=False,
                                    initial_local_search=False)
        strategies = StrategyChoices(parent_selector=StrategyChoice(StrategyNames.COMPLEMENTARY_PAIRS))
        Memetic(build_block_memetic_config(instance, settings, hub, strategies=strategies)).run()
        records = [record for record in sink.records if record["event"] == ComplementaryRecordNames.PARENT_PAIRING]
        self.assertEqual([record[ComplementaryFields.GENERATION] for record in records],
                         list(range(GA_GENERATIONS + 1)))
        self.assertEqual(records[0][ComplementaryFields.PAIRS], 0)
        for record in records[1:]:
            with self.subTest(generation=record[ComplementaryFields.GENERATION]):
                self.assertEqual(record[ComplementaryFields.PAIRS], GA_CROSSOVERS)
                self.assertLessEqual(record[ComplementaryFields.FALLBACKS], GA_CROSSOVERS)


if __name__ == "__main__":
    unittest.main()
