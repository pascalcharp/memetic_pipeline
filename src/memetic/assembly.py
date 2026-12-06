"""Assemblage du moteur mémétique avec les vrais composants (sous-étape 9-intégration).

``build_block_memetic_config`` construit une ``MemeticConfig[BlockGenome]`` complète pour une instance : encodage par
blocs (D1), opérateurs de 7b, sélecteurs de 7a, gestion de la population de 8, et ``MiniZincLocalSolver`` branché sur
CP-SAT avec le modèle assoupli (D12), en monothread et sous limite d'effort déterministe (D10), pour que deux
exécutions de même graine soient identiques.

Les paramètres numériques viennent de ``AssemblySettings`` (valeurs par défaut dans ``AssemblyDefaults``). Le
croisement et la mutation sont choisis par leur nom (``StrategyChoices``, catalogue de l'étape 10c) ; sans choix, on
obtient la configuration de référence du prototype. Le critère d'arrêt et le voisinage de la recherche locale passent
aussi par le catalogue (étape 10k).
"""

from dataclasses import dataclass

from src.ga.chromosome import BlockGenome, BlockEncoding
from src.ga.initialization import DurationSampling, RandomBlockInitializer
from src.ga.population import (
    AgeLayeredSurvivorSelector,
    EliteRestart,
    PlusSurvivorSelector,
    PopulationDefaults,
    StagnationCriterion,
    SurvivorSelector,
)
from src.ga.selection import SelectionDefaults, UniformMutableSelector
from src.memetic.catalog import BuildContext, StrategyCatalog, StrategyChoices, StrategyRoles
from src.memetic.config import MemeticConfig, MemeticDefaults
from src.memetic.executor import SequentialExecutor
from src.memetic.local_search import IdentityLocalSolver, LocalSolver, MiniZincLocalSolver, NeighborhoodDefaults
from src.memetic.solver import SolverDefaults, CpSatAdapter, SolverOptions, DeterministicTimeLimit, ModelVariants
from src.model.evaluation import CostEvaluator
from src.observability.hub import ObservationHub
from src.utils.io import ProblemInstance


class AssemblyDefaults:
    """Valeurs par défaut de l'assemblage de référence (petites, pour un prototype sur bench_1)."""

    POPULATION_SIZE: int = 6
    CROSSOVER_COUNT: int = 2
    MUTATION_COUNT: int = 2
    GENERATIONS: int = 5
    MASTER_SEED: int = 0
    TOURNAMENT_SIZE: int = SelectionDefaults.TOURNAMENT_SIZE
    STAGNATION_GENERATIONS: int = PopulationDefaults.STAGNATION_GENERATIONS
    ELITE_COUNT: int = PopulationDefaults.RESTART_ELITE_COUNT
    NEIGHBORHOOD_SIZE: int = NeighborhoodDefaults.RANDOM_EMPLOYEE_COUNT
    DETERMINISTIC_TIME_UNITS: float = SolverDefaults.DETERMINISTIC_TIME_UNITS
    # Les individus de l'initialisation (et du restart) passent aussi par le LocalSolver (option de l'étape 6).
    INITIAL_LOCAL_SEARCH: bool = True
    # Étape 10k : les individus faisables sont ré-optimisés avec le modèle de référence (couverture dure).
    HARD_MODEL_WHEN_FEASIBLE: bool = False
    # Étape 10k : recherche libre de CP-SAT dans les sous-problèmes (SolverOptions.free_search).
    FREE_SEARCH: bool = SolverDefaults.FREE_SEARCH
    # Étape 10i, témoin « GA seul » : False remplace le LocalSolver par IdentityLocalSolver (aucun appel au solveur),
    # y compris à l'initialisation et au restart.
    LOCAL_SEARCH: bool = True
    # Étape 10i : loi des durées des quarts tirés à l'initialisation et au restart (DurationSampling).
    DURATION_SAMPLING: str = DurationSampling.MULTINOMIAL
    # Étape 10i, structure par âge (d'après ALPS) : immigrants par génération, places réservées aux jeunes lignées
    # (0 : PlusSurvivorSelector) et âge maximal d'une jeune lignée.
    IMMIGRANT_COUNT: int = MemeticDefaults.IMMIGRANT_COUNT
    YOUNG_SLOTS: int = PopulationDefaults.YOUNG_SLOTS
    YOUNG_MAX_AGE: int = PopulationDefaults.YOUNG_MAX_AGE


@dataclass(frozen=True)
class AssemblySettings:
    """Paramètres de l'assemblage de référence.

    Les paramètres du moteur (``population_size``, ``crossover_count``, ``mutation_count``, ``master_seed``) vont
    dans ``MemeticConfig``, qui les valide. Les autres paramètres sont validés par les composants qui les reçoivent
    (``TournamentSelector``, ``StagnationCriterion``, ``EliteRestart``, ``RandomEmployeesNeighborhood``,
    ``GenerationLimit``, ``DeterministicTimeLimit``).
    """

    population_size: int = AssemblyDefaults.POPULATION_SIZE
    crossover_count: int = AssemblyDefaults.CROSSOVER_COUNT
    mutation_count: int = AssemblyDefaults.MUTATION_COUNT
    generations: int = AssemblyDefaults.GENERATIONS
    master_seed: int = AssemblyDefaults.MASTER_SEED
    tournament_size: int = AssemblyDefaults.TOURNAMENT_SIZE
    stagnation_generations: int = AssemblyDefaults.STAGNATION_GENERATIONS
    elite_count: int = AssemblyDefaults.ELITE_COUNT
    neighborhood_size: int = AssemblyDefaults.NEIGHBORHOOD_SIZE
    deterministic_time_units: float = AssemblyDefaults.DETERMINISTIC_TIME_UNITS
    initial_local_search: bool = AssemblyDefaults.INITIAL_LOCAL_SEARCH
    hard_model_when_feasible: bool = AssemblyDefaults.HARD_MODEL_WHEN_FEASIBLE
    free_search: bool = AssemblyDefaults.FREE_SEARCH
    local_search: bool = AssemblyDefaults.LOCAL_SEARCH
    duration_sampling: str = AssemblyDefaults.DURATION_SAMPLING
    immigrant_count: int = AssemblyDefaults.IMMIGRANT_COUNT
    young_slots: int = AssemblyDefaults.YOUNG_SLOTS
    young_max_age: int = AssemblyDefaults.YOUNG_MAX_AGE


def build_block_memetic_config(
        instance: ProblemInstance,
        settings: AssemblySettings = AssemblySettings(),
        dispatcher: ObservationHub | None = None,
        strategies: StrategyChoices = StrategyChoices(),
) -> MemeticConfig[BlockGenome]:
    """Configuration complète du moteur pour ``instance``, avec les vrais composants.

    Composants attendus :
        - encodage : ``BlockEncoding`` ;
        - ``LocalSolver`` : ``MiniZincLocalSolver(instance, adapter, neighborhood, evaluator)``, avec
          ``CpSatAdapter(SolverOptions(limit=DeterministicTimeLimit(settings.deterministic_time_units),
          free_search=settings.free_search), model=ModelVariants.RELAXED)`` (monothread et graine par défaut de
          ``SolverOptions``) et
          le voisinage créé par le catalogue à partir de ``strategies.neighborhood`` (étape 10k), par défaut
          ``RandomEmployeesNeighborhood(instance, size=settings.neighborhood_size)`` ; si
          ``settings.hard_model_when_feasible`` (étape 10k), un second ``CpSatAdapter`` avec
          ``model=ModelVariants.REFERENCE`` et la même limite, comme ``feasible_adapter`` ;
        - évaluateur : ``CostEvaluator(instance)``, le même objet pour le ``LocalSolver``, le moteur et le restart ;
        - initialiseur : ``RandomBlockInitializer(instance, encoding)``, avec ``local_solver`` si
          ``settings.initial_local_search`` est vrai ; le même objet pour le moteur et le restart ;
        - témoin « GA seul » (étape 10i) : si ``settings.local_search`` est faux, le ``LocalSolver`` est
          ``IdentityLocalSolver()`` (aucun appel au solveur), et l'initialiseur n'en reçoit pas ;
        - loi des durées des quarts tirés (étape 10i) : ``settings.duration_sampling`` (``DurationSampling``) ;
        - sélection : le sélecteur de parents créé par le catalogue à partir de ``strategies.parent_selector``
          (étape 10i), par défaut ``TournamentSelector(settings.tournament_size)`` ; ``distant_pairs`` est abonné à
          ``dispatcher`` ; et ``UniformMutableSelector()`` ;
        - variation : créés par le catalogue (``StrategyCatalog``) à partir de ``strategies`` ; par défaut
          ``UniformGeneCrossover()`` et ``ShiftStartMutation(instance)`` ;
        - population : ``PlusSurvivorSelector()``, ou, si ``settings.young_slots`` > 0 (structure par âge, étape 10i),
          ``AgeLayeredSurvivorSelector(settings.young_slots, settings.young_max_age)`` ;
          ``StagnationCriterion(settings.stagnation_generations)``,
          ``EliteRestart(initializer, evaluator, settings.elite_count)`` ; ``settings.immigrant_count`` immigrants
          par génération (``MemeticConfig.immigrant_count``) ;
        - arrêt : créé par le catalogue à partir de ``strategies.termination`` ; par défaut
          ``GenerationLimit(settings.generations)`` ; ``effort_budget`` (étape 10k) est abonné à ``dispatcher`` et
          plafonné à ``settings.generations`` ;
        - ``dispatcher`` : celui reçu, ou un ``ObservationHub()`` neuf s'il vaut ``None``.

    Chaque appel construit des composants neufs : le critère de convergence a un état, donc une configuration ne
    sert qu'à une exécution.

    Raises:
        UnknownOperatorError, InvalidOperatorParametersError, ReservedStrategyParameterError: si ``strategies``
            nomme une stratégie inconnue ou lui donne des paramètres qui ne conviennent pas (voir ``StrategyCatalog``).
        InvalidTerminationParameterError: si le critère d'arrêt choisi reçoit un budget ou une métrique invalide.
        InvalidNeighborhoodError: si le voisinage choisi reçoit une taille invalide.
    """
    encoding = BlockEncoding()

    solver_options = SolverOptions(
        limit=DeterministicTimeLimit(settings.deterministic_time_units), free_search=settings.free_search
    )
    solver_adaptor = CpSatAdapter(solver_options, model=ModelVariants.RELAXED)
    feasible_adapter = None
    if settings.hard_model_when_feasible:
        feasible_adapter = CpSatAdapter(solver_options, model=ModelVariants.REFERENCE)
    if dispatcher is None:
        dispatcher = ObservationHub()
    catalog = StrategyCatalog()
    context = BuildContext(
        instance=instance,
        encoding=encoding,
        dispatcher=dispatcher,
        generations=settings.generations,
        neighborhood_size=settings.neighborhood_size,
        tournament_size=settings.tournament_size,
    )
    neighborhood = catalog.create(StrategyRoles.NEIGHBORHOOD, strategies.neighborhood, context)
    evaluator = CostEvaluator(instance)
    local_solver: LocalSolver
    if settings.local_search:
        local_solver = MiniZincLocalSolver(instance, solver_adaptor, neighborhood, evaluator, feasible_adapter)
    else:
        local_solver = IdentityLocalSolver()
    initial_solver = local_solver if settings.local_search and settings.initial_local_search else None
    initializer = RandomBlockInitializer(instance, encoding, initial_solver, settings.duration_sampling)
    crossover = catalog.create(StrategyRoles.CROSSOVER, strategies.crossover, context)
    mutation = catalog.create(StrategyRoles.MUTATION, strategies.mutation, context)
    termination = catalog.create(StrategyRoles.TERMINATION, strategies.termination, context)
    parent_selector = catalog.create(StrategyRoles.PARENT_SELECTOR, strategies.parent_selector, context)

    return MemeticConfig(
        encoding=encoding,
        initializer=initializer,
        parent_selector=parent_selector,
        crossover=crossover,
        mutable_selector=UniformMutableSelector(),
        mutation=mutation,
        local_solver=local_solver,
        evaluator=evaluator,
        survivor_selector=survivor_selector(settings),
        convergence=StagnationCriterion(settings.stagnation_generations),
        restart=EliteRestart(initializer=initializer, evaluator=evaluator, elite_count=settings.elite_count),
        termination=termination,
        population_size=settings.population_size,
        crossover_count=settings.crossover_count,
        mutation_count=settings.mutation_count,
        master_seed=settings.master_seed,
        dispatcher=dispatcher,
        executor=SequentialExecutor(),
        immigrant_count=settings.immigrant_count,
    )


def survivor_selector(settings: AssemblySettings) -> SurvivorSelector:
    """``AgeLayeredSurvivorSelector`` si des places sont réservées aux jeunes, ``PlusSurvivorSelector`` sinon.

    Raises:
        InvalidPopulationParameterError: si ``settings.young_slots`` est négatif ou ``settings.young_max_age``
            invalide (avec des places réservées).
    """
    if settings.young_slots == PopulationDefaults.YOUNG_SLOTS:
        return PlusSurvivorSelector()
    return AgeLayeredSurvivorSelector(settings.young_slots, settings.young_max_age)
