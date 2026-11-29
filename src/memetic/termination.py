"""Critère d'arrêt : ``terminé(P)`` du pseudo-code.

Deux critères :
    - ``GenerationLimit`` : un nombre de générations ;
    - ``EffortBudget`` (étape 10k) : un budget d'effort cumulé du solveur, en temps déterministe ou en propagations,
      comme les témoins « CP-SAT seul ». Il apprend l'effort par les événements ``LocalSearchDone`` du hub
      d'observation : c'est aussi un ``MetricCollector``, qu'on abonne au hub (``ObservationHub.subscribe``).
"""

from abc import ABC, abstractmethod
from collections.abc import Sequence

from src.ga.individual import Individu
from src.memetic.solver import SolverStatistics
from src.observability.collectors import MetricCollector
from src.observability.events import Event, LocalSearchDone, Record, RunStarted


class TerminationDefaults:
    """Bornes des critères d'arrêt."""

    MIN_GENERATIONS: int = 1
    # Un budget d'effort strictement positif : un budget nul arrêterait l'exécution après l'initialisation.
    MIN_EFFORT_BUDGET_EXCLUSIVE: float = 0.0


class EffortMetrics:
    """Métriques d'effort que ``EffortBudget`` sait cumuler ; les noms sont ceux de ``SolverEffortFields``.

    Les deux sont déterministes sous limite déterministe et ne dépendent pas de la machine.
    """

    DETERMINISTIC_TIME: str = "deterministic_time"
    PROPAGATIONS: str = "propagations"
    ALL: tuple[str, ...] = (DETERMINISTIC_TIME, PROPAGATIONS)
    DEFAULT: str = DETERMINISTIC_TIME


class TerminationMessages:
    """Gabarits des messages d'erreur des critères d'arrêt."""

    INVALID_GENERATIONS: str = "Le nombre de générations doit être au moins {minimum} ; trouvé {value}."
    INVALID_BUDGET: str = "Le budget d'effort doit être strictement supérieur à {minimum} ; trouvé {value}."
    UNKNOWN_METRIC: str = "Métrique d'effort « {metric} » inconnue ; métriques connues : {known}."


class TerminationError(Exception):
    """Erreur de base des critères d'arrêt."""


class InvalidTerminationParameterError(TerminationError):
    """Un paramètre de critère d'arrêt est hors de son domaine."""


class TerminationCriterion[G](ABC):
    """Dit si l'exécution est terminée. Appelé une fois par génération, après ``SelectPop`` et un éventuel restart."""

    @abstractmethod
    def is_done(self, generation: int, population: Sequence[Individu[G]]) -> bool:
        """Vrai si l'exécution doit s'arrêter après la génération ``generation`` (la génération 0 est
        l'initialisation) ; ``population`` est la population courante, évaluée."""


class GenerationLimit[G](TerminationCriterion[G]):
    """Arrêt après ``maximum_generations`` générations (sans compter l'initialisation)."""

    def __init__(self, maximum_generations: int) -> None:
        """
        Raises:
            InvalidTerminationParameterError: si ``maximum_generations < TerminationDefaults.MIN_GENERATIONS``.
        """
        if maximum_generations < TerminationDefaults.MIN_GENERATIONS:
            raise InvalidTerminationParameterError(TerminationMessages.INVALID_GENERATIONS.format(
                minimum=TerminationDefaults.MIN_GENERATIONS, value=maximum_generations
            ))
        self.maximum_generations = maximum_generations

    def is_done(self, generation: int, population: Sequence[Individu[G]]) -> bool:
        return self.maximum_generations <= generation


class EffortBudget[G](TerminationCriterion[G], MetricCollector):
    """Arrêt à la fin de la première génération où l'effort cumulé du solveur atteint ``budget`` (étape 10k).

    L'effort est la somme de ``metric`` (``EffortMetrics``) sur tous les appels au ``LocalSolver`` de l'exécution :
    initialisation, enfants et restarts, tels que le moteur les publie (``LocalSearchDone``). Un appel qui ne rapporte
    pas la métrique ne compte pas. L'exécution finit la génération où le budget est franchi : le dépassement est
    d'au plus une génération.

    ``maximum_generations`` est un plafond de sécurité facultatif : sans lui, un solveur qui ne rapporterait jamais la
    métrique ferait tourner l'exécution sans fin.

    Le critère doit recevoir les événements du moteur : on l'abonne au hub de la configuration
    (``ObservationHub.subscribe``). Il ne produit aucun enregistrement. Son état est remis à zéro à ``RunStarted`` ;
    comme les autres composants à état, il ne sert qu'à une exécution à la fois.
    """

    def __init__(self, budget: float, metric: str = EffortMetrics.DEFAULT,
                 maximum_generations: int | None = None) -> None:
        """
        Raises:
            InvalidTerminationParameterError: si ``budget`` n'est pas strictement positif, si ``metric`` n'est pas
                dans ``EffortMetrics.ALL``, ou si ``maximum_generations`` est donné et inférieur à
                ``TerminationDefaults.MIN_GENERATIONS``.
        """
        if not budget > TerminationDefaults.MIN_EFFORT_BUDGET_EXCLUSIVE:
            raise InvalidTerminationParameterError(TerminationMessages.INVALID_BUDGET.format(
                minimum=TerminationDefaults.MIN_EFFORT_BUDGET_EXCLUSIVE, value=budget
            ))
        if metric not in EffortMetrics.ALL:
            raise InvalidTerminationParameterError(TerminationMessages.UNKNOWN_METRIC.format(
                metric=metric, known=", ".join(EffortMetrics.ALL)
            ))
        if maximum_generations is not None and maximum_generations < TerminationDefaults.MIN_GENERATIONS:
            raise InvalidTerminationParameterError(TerminationMessages.INVALID_GENERATIONS.format(
                minimum=TerminationDefaults.MIN_GENERATIONS, value=maximum_generations
            ))
        self.budget = budget
        self.metric = metric
        self.maximum_generations = maximum_generations
        self.cumulative_effort: float = 0.0

    def on_event(self, event: Event) -> list[Record]:
        if isinstance(event, RunStarted):
            self.cumulative_effort = 0.0
        elif isinstance(event, LocalSearchDone):
            effort = self.effort_of(event.result.statistics)
            if effort is not None:
                self.cumulative_effort += effort
        return []

    def effort_of(self, statistics: SolverStatistics) -> float | None:
        """La valeur de la métrique pour un appel, ``None`` si le solveur ne la rapporte pas."""
        if self.metric == EffortMetrics.PROPAGATIONS:
            return statistics.propagations
        return statistics.deterministic_time

    def is_done(self, generation: int, population: Sequence[Individu[G]]) -> bool:
        if self.maximum_generations is not None and self.maximum_generations <= generation:
            return True
        return self.budget <= self.cumulative_effort
