"""Tests du témoin « GA seul » : ``IdentityLocalSolver`` et le réglage ``local_search`` de l'assemblage (étape 10i).

Tests écrits par Claude. Sans MiniZinc : avec ``local_search = False``, aucune exécution n'appelle le solveur, ce que
les tests de bout en bout vérifient en faisant tourner le moteur sur bench_1.
"""

import random
import unittest
from dataclasses import replace

from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding
from src.ga.initialization import RandomBlockInitializer
from src.memetic.assembly import AssemblyDefaults, AssemblySettings, build_block_memetic_config
from src.memetic.engine import Memetic
from src.memetic.local_search import IdentityLocalSolver, MiniZincLocalSolver, Release
from src.memetic.solver import SolveOutcome, SolverStatistics
from src.observability.events import GenerationEnded, LocalSearchDone
from src.observability.hub import ObservationHub
from src.utils.io import load_instance

SEED: int = 2026
BENCH_FILE: str = "bench_1.json"
FOCUS_EMPLOYEE: int = 1
# Une petite exécution : 6 individus, 2 croisements (4 enfants) et 2 mutants par génération, 5 générations.
GA_ONLY_SETTINGS: AssemblySettings = AssemblySettings(
    population_size=6, crossover_count=2, mutation_count=2, generations=5, master_seed=SEED,
    local_search=False, initial_local_search=True,
)
CHILDREN_PER_GENERATION: int = 2 * 2 + 2


class EventSpy:
    """Garde les événements ``LocalSearchDone`` et le meilleur coût de chaque génération."""

    def __init__(self) -> None:
        self.searches: list[LocalSearchDone] = []
        self.best_costs: list[int] = []

    def on_event(self, event: object) -> list:
        if isinstance(event, LocalSearchDone):
            self.searches.append(event)
        if isinstance(event, GenerationEnded):
            self.best_costs.append(min(individual.cost.total for individual in event.population))
        return []


class TestIdentityLocalSolver(unittest.TestCase):
    """Le solveur identité rend l'horaire reçu, sans effort."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = load_instance(ProjectPaths.DATA_DIR / BENCH_FILE)
        encoding = BlockEncoding()
        genome = RandomBlockInitializer(cls.instance, encoding).random_genome(random.Random(SEED))
        cls.horaire = encoding.decode(genome)
        cls.solver = IdentityLocalSolver()

    def test_improve_returns_the_same_schedule(self) -> None:
        result = self.solver.improve(self.horaire, random.Random(SEED))
        self.assertIs(result.horaire, self.horaire)

    def test_no_solution_nothing_released_no_effort(self) -> None:
        result = self.solver.improve(self.horaire, random.Random(SEED))
        self.assertEqual(result.outcome, SolveOutcome.NO_SOLUTION)
        self.assertEqual(result.release, Release())
        self.assertEqual(result.statistics, SolverStatistics())

    def test_focused_search_ignores_the_focus(self) -> None:
        focus = Release(employees=frozenset({FOCUS_EMPLOYEE}))
        result = self.solver.improve_focused(self.horaire, random.Random(SEED), focus)
        self.assertIs(result.horaire, self.horaire)
        self.assertEqual(result.release, Release())

    def test_random_state_is_not_used(self) -> None:
        rng = random.Random(SEED)
        self.solver.improve(self.horaire, rng)
        self.assertEqual(rng.random(), random.Random(SEED).random())


class TestAssemblyWithoutLocalSearch(unittest.TestCase):
    """Le réglage ``local_search`` de l'assemblage."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = load_instance(ProjectPaths.DATA_DIR / BENCH_FILE)

    def test_local_search_is_on_by_default(self) -> None:
        self.assertTrue(AssemblyDefaults.LOCAL_SEARCH)
        config = build_block_memetic_config(self.instance, AssemblySettings())
        self.assertIsInstance(config.local_solver, MiniZincLocalSolver)

    def test_off_gives_the_identity_solver(self) -> None:
        config = build_block_memetic_config(self.instance, GA_ONLY_SETTINGS)
        self.assertIsInstance(config.local_solver, IdentityLocalSolver)

    def test_off_means_no_search_at_initialization_even_if_asked(self) -> None:
        config = build_block_memetic_config(self.instance, GA_ONLY_SETTINGS)
        self.assertIsNone(config.initializer.local_solver)

    def test_initial_search_still_follows_its_setting_when_on(self) -> None:
        settings = replace(GA_ONLY_SETTINGS, local_search=True, initial_local_search=False)
        config = build_block_memetic_config(self.instance, settings)
        self.assertIsNone(config.initializer.local_solver)


class TestGaOnlyRun(unittest.TestCase):
    """Une exécution complète sans solveur, sur bench_1."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = load_instance(ProjectPaths.DATA_DIR / BENCH_FILE)

    def run_once(self) -> tuple[object, EventSpy]:
        hub = ObservationHub()
        spy = EventSpy()
        hub.subscribe(spy)
        result = Memetic(build_block_memetic_config(self.instance, GA_ONLY_SETTINGS, hub)).run()
        return result, spy

    def test_every_child_is_evaluated_without_effort(self) -> None:
        _, spy = self.run_once()
        self.assertEqual(len(spy.searches), GA_ONLY_SETTINGS.generations * CHILDREN_PER_GENERATION)
        for event in spy.searches:
            self.assertEqual(event.result.statistics, SolverStatistics())

    def test_best_cost_never_rises(self) -> None:
        # Sélection « plus » : le meilleur individu survit d'une génération à l'autre (sans restart ici).
        _, spy = self.run_once()
        self.assertEqual(spy.best_costs, sorted(spy.best_costs, reverse=True))

    def test_same_seed_same_run(self) -> None:
        first, _ = self.run_once()
        second, _ = self.run_once()
        self.assertEqual(first.best.genome, second.best.genome)


if __name__ == "__main__":
    unittest.main()
