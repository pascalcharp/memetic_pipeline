"""Choix adaptatif des voisinages, ALNS (étape 10k, stratégie hybride, étape 2).

``AdaptiveNeighborhood`` tient deux **portefeuilles** de voisinages : un pour les horaires à réparer (cellules
découvertes ou violation structurelle), un pour les horaires à améliorer. Pour chaque appel, il détermine le contexte,
tire un voisinage du portefeuille par roulette, puis lui délègue la sélection ; la ``Release`` rendue porte le nom du
voisinage (``Release.operator``).

Les poids apprennent du **gain par unité d'effort** (décision de Pascal) : la baisse du coût total, jamais négative,
divisée par le temps déterministe de l'appel. Un plancher de probabilité garde chaque voisinage dans le jeu, pour que
les toutes petites fenêtres, très rentables par unité d'effort, ne prennent pas toute la place (calibration de la
réparation, ``bench34_calibration_reparation.md``).

Reproductibilité (D7) : les poids ne changent qu'entre deux générations. Le voisinage s'abonne au hub, comme
``EffortBudget``, et accumule les gains et l'effort des ``LocalSearchDone``, que le moteur émet depuis le fil principal
dans un ordre déterministe ; il met ses poids à jour à ``GenerationEnded``. Pendant les lots, les poids sont figés :
deux exécutions de même graine sont identiques, et un exécuteur parallèle resterait correct.

Ce module est hors de ``local_search.py`` parce qu'il dépend des événements (``observability.events``), qui dépendent
eux-mêmes de ``local_search``.
"""

import dataclasses
import random
from collections.abc import Mapping
from dataclasses import dataclass

from src.memetic.local_search import Neighborhood, Release
from src.model.evaluation import CostBreakdown, CostEvaluator
from src.model.horaire import Horaire
from src.observability.collectors import MetricCollector
from src.observability.events import Event, GenerationEnded, LocalSearchDone, Record, RunStarted, make_record
from src.utils.io import ProblemInstance


class AdaptiveDefaults:
    """Paramètres par défaut et bornes du choix adaptatif."""

    # Part de la probabilité répartie uniformément entre les voisinages d'un portefeuille.
    PROBABILITY_FLOOR: float = 0.2
    MIN_PROBABILITY_FLOOR: float = 0.0
    MAX_PROBABILITY_FLOOR: float = 1.0
    # Vitesse de réaction des poids : poids ← (1 − r) × poids + r × score normalisé.
    REACTION: float = 0.3
    MIN_REACTION_EXCLUSIVE: float = 0.0
    MAX_REACTION: float = 1.0
    INITIAL_WEIGHT: float = 1.0
    # Mémoire de la récompense : à chaque génération, gain et effort cumulés ← mémoire × cumul + totaux de la
    # génération ; le score est leur rapport. 0 = la génération seule (comportement d'origine). Avec peu d'appels par
    # génération, la génération seule désigne qui a amélioré, pas qui rapporte le plus par unité d'effort
    # (bench3_alns.md, point 3).
    REWARD_MEMORY: float = 0.9  # Série λ sur bench_4 et bench_5 (bench45_alns_lambda.md), décision du 2026-12-01.
    MIN_REWARD_MEMORY: float = 0.0
    MAX_REWARD_MEMORY_EXCLUSIVE: float = 1.0
    # Effort minimal au dénominateur du score (un appel peut ne rapporter aucun temps déterministe).
    MIN_EFFORT: float = 1e-6
    # Portefeuilles par défaut (calibrations du 2026-11-29 et du 2026-11-30). Fumées du 2026-11-30 (graine 0) : avec
    # aussi 2 et 3 employés entiers, l'exploration coûte cher (1,4 et 3,1 unités par appel sur bench_3) et laisse peu
    # de générations ; avec 1 seul, l'ALNS atteint 16 sur bench_3 (contre 17) et 277 sur bench_5 (contre 284).
    REPAIR_TARGETS: tuple[int, ...] = (8, 16)
    REPAIR_EMPLOYEE_COUNTS: tuple[int, ...] = (1,)
    IMPROVE_TARGETS: tuple[int, ...] = (16, 24)


class AdaptiveContexts:
    """Contextes d'un appel : à réparer ou à améliorer."""

    REPAIR: str = "repair"
    IMPROVE: str = "improve"
    ALL: tuple[str, ...] = (REPAIR, IMPROVE)


class AdaptiveRecordNames:
    """Type de l'enregistrement produit à chaque génération."""

    WEIGHTS: str = "adaptive_weights"


class AdaptiveFields:
    """Champs de l'enregistrement ``AdaptiveRecordNames.WEIGHTS``."""

    GENERATION: str = "generation"
    OPERATORS: str = "operators"
    CONTEXT: str = "context"
    WEIGHT: str = "weight"
    PROBABILITY: str = "probability"
    CALLS: str = "calls"
    GAIN: str = "gain"
    EFFORT: str = "effort"


class AdaptiveMessages:
    """Gabarits des messages d'erreur."""

    EMPTY_PORTFOLIO: str = "Le portefeuille « {context} » est vide : il faut au moins un voisinage."
    DUPLICATE_OPERATOR: str = "Le voisinage « {name} » figure dans les deux portefeuilles."
    INVALID_FLOOR: str = "Le plancher de probabilité doit être entre {minimum} et {maximum} ; trouvé {value}."
    INVALID_REACTION: str = "La réaction doit être dans ]{minimum}, {maximum}] ; trouvé {value}."
    INVALID_REWARD_MEMORY: str = "La mémoire de la récompense doit être dans [{minimum}, {maximum}[ ; trouvé {value}."


class AdaptiveError(Exception):
    """Erreur de base du choix adaptatif."""


class InvalidAdaptiveParameterError(AdaptiveError):
    """Un paramètre du choix adaptatif est hors de son domaine."""


@dataclass
class OperatorTotals:
    """Appels, gain et effort d'un voisinage : depuis la dernière mise à jour des poids, ou cumulés avec escompte
    (``AdaptiveNeighborhood.memory`` ; les appels y deviennent fractionnaires)."""

    calls: float = 0
    gain: float = 0.0
    effort: float = 0.0

    def discount_and_add(self, factor: float, totals: "OperatorTotals") -> None:
        """``self ← factor × self + totals``, champ par champ."""
        self.calls = factor * self.calls + totals.calls
        self.gain = factor * self.gain + totals.gain
        self.effort = factor * self.effort + totals.effort


def needs_repair(cost: CostBreakdown) -> bool:
    """Vrai si un horaire de ce coût est à réparer : violation (structurelle ou de couverture) ou cellule quasi dure.
    Même critère que ``TimeWindowNeighborhood.needs_repair``."""
    return not cost.is_feasible or cost.quasi_hard_cells > 0


class AdaptiveNeighborhood(Neighborhood, MetricCollector):
    """Choix adaptatif d'un voisinage dans deux portefeuilles (ALNS), selon le gain par unité d'effort.

    - ``select`` : le contexte vient du coût de l'horaire (``needs_repair``) ; la probabilité d'un voisinage du
      portefeuille est ``plancher / n + (1 − plancher) × poids / somme des poids`` ; un seul tirage de ``rng`` choisit
      le voisinage, qui fait ensuite sa propre sélection avec le même ``rng``.
    - ``on_event`` : ``LocalSearchDone`` accumule, pour le voisinage nommé par ``Release.operator``, le gain
      (``max(0, coût avant − coût après)``) et l'effort (temps déterministe). À ``GenerationEnded``, pour chaque
      contexte, le gain et l'effort de chaque voisinage sont cumulés avec escompte (``memory ← reward_memory ×
      memory + totaux de la génération``) ; le score d'un voisinage déjà appelé est son gain cumulé divisé par son
      effort cumulé, puis divisé par le meilleur score du contexte ; son poids devient ``(1 − réaction) × poids +
      réaction × score``. Par défaut, ``reward_memory = 0,9`` (``bench45_alns_lambda.md``). Avec ``reward_memory = 0``,
      seule la génération compte (l'ALNS de ``bench3_alns.md``), et les poids des voisinages non appelés dans la
      génération ne changent pas. Un enregistrement ``adaptive_weights`` garde les poids, les probabilités et les totaux
      de la génération. ``RunStarted`` remet tout à zéro.

    Le voisinage doit être abonné au hub de l'exécution (``ObservationHub.subscribe``), comme ``EffortBudget`` ; le
    catalogue s'en charge. Il a un état : il ne sert qu'à une exécution à la fois.
    """

    def __init__(
            self,
            instance: ProblemInstance,
            repair_operators: Mapping[str, Neighborhood],
            improve_operators: Mapping[str, Neighborhood],
            probability_floor: float = AdaptiveDefaults.PROBABILITY_FLOOR,
            reaction: float = AdaptiveDefaults.REACTION,
            reward_memory: float = AdaptiveDefaults.REWARD_MEMORY,
    ) -> None:
        """
        Raises:
            InvalidAdaptiveParameterError: si un portefeuille est vide, si un nom figure dans les deux portefeuilles,
                si ``probability_floor`` n'est pas dans [0, 1], ``reaction`` dans ]0, 1] ou ``reward_memory``
                dans [0, 1[.
        """
        portfolios = {AdaptiveContexts.REPAIR: dict(repair_operators),
                      AdaptiveContexts.IMPROVE: dict(improve_operators)}
        for context, operators in portfolios.items():
            if not operators:
                raise InvalidAdaptiveParameterError(AdaptiveMessages.EMPTY_PORTFOLIO.format(context=context))
        for name in portfolios[AdaptiveContexts.REPAIR]:
            if name in portfolios[AdaptiveContexts.IMPROVE]:
                raise InvalidAdaptiveParameterError(AdaptiveMessages.DUPLICATE_OPERATOR.format(name=name))
        if not AdaptiveDefaults.MIN_PROBABILITY_FLOOR <= probability_floor <= AdaptiveDefaults.MAX_PROBABILITY_FLOOR:
            raise InvalidAdaptiveParameterError(AdaptiveMessages.INVALID_FLOOR.format(
                minimum=AdaptiveDefaults.MIN_PROBABILITY_FLOOR, maximum=AdaptiveDefaults.MAX_PROBABILITY_FLOOR,
                value=probability_floor,
            ))
        if not AdaptiveDefaults.MIN_REACTION_EXCLUSIVE < reaction <= AdaptiveDefaults.MAX_REACTION:
            raise InvalidAdaptiveParameterError(AdaptiveMessages.INVALID_REACTION.format(
                minimum=AdaptiveDefaults.MIN_REACTION_EXCLUSIVE, maximum=AdaptiveDefaults.MAX_REACTION,
                value=reaction,
            ))
        if not AdaptiveDefaults.MIN_REWARD_MEMORY <= reward_memory < AdaptiveDefaults.MAX_REWARD_MEMORY_EXCLUSIVE:
            raise InvalidAdaptiveParameterError(AdaptiveMessages.INVALID_REWARD_MEMORY.format(
                minimum=AdaptiveDefaults.MIN_REWARD_MEMORY, maximum=AdaptiveDefaults.MAX_REWARD_MEMORY_EXCLUSIVE,
                value=reward_memory,
            ))
        self.instance = instance
        self.portfolios = portfolios
        self.context_of_operator = {name: context for context, operators in portfolios.items() for name in operators}
        self.probability_floor = probability_floor
        self.reaction = reaction
        self.reward_memory = reward_memory
        self.evaluator = CostEvaluator(instance)
        self.weights: dict[str, float] = {}
        self.totals: dict[str, OperatorTotals] = {}
        self.memory: dict[str, OperatorTotals] = {}
        self.reset()

    def reset(self) -> None:
        """Poids initiaux, totaux et mémoire à zéro."""
        self.weights = {name: AdaptiveDefaults.INITIAL_WEIGHT for name in self.context_of_operator}
        self.totals = {name: OperatorTotals() for name in self.context_of_operator}
        self.memory = {name: OperatorTotals() for name in self.context_of_operator}

    # -----------------------------------------------------------------------------------------------------------------
    # Sélection
    # -----------------------------------------------------------------------------------------------------------------

    def context_of(self, horaire: Horaire) -> str:
        if needs_repair(self.evaluator.evaluate(horaire)):
            return AdaptiveContexts.REPAIR
        return AdaptiveContexts.IMPROVE

    def probabilities(self, context: str) -> dict[str, float]:
        """La probabilité de chaque voisinage du portefeuille de ``context`` ; leur somme vaut 1."""
        names = list(self.portfolios[context])
        total_weight = sum(self.weights[name] for name in names)
        uniform = 1.0 / len(names)
        probabilities = {}
        for name in names:
            share = self.weights[name] / total_weight if total_weight > 0 else uniform
            probabilities[name] = self.probability_floor * uniform + (1.0 - self.probability_floor) * share
        return probabilities

    def choose(self, context: str, rng: random.Random) -> str:
        """Un voisinage du portefeuille de ``context``, tiré par roulette avec un seul tirage de ``rng``."""
        probabilities = self.probabilities(context)
        draw = rng.random()
        cumulative = 0.0
        names = list(probabilities)
        for name in names:
            cumulative += probabilities[name]
            if draw < cumulative:
                return name
        return names[-1]

    def select(self, horaire: Horaire, rng: random.Random) -> Release:
        context = self.context_of(horaire)
        name = self.choose(context, rng)
        release = self.portfolios[context][name].select(horaire, rng)
        return dataclasses.replace(release, operator=name)

    # -----------------------------------------------------------------------------------------------------------------
    # Apprentissage
    # -----------------------------------------------------------------------------------------------------------------

    def record_call(self, event: LocalSearchDone) -> None:
        name = event.result.release.operator
        if name not in self.totals:
            return
        totals = self.totals[name]
        totals.calls += 1
        totals.gain += max(0, event.cost_before.total - event.cost_after.total)
        totals.effort += event.result.statistics.deterministic_time or 0.0

    def update_weights(self) -> None:
        """Nouveaux poids à partir de la mémoire, mise à jour avec les totaux de la génération, contexte par contexte."""
        for name, totals in self.totals.items():
            self.memory[name].discount_and_add(self.reward_memory, totals)
        for operators in self.portfolios.values():
            scores = {name: self.memory[name].gain / max(self.memory[name].effort, AdaptiveDefaults.MIN_EFFORT)
                      for name in operators if self.memory[name].calls > 0}
            if not scores:
                continue
            best = max(scores.values())
            for name, score in scores.items():
                normalized = score / best if best > 0 else 0.0
                self.weights[name] = (1.0 - self.reaction) * self.weights[name] + self.reaction * normalized

    def weights_record(self, generation: int) -> Record:
        operators = {}
        for context, names in self.portfolios.items():
            probabilities = self.probabilities(context)
            for name in names:
                totals = self.totals[name]
                operators[name] = {
                    AdaptiveFields.CONTEXT: context,
                    AdaptiveFields.WEIGHT: float(self.weights[name]),
                    AdaptiveFields.PROBABILITY: float(probabilities[name]),
                    AdaptiveFields.CALLS: totals.calls,
                    AdaptiveFields.GAIN: float(totals.gain),
                    AdaptiveFields.EFFORT: float(totals.effort),
                }
        return make_record(AdaptiveRecordNames.WEIGHTS, **{
            AdaptiveFields.GENERATION: int(generation), AdaptiveFields.OPERATORS: operators,
        })

    def on_event(self, event: Event) -> list[Record]:
        if isinstance(event, RunStarted):
            self.reset()
        elif isinstance(event, LocalSearchDone):
            self.record_call(event)
        elif isinstance(event, GenerationEnded):
            self.update_weights()
            # Les totaux de la génération sont écrits avec les poids qu'ils ont produits.
            record = self.weights_record(event.generation)
            self.totals = {name: OperatorTotals() for name in self.context_of_operator}
            return [record]
        return []
