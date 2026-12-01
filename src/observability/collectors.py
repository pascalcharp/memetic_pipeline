"""Collecteurs de mesures (décision D8) : ils transforment les événements du moteur en enregistrements.

Un collecteur reçoit chaque événement (``events.py``) et rend zéro, un ou plusieurs enregistrements
(``events.make_record``), que ``ObservationHub`` écrit dans les destinations. Il peut garder un état d'un événement
à l'autre (par exemple des compteurs cumulés).

Règles (D8) :
    - un collecteur ne consomme **jamais** le générateur aléatoire du moteur ; s'il échantillonne, il a le sien ;
    - les valeurs des enregistrements sont des types simples de Python (``int``, ``float``, ``str``, listes,
      dictionnaires), jamais des types numpy : convertir avec ``int(...)`` ou ``float(...)`` ;
    - bibliothèque standard seulement (``statistics`` pour moyenne, médiane, écart-type).

Collecteurs prévus (étape 8b, Mély) : coût, diversité, taux de faisabilité par opérateur, charge du solveur (D10).
Étape 10k : taille des sous-problèmes (``SubproblemSizeCollector``).
Étape 10i : distance des enfants à leurs parents (``OffspringDistanceCollector``).
"""

from abc import ABC, abstractmethod
from collections import Counter
from dataclasses import dataclass
from statistics import mean, median, pstdev

from src.ga.individual import Individu
from src.memetic.solver import SolverStatistics
from src.model.distance import nearest_and_farthest, schedule_distance
from src.model.horaire import Horaire
from src.observability.events import (
    Event, 
    GenerationEnded,  
    IndividualCreated,
    LocalSearchDone,
    OffspringCreated,
    Record,
    RunEnded, 
    RunStarted,
    make_record,
)


class CollectorDefaults:
    """Paramètres par défaut des collecteurs."""

    # DiversityCollector : une mesure toutes les N générations (la diversité génotypique compare des génomes).
    DIVERSITY_EVERY_GENERATIONS: int = 1
    MIN_DIVERSITY_EVERY_GENERATIONS: int = 1
    # OffspringDistanceCollector : largeur des classes de distance normalisée au parent le plus proche.
    DISTANCE_BIN_WIDTH: float = 0.05
    MIN_DISTANCE_BIN_WIDTH_EXCLUSIVE: float = 0.0
    MAX_DISTANCE_BIN_WIDTH: float = 1.0
    # Chiffres gardés pour le quotient distance / largeur et pour la borne inférieure d'une classe (évite
    # 0.15000000000000002, et 0,15 classé dans la classe 0,10).
    DISTANCE_BIN_DIGITS: int = 6


class RecordNames:
    """Types des enregistrements produits par les collecteurs (champ ``event`` de l'enregistrement)."""

    COST_STATISTICS: str = "cost_statistics"
    DIVERSITY: str = "diversity"
    FEASIBILITY_RATES: str = "feasibility_rates"
    SOLVER_EFFORT: str = "solver_effort"
    SUBPROBLEM_SIZES: str = "subproblem_sizes"
    OFFSPRING_DISTANCES: str = "offspring_distances"


class Scopes:
    """Portée des valeurs d'un enregistrement de ``FeasibilityRateCollector`` ou de ``SolverEffortCollector``."""

    # Valeurs de la seule génération qui vient de finir (enregistrement émis à GenerationEnded).
    GENERATION: str = "generation"
    # Valeurs de toute l'exécution (enregistrement émis à RunEnded).
    CUMULATIVE: str = "cumulative"


class RecordFields:
    """Champs communs aux enregistrements des collecteurs."""

    GENERATION: str = "generation"
    SCOPE: str = "scope"


class CostStatisticsFields:
    """Champs de ``RecordNames.COST_STATISTICS``."""

    SIZE: str = "size"
    FEASIBLE_COUNT: str = "feasible_count"
    TOTAL_MIN: str = "total_min"
    TOTAL_MEAN: str = "total_mean"
    TOTAL_MEDIAN: str = "total_median"
    TOTAL_MAX: str = "total_max"
    TOTAL_STDEV: str = "total_stdev"
    UNDER_COVERAGE_MEAN: str = "under_coverage_mean"
    OVER_COVERAGE_MEAN: str = "over_coverage_mean"
    COVERAGE_VIOLATIONS_MEAN: str = "coverage_violations_mean"
    QUASI_HARD_CELLS_MEAN: str = "quasi_hard_cells_mean"


class DiversityFields:
    """Champs de ``RecordNames.DIVERSITY``."""

    GENOTYPIC: str = "genotypic_diversity"
    PHENOTYPIC: str = "phenotypic_diversity"
    DISTINCT_COSTS: str = "distinct_costs"


class FeasibilityFields:
    """Champs de ``RecordNames.FEASIBILITY_RATES``."""

    ORIGIN: str = "origin"
    OPERATOR: str = "operator"
    COUNT: str = "count"
    FEASIBLE_BEFORE: str = "feasible_before"
    FEASIBLE_AFTER: str = "feasible_after"
    RATE_BEFORE: str = "rate_before"
    RATE_AFTER: str = "rate_after"


class SolverEffortFields:
    """Champs de ``RecordNames.SOLVER_EFFORT``."""

    CALLS: str = "calls"
    NODES: str = "nodes"
    FAILURES: str = "failures"
    PROPAGATIONS: str = "propagations"
    SOLVE_TIME_SECONDS: str = "solve_time_seconds"
    DETERMINISTIC_TIME: str = "deterministic_time"


class SubproblemSizeFields:
    """Champs de ``RecordNames.SUBPROBLEM_SIZES``, en plus de ceux de ``SolverEffortFields``."""

    ORIGIN: str = "origin"
    FREED_VARIABLES: str = "freed_variables"
    SOLUTIONS: str = "solutions"
    IMPROVED: str = "improved"
    FEASIBLE_AFTER: str = "feasible_after"


class OffspringDistanceFields:
    """Champs de ``RecordNames.OFFSPRING_DISTANCES``. Les distances sont normalisées (``ScheduleDistance.normalized``,
    dans [0, 1]) ; les champs ``*_sum`` sont des sommes sur les enfants du groupe, à diviser par ``count``."""

    ORIGIN: str = "origin"
    OPERATOR: str = "operator"
    NEAREST_BIN: str = "nearest_bin"
    BIN_WIDTH: str = "bin_width"
    COUNT: str = "count"
    FEASIBLE_BEFORE: str = "feasible_before"
    FEASIBLE_AFTER: str = "feasible_after"
    IMPROVED: str = "improved"
    NEAREST_BEFORE_SUM: str = "nearest_before_sum"
    FARTHEST_BEFORE_SUM: str = "farthest_before_sum"
    NEAREST_AFTER_SUM: str = "nearest_after_sum"
    FARTHEST_AFTER_SUM: str = "farthest_after_sum"
    SEARCH_MOVE_SUM: str = "search_move_sum"
    SURVIVED: str = "survived"
    PARENTS_DISTANCE_SUM: str = "parents_distance_sum"
    BALANCE_SUM: str = "balance_sum"
    BALANCE_COUNT: str = "balance_count"


class CollectorMessages:
    """Gabarits des messages d'erreur des collecteurs."""

    INVALID_DIVERSITY_EVERY: str = (
        "La diversité se mesure toutes les N générations, N au moins {minimum} ; trouvé {value}."
    )
    INVALID_POPULATION: str = (
        "La population doit être non vide et tous ses individus doivent être évalués."
    )
    INVALID_BIN_WIDTH: str = "La largeur des classes de distance doit être dans ]{minimum}, {maximum}] ; trouvé {value}."

class CollectorError(Exception):
    """Erreur de base des collecteurs."""


class InvalidCollectorParameterError(CollectorError):
    """Un paramètre de collecteur est hors de son domaine."""

class InvalidPopulationError(CollectorError):
    """Une population est vide ou contient un individu non évalué."""

# ---------------------------------------------------------------------------------------------------------------------
# Interface
# ---------------------------------------------------------------------------------------------------------------------

class MetricCollector(ABC):
    """Calcule des mesures à partir des événements du moteur."""

    @abstractmethod
    def on_event(self, event: Event) -> list[Record]:
        """Enregistrements produits en réponse à ``event`` ; liste vide si l'événement ne concerne pas ce collecteur.

        Ne consomme jamais le générateur aléatoire du moteur.
        """


# ---------------------------------------------------------------------------------------------------------------------
# Implémentations (à écrire, étape 8b)
# ---------------------------------------------------------------------------------------------------------------------

class CostStatisticsCollector(MetricCollector):
    """À chaque ``GenerationEnded`` : un enregistrement ``RecordNames.COST_STATISTICS`` ; rien pour les autres
    événements.

    Champs (``RecordFields``, ``CostStatisticsFields``) : ``generation`` ; ``size`` (taille de la population) ;
    ``feasible_count`` (individus dont ``cost.is_feasible``) ; ``total_min``, ``total_mean``, ``total_median``,
    ``total_max``, ``total_stdev`` de ``cost.total`` (écart-type de population, ``statistics.pstdev`` : 0 pour un
    seul individu) ; moyennes du coût décomposé : ``under_coverage_mean``, ``over_coverage_mean``,
    ``coverage_violations_mean``, ``quasi_hard_cells_mean``. Les moyennes et l'écart-type sont des ``float``."""

    def on_event(self, event: Event) -> list[Record]:
        # On calcule les statistiques seulement à la fin d'une génération.
        if not isinstance(event, GenerationEnded):
            return []

        population = event.population
        costs = [individu.cost for individu in population]

        # La population doit être non vide et évaluée.
        if not costs or any(cost is None for cost in costs):
            raise InvalidPopulationError(CollectorMessages.INVALID_POPULATION)

        totals = [int(cost.total) for cost in costs]

        record = make_record(
            RecordNames.COST_STATISTICS,
            **{
                RecordFields.GENERATION: int(event.generation),
                CostStatisticsFields.SIZE: len(population),
                CostStatisticsFields.FEASIBLE_COUNT: sum(
                    1 for cost in costs if cost.is_feasible
                ),
                CostStatisticsFields.TOTAL_MIN: min(totals),
                CostStatisticsFields.TOTAL_MEAN: float(mean(totals)),
                CostStatisticsFields.TOTAL_MEDIAN: float(median(totals)),
                CostStatisticsFields.TOTAL_MAX: max(totals),
                CostStatisticsFields.TOTAL_STDEV: float(pstdev(totals)),
                CostStatisticsFields.UNDER_COVERAGE_MEAN: float(
                    mean(cost.under_coverage_cost for cost in costs)
                ),
                CostStatisticsFields.OVER_COVERAGE_MEAN: float(
                    mean(cost.over_coverage_cost for cost in costs)
                ),
                CostStatisticsFields.COVERAGE_VIOLATIONS_MEAN: float(
                    mean(cost.coverage_violations for cost in costs)
                ),
                CostStatisticsFields.QUASI_HARD_CELLS_MEAN: float(
                    mean(cost.quasi_hard_cells for cost in costs)
                ),
            },
        )

        return [record]


class DiversityCollector(MetricCollector):
    """À chaque ``GenerationEnded`` dont la génération est un multiple de ``every`` (la génération 0 comprise) :
    un enregistrement ``RecordNames.DIVERSITY`` ; rien pour les autres événements.

    Champs (``RecordFields``, ``DiversityFields``) : ``generation`` ;
        - ``genotypic_diversity`` : nombre de génomes distincts une fois les gènes triés (insensible à la
          permutation des employés), divisé par la taille de la population (``float`` dans ]0, 1]) ;
        - ``phenotypic_diversity`` : nombre de grilles « employé × période » distinctes
          (``Horaire.to_grid(period_count)``), divisé par la taille de la population ;
        - ``distinct_costs`` : nombre de valeurs distinctes de ``cost.total``."""

    def __init__(self, period_count: int, every: int = CollectorDefaults.DIVERSITY_EVERY_GENERATIONS) -> None:
        """
        Raises:
            InvalidCollectorParameterError: si ``every < CollectorDefaults.MIN_DIVERSITY_EVERY_GENERATIONS``.
        """
        if every < CollectorDefaults.MIN_DIVERSITY_EVERY_GENERATIONS:
            raise InvalidCollectorParameterError(CollectorMessages.INVALID_DIVERSITY_EVERY.format(
                minimum=CollectorDefaults.MIN_DIVERSITY_EVERY_GENERATIONS, value=every
            ))
        self.period_count = period_count
        self.every = every

    def on_event(self, event: Event) -> list[Record]:
        # On mesure la diversité uniquement à la fin des générations prévues.
        if not isinstance(event, GenerationEnded):
            return []

        if event.generation % self.every != 0:
            return []

        population = event.population
        if not population or any(individu.cost is None for individu in population):
            raise InvalidPopulationError(CollectorMessages.INVALID_POPULATION)

        # Diversité génotypique : l'ordre des employés ne compte pas.
        genotypes: set[frozenset[tuple[object, int]]] = {
            frozenset(Counter(individu.genome).items())
            for individu in population
}

        # Diversité phénotypique : comparaison des grilles employé × période.
        phenotypes: set[tuple[tuple[int, ...], ...]] = set()
        for individu in population:
            grid = individu.horaire.to_grid(self.period_count)
            canonical_grid = tuple(tuple(row) for row in grid.tolist())
            phenotypes.add(canonical_grid)

        # Nombre de coûts totaux distincts.
        distinct_costs = len({
            int(individu.cost.total)
            for individu in population
        })

        size = len(population)

        return [
            make_record(
                RecordNames.DIVERSITY,
                **{
                    RecordFields.GENERATION: int(event.generation),
                    DiversityFields.GENOTYPIC: float(len(genotypes) / size),
                    DiversityFields.PHENOTYPIC: float(len(phenotypes) / size),
                    DiversityFields.DISTINCT_COSTS: int(distinct_costs),
                },
            )
        ]

@dataclass
class _FeasibilityCounts:
    """Compteurs de faisabilité pour un groupe (origine, opérateur)."""
    count: int = 0
    feasible_before: int = 0
    feasible_after: int = 0

class FeasibilityRateCollector(MetricCollector):
    """Taux de faisabilité (``cost.is_feasible``) avant et après le ``LocalSolver``, par groupe (origine, opérateur),
    à partir des ``LocalSearchDone`` (``cost_before``, ``cost_after``). C'est la mesure de la première expérience
    de l'étape 10.

    Un enregistrement ``RecordNames.FEASIBILITY_RATES`` par groupe vu :
        - à chaque ``GenerationEnded`` : ``scope`` = ``Scopes.GENERATION``, les appels de cette génération
          seulement ; ``generation`` = celle de l'événement ;
        - à ``RunEnded`` : ``scope`` = ``Scopes.CUMULATIVE``, tous les appels de l'exécution ;
          ``generation`` = ``RunEnded.generations``.
    Un groupe sans appel dans la portée ne produit pas d'enregistrement (pas de division par zéro).

    Champs (``RecordFields``, ``FeasibilityFields``) : ``generation``, ``scope``, ``origin``, ``operator`` (``None``
    pour l'initialisation et le restart), ``count`` (nombre d'appels), ``feasible_before``, ``feasible_after``
    (nombres de faisables), ``rate_before``, ``rate_after`` (``float`` dans [0, 1])."""
    def __init__(self) -> None:
        self._generation_stats: dict[tuple[str, str | None], _FeasibilityCounts] = {}
        self._cumulative_stats: dict[tuple[str, str | None], _FeasibilityCounts] = {}

    @staticmethod
    def _update(
        stats: dict[tuple[str, str | None], _FeasibilityCounts],
        event: LocalSearchDone,
    ) -> None:
        key = (event.origin, event.operator)

        if key not in stats:
            stats[key] = _FeasibilityCounts()

        stats[key].count += 1
        stats[key].feasible_before += int(event.cost_before.is_feasible)
        stats[key].feasible_after += int(event.cost_after.is_feasible)

    @staticmethod
    def _make_records(
        stats: dict[tuple[str, str | None], _FeasibilityCounts],
        generation: int,
        scope: str,
    ) -> list[Record]:
        records: list[Record] = []

        for (origin, operator), counts in stats.items():
            records.append(
                make_record(
                    RecordNames.FEASIBILITY_RATES,
                    **{
                        RecordFields.GENERATION: int(generation),
                        RecordFields.SCOPE: scope,
                        FeasibilityFields.ORIGIN: origin,
                        FeasibilityFields.OPERATOR: operator,
                        FeasibilityFields.COUNT: counts.count,
                        FeasibilityFields.FEASIBLE_BEFORE: counts.feasible_before,
                        FeasibilityFields.FEASIBLE_AFTER: counts.feasible_after,
                        FeasibilityFields.RATE_BEFORE: float(
                            counts.feasible_before / counts.count
                        ),
                        FeasibilityFields.RATE_AFTER: float(
                            counts.feasible_after / counts.count
                        ),
                    },
                )
            )

        return records


    def on_event(self, event: Event) -> list[Record]:
        if isinstance(event, RunStarted):
            self._generation_stats.clear()
            self._cumulative_stats.clear()
            return []
        if isinstance(event, LocalSearchDone):
            self._update(self._generation_stats, event)
            self._update(self._cumulative_stats, event)
            return []

        if isinstance(event, GenerationEnded):
            records = self._make_records(
                self._generation_stats,
                event.generation,
                Scopes.GENERATION,
            )
            self._generation_stats.clear()
            return records

        if isinstance(event, RunEnded):
            return self._make_records(
                self._cumulative_stats,
                event.generations,
                Scopes.CUMULATIVE,
            )

        return []


@dataclass
class _SolverEffortCounts:
    """Statistiques cumulées des appels au solveur."""

    calls: int = 0
    nodes: int | None = None
    failures: int | None = None
    propagations: int | None = None
    solve_time_seconds: float | None = None
    deterministic_time: float | None = None

    def add(self, statistics: SolverStatistics) -> None:
        """Additionne les statistiques rapportées par un appel."""
        self.calls += 1

        if statistics.nodes is not None:
            self.nodes = (self.nodes or 0) + statistics.nodes

        if statistics.failures is not None:
            self.failures = (self.failures or 0) + statistics.failures

        if statistics.propagations is not None:
            self.propagations = (
                (self.propagations or 0) + statistics.propagations
            )

        if statistics.solve_time is not None:
            seconds = statistics.solve_time.total_seconds()
            self.solve_time_seconds = (
                (self.solve_time_seconds or 0.0) + seconds
            )

        if statistics.deterministic_time is not None:
            self.deterministic_time = (self.deterministic_time or 0.0) + statistics.deterministic_time


class SolverEffortCollector(MetricCollector):
    """Charge du solveur (D10), à partir de ``LocalSearchDone.result.statistics``.

    Un enregistrement ``RecordNames.SOLVER_EFFORT`` :
        - à chaque ``GenerationEnded`` : ``scope`` = ``Scopes.GENERATION``, les appels de cette génération
          seulement (``calls`` = 0 s'il n'y en a eu aucun) ;
        - à ``RunEnded`` : ``scope`` = ``Scopes.CUMULATIVE``, la charge cumulée de toute l'exécution ;
          ``generation`` = ``RunEnded.generations``.

    Champs (``RecordFields``, ``SolverEffortFields``) : ``generation``, ``scope``, ``calls`` ; ``nodes``,
    ``failures``, ``propagations`` : somme des valeurs rapportées (une statistique ``None`` n'est pas comptée ;
    ``None`` si aucun appel de la portée ne l'a rapportée) ; ``solve_time_seconds`` : somme des ``solve_time`` en
    secondes (``float``), même règle pour ``None`` ; ``deterministic_time`` : somme des temps déterministes consommés
    (étape 10d, unités de ``DeterministicTimeLimit``), même règle. ``solve_time`` n'est pas déterministe (D8) ; les
    autres le sont sous limite déterministe."""

    def __init__(self) -> None:
        self._generation_stats: _SolverEffortCounts = _SolverEffortCounts()
        self._cumulative_stats: _SolverEffortCounts = _SolverEffortCounts()

    @staticmethod
    def _make_record(
        statistics: _SolverEffortCounts,
        generation: int,
        scope: str,
    ) -> Record:
        return make_record(
            RecordNames.SOLVER_EFFORT,
            **{
                RecordFields.GENERATION: generation,
                RecordFields.SCOPE: scope,
                SolverEffortFields.CALLS: statistics.calls,
                SolverEffortFields.NODES: statistics.nodes,
                SolverEffortFields.FAILURES: statistics.failures,
                SolverEffortFields.PROPAGATIONS: statistics.propagations,
                SolverEffortFields.SOLVE_TIME_SECONDS: statistics.solve_time_seconds,
                SolverEffortFields.DETERMINISTIC_TIME: statistics.deterministic_time,
            },
        )

    def on_event(self, event: Event) -> list[Record]:
        if isinstance(event, RunStarted):
            self._generation_stats = _SolverEffortCounts()
            self._cumulative_stats = _SolverEffortCounts()
            return []
        if isinstance(event, LocalSearchDone):
            statistics = event.result.statistics

            self._generation_stats.add(statistics)
            self._cumulative_stats.add(statistics)
            return []

        if isinstance(event, GenerationEnded):
            record = self._make_record(
                self._generation_stats,
                event.generation,
                Scopes.GENERATION,
            )

            self._generation_stats = _SolverEffortCounts()
            return [record]

        if isinstance(event, RunEnded):
            return [
                self._make_record(
                    self._cumulative_stats,
                    event.generations,
                    Scopes.CUMULATIVE,
                )
            ]

        return []


@dataclass
class _SubproblemCounts:
    """Compteurs des appels d'un groupe (origine, taille du sous-problème)."""

    effort: _SolverEffortCounts
    solutions: int = 0
    improved: int = 0
    feasible_after: int = 0


class SubproblemSizeCollector(MetricCollector):
    """Taille des sous-problèmes (étape 10k) : effort et réussite des appels au ``LocalSolver``, par groupe
    (origine, nombre de variables libérées), à partir des ``LocalSearchDone``. La taille est
    ``result.release.freed_variable_count`` ; elle compte les employés libérés en entier par la règle D11.

    Sert à relier l'effort par appel à la taille du sous-problème, pour calibrer la fenêtre temporelle.

    Un enregistrement ``RecordNames.SUBPROBLEM_SIZES`` par groupe vu, à ``RunEnded`` seulement : ``scope`` =
    ``Scopes.CUMULATIVE``, ``generation`` = ``RunEnded.generations``. Les groupes sont triés par origine, puis par
    taille croissante.

    Champs (``RecordFields``, ``SubproblemSizeFields``, ``SolverEffortFields``) : ``generation``, ``scope``,
    ``origin``, ``freed_variables`` ; ``calls`` ; ``solutions`` (appels dont l'issue a une solution), ``improved``
    (appels dont le coût total a baissé), ``feasible_after`` (horaires rendus faisables) ; ``nodes``, ``failures``,
    ``propagations``, ``solve_time_seconds``, ``deterministic_time`` : sommes, avec la même règle pour ``None`` que
    ``SolverEffortCollector``."""

    def __init__(self) -> None:
        self._stats: dict[tuple[str, int], _SubproblemCounts] = {}

    def _update(self, event: LocalSearchDone) -> None:
        key = (event.origin, event.result.release.freed_variable_count)
        if key not in self._stats:
            self._stats[key] = _SubproblemCounts(effort=_SolverEffortCounts())
        counts = self._stats[key]
        counts.effort.add(event.result.statistics)
        counts.solutions += int(event.result.outcome.has_solution)
        counts.improved += int(event.cost_after.total < event.cost_before.total)
        counts.feasible_after += int(event.cost_after.is_feasible)

    def _make_records(self, generation: int) -> list[Record]:
        records: list[Record] = []
        for (origin, freed_variables) in sorted(self._stats):
            counts = self._stats[(origin, freed_variables)]
            effort = counts.effort
            records.append(
                make_record(
                    RecordNames.SUBPROBLEM_SIZES,
                    **{
                        RecordFields.GENERATION: int(generation),
                        RecordFields.SCOPE: Scopes.CUMULATIVE,
                        SubproblemSizeFields.ORIGIN: origin,
                        SubproblemSizeFields.FREED_VARIABLES: int(freed_variables),
                        SolverEffortFields.CALLS: effort.calls,
                        SubproblemSizeFields.SOLUTIONS: counts.solutions,
                        SubproblemSizeFields.IMPROVED: counts.improved,
                        SubproblemSizeFields.FEASIBLE_AFTER: counts.feasible_after,
                        SolverEffortFields.NODES: effort.nodes,
                        SolverEffortFields.FAILURES: effort.failures,
                        SolverEffortFields.PROPAGATIONS: effort.propagations,
                        SolverEffortFields.SOLVE_TIME_SECONDS: effort.solve_time_seconds,
                        SolverEffortFields.DETERMINISTIC_TIME: effort.deterministic_time,
                    },
                )
            )
        return records

    def on_event(self, event: Event) -> list[Record]:
        if isinstance(event, RunStarted):
            self._stats.clear()
            return []
        if isinstance(event, LocalSearchDone):
            self._update(event)
            return []
        if isinstance(event, RunEnded):
            return self._make_records(event.generations)
        return []


@dataclass
class _OffspringCounts:
    """Compteurs et sommes de distances d'un groupe (origine, opérateur, classe de distance)."""

    count: int = 0
    feasible_before: int = 0
    feasible_after: int = 0
    improved: int = 0
    nearest_before_sum: float = 0.0
    farthest_before_sum: float = 0.0
    nearest_after_sum: float = 0.0
    farthest_after_sum: float = 0.0
    search_move_sum: float = 0.0
    survived: int = 0
    parents_distance_sum: float = 0.0
    balance_sum: float = 0.0
    balance_count: int = 0


type _OffspringKey = tuple[str, str, float]


class OffspringDistanceCollector(MetricCollector):
    """Distance des enfants à leurs parents, avant et après la recherche locale, et réparabilité (étape 10i).

    Sert la thèse du rapport : le croisement est un compromis entre la **distance** de l'enfant à ses parents et sa
    **réparabilité** par la recherche locale. Les distances sont insensibles à l'ordre des employés
    (``src/model/distance.py``) et normalisées dans [0, 1].

    Chaque ``OffspringCreated`` (enfant avant la recherche locale, avec ses parents) est mis en attente, puis complété
    par le ``LocalSearchDone`` qui le suit (le moteur les émet l'un après l'autre, D7). Pour cet enfant :
        - ``nearest_before``, ``farthest_before`` : distance au parent le plus proche et au plus éloigné, avant la
          recherche locale (le même parent pour un mutant) ;
        - ``nearest_after``, ``farthest_after`` : les mêmes, pour l'horaire rendu par la recherche locale ;
        - ``search_move`` : distance entre l'enfant avant et après la recherche locale ;
        - faisabilité avant et après, et amélioration du coût total ;
        - pour un enfant de deux parents ou plus : ``parents_distance``, la distance entre les deux parents les plus
          éloignés l'un de l'autre, et l'**équilibre** ``nearest_before / (nearest_before + farthest_before)``, dans
          [0, 0,5] : 0 pour une copie d'un parent, 0,5 pour un enfant à égale distance des deux. L'équilibre décrit
          l'opérateur ; la distance des parents décrit la diversité de la population. L'équilibre n'est pas défini
          quand l'enfant est à distance nulle des deux parents (parents identiques) : ``balance_count`` compte les
          enfants où il l'est ;
        - **survie** : l'``IndividualCreated`` qui suit donne l'individu de l'enfant ; au ``GenerationEnded`` de sa
          génération, l'enfant a survécu s'il est dans la population gardée par la sélection des survivants
          (reconnu par identité : la sélection rend les objets reçus, et un doublon d'un individu existant ne
          compte pas). C'est le critère d'utilité : une copie réparée d'un parent est faisable, mais rarement gardée.
    Les ``LocalSearchDone`` sans enfant en attente (initialisation, restart) sont ignorés.

    Les enfants sont groupés par (origine, opérateur, classe de ``nearest_before``) ; une classe est désignée par sa
    borne inférieure, multiple de ``bin_width``. Ces classes donnent la courbe « réparabilité selon la distance ».

    Un enregistrement ``RecordNames.OFFSPRING_DISTANCES`` par groupe vu, à ``RunEnded`` seulement : ``scope`` =
    ``Scopes.CUMULATIVE``, ``generation`` = ``RunEnded.generations``, groupes triés. Champs : ``RecordFields`` et
    ``OffspringDistanceFields``.
    """

    def __init__(self, period_count: int, bin_width: float = CollectorDefaults.DISTANCE_BIN_WIDTH) -> None:
        """
        Raises:
            InvalidCollectorParameterError: si ``bin_width`` n'est pas dans ]0, 1].
        """
        if not CollectorDefaults.MIN_DISTANCE_BIN_WIDTH_EXCLUSIVE < bin_width <= CollectorDefaults.MAX_DISTANCE_BIN_WIDTH:
            raise InvalidCollectorParameterError(CollectorMessages.INVALID_BIN_WIDTH.format(
                minimum=CollectorDefaults.MIN_DISTANCE_BIN_WIDTH_EXCLUSIVE,
                maximum=CollectorDefaults.MAX_DISTANCE_BIN_WIDTH, value=bin_width,
            ))
        self.period_count = period_count
        self.bin_width = bin_width
        self._pending: OffspringCreated | None = None
        self._awaiting_individual: _OffspringKey | None = None
        self._born: list[tuple[_OffspringKey, Individu]] = []
        self._stats: dict[_OffspringKey, _OffspringCounts] = {}

    def bin_of(self, distance: float) -> float:
        """La borne inférieure de la classe de ``distance`` (la distance 1 tombe dans la dernière classe)."""
        last_bin = int(round(1.0 / self.bin_width)) - 1
        # Le quotient est arrondi avant la partie entière : 0,15 / 0,05 vaut 2,9999… en virgule flottante.
        quotient = round(distance / self.bin_width, CollectorDefaults.DISTANCE_BIN_DIGITS)
        index = min(int(quotient), max(last_bin, 0))
        return round(index * self.bin_width, CollectorDefaults.DISTANCE_BIN_DIGITS)

    def parents_distance(self, parents: tuple[Horaire, ...]) -> float:
        """La plus grande distance normalisée entre deux parents (0 pour un seul parent)."""
        largest = 0.0
        for first_index in range(len(parents)):
            for second_index in range(first_index + 1, len(parents)):
                distance = schedule_distance(parents[first_index], parents[second_index], self.period_count)
                largest = max(largest, distance.normalized)
        return largest

    def _complete(self, offspring: OffspringCreated, search: LocalSearchDone) -> _OffspringKey:
        after: Horaire = search.result.horaire
        nearest_before, farthest_before = nearest_and_farthest(offspring.child, offspring.parents, self.period_count)
        nearest_after, farthest_after = nearest_and_farthest(after, offspring.parents, self.period_count)
        move = schedule_distance(offspring.child, after, self.period_count)
        key = (offspring.origin, offspring.operator, self.bin_of(nearest_before.normalized))
        counts = self._stats.setdefault(key, _OffspringCounts())
        counts.count += 1
        counts.feasible_before += int(search.cost_before.is_feasible)
        counts.feasible_after += int(search.cost_after.is_feasible)
        counts.improved += int(search.cost_after.total < search.cost_before.total)
        counts.nearest_before_sum += nearest_before.normalized
        counts.farthest_before_sum += farthest_before.normalized
        counts.nearest_after_sum += nearest_after.normalized
        counts.farthest_after_sum += farthest_after.normalized
        counts.search_move_sum += move.normalized
        if len(offspring.parents) > 1:
            counts.parents_distance_sum += self.parents_distance(offspring.parents)
            spread = nearest_before.normalized + farthest_before.normalized
            if spread > 0:
                counts.balance_sum += nearest_before.normalized / spread
                counts.balance_count += 1
        return key

    def _count_survivors(self, population: tuple[Individu, ...]) -> None:
        kept = {id(individual) for individual in population}
        for key, individual in self._born:
            self._stats[key].survived += int(id(individual) in kept)
        self._born.clear()

    def _make_records(self, generation: int) -> list[Record]:
        records: list[Record] = []
        for key in sorted(self._stats):
            origin, operator, nearest_bin = key
            counts = self._stats[key]
            records.append(make_record(RecordNames.OFFSPRING_DISTANCES, **{
                RecordFields.GENERATION: int(generation),
                RecordFields.SCOPE: Scopes.CUMULATIVE,
                OffspringDistanceFields.ORIGIN: origin,
                OffspringDistanceFields.OPERATOR: operator,
                OffspringDistanceFields.NEAREST_BIN: float(nearest_bin),
                OffspringDistanceFields.BIN_WIDTH: float(self.bin_width),
                OffspringDistanceFields.COUNT: counts.count,
                OffspringDistanceFields.FEASIBLE_BEFORE: counts.feasible_before,
                OffspringDistanceFields.FEASIBLE_AFTER: counts.feasible_after,
                OffspringDistanceFields.IMPROVED: counts.improved,
                OffspringDistanceFields.NEAREST_BEFORE_SUM: float(counts.nearest_before_sum),
                OffspringDistanceFields.FARTHEST_BEFORE_SUM: float(counts.farthest_before_sum),
                OffspringDistanceFields.NEAREST_AFTER_SUM: float(counts.nearest_after_sum),
                OffspringDistanceFields.FARTHEST_AFTER_SUM: float(counts.farthest_after_sum),
                OffspringDistanceFields.SEARCH_MOVE_SUM: float(counts.search_move_sum),
                OffspringDistanceFields.SURVIVED: counts.survived,
                OffspringDistanceFields.PARENTS_DISTANCE_SUM: float(counts.parents_distance_sum),
                OffspringDistanceFields.BALANCE_SUM: float(counts.balance_sum),
                OffspringDistanceFields.BALANCE_COUNT: counts.balance_count,
            }))
        return records

    def on_event(self, event: Event) -> list[Record]:
        if isinstance(event, RunStarted):
            self._stats.clear()
            self._pending = None
            self._awaiting_individual = None
            self._born.clear()
            return []
        if isinstance(event, OffspringCreated):
            self._pending = event
            return []
        if isinstance(event, LocalSearchDone):
            if self._pending is not None:
                self._awaiting_individual = self._complete(self._pending, event)
                self._pending = None
            return []
        if isinstance(event, IndividualCreated):
            if self._awaiting_individual is not None:
                self._born.append((self._awaiting_individual, event.individual))
                self._awaiting_individual = None
            return []
        if isinstance(event, GenerationEnded):
            self._count_survivors(event.population)
            return []
        if isinstance(event, RunEnded):
            return self._make_records(event.generations)
        return []
