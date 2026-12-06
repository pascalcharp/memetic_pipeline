"""Accouplement complémentaire : choix du second parent selon la complémentarité temporelle (étape 10i).

Le croisement temporel donne à un enfant le début de journée d'un parent et la fin de journée de l'autre. Le coût de
couverture est une somme sur les périodes, et loin de la coupe la couverture de l'enfant est celle de son parent :
pour une coupe ``t``, le coût de l'enfant se prédit sans solveur (``GuidedCutCrossover.cut_scores``) :

    coût prédit(t) = coûts du premier parent aux périodes p < t + coûts du second aux périodes p ≥ t

Deux parents sont complémentaires s'il existe une coupe dont le coût prédit est inférieur au coût du meilleur des
deux : l'un couvre là où l'autre a des trous. La mesure du 2026-12-06 (DEVLOG) montre que de telles paires existent
dans presque toutes les populations du mémétique, et que le tournoi en tire déjà une majorité ; dans le mémétique, la
jonction coûte plus que le gain prédit. Sans recherche locale (GA seul), les coûts sont dominés par les cellules
non couvertes (10⁶ chacune) : la complémentarité porte alors directement sur les trous que le croisement comble.

Ce module est hors de ``src/ga/selection.py`` parce qu'il dépend des événements, comme ``pairing.py``.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from src.ga.individual import Individu
from src.ga.operators import GuidedCutCrossover
from src.ga.selection import ParentSelector, SelectionError, check_selectable
from src.model.evaluation import CostEvaluator
from src.observability.collectors import MetricCollector
from src.observability.events import Event, GenerationEnded, Record, RunStarted, make_record
from src.utils.io import ProblemInstance


class ComplementaryDefaults:
    """Paramètres par défaut et bornes de ``ComplementaryPairSelector``."""

    CANDIDATE_COUNT: int = 4
    MIN_CANDIDATE_COUNT: int = 1
    PARENTS_PER_PAIR: int = 2
    PARENTS_PER_DRAW: int = 1
    # Un gain doit être strictement positif : à égalité avec le meilleur parent, la paire n'apporte rien.
    MIN_GAIN: int = 1


class ComplementaryRecordNames:
    """Type de l'enregistrement produit à chaque génération : le même que ``DistantPairSelector``, pour que le
    fichier de résultats le garde sous ``parent_pairing``."""

    PARENT_PAIRING: str = "parent_pairing"


class ComplementaryFields:
    """Champs de l'enregistrement ``ComplementaryRecordNames.PARENT_PAIRING``."""

    GENERATION: str = "generation"
    PAIRS: str = "pairs"
    FALLBACKS: str = "fallbacks"
    PREDICTED_GAIN_SUM: str = "predicted_gain_sum"


class ComplementaryMessages:
    """Gabarits des messages d'erreur de ``ComplementaryPairSelector``."""

    INVALID_CANDIDATE_COUNT: str = "Le nombre de candidats doit être un entier d'au moins {minimum} ; trouvé {value!r}."
    ODD_COUNT: str = "Les parents sont tirés par couples de {pair_size} : {count} n'en est pas un multiple."


class ComplementaryError(SelectionError):
    """Erreur de ``ComplementaryPairSelector``."""


class InvalidComplementaryParameterError(ComplementaryError):
    """Un paramètre de ``ComplementaryPairSelector`` est hors de son domaine, ou le nombre de parents demandé n'est
    pas un multiple de la taille d'un couple."""


@dataclass
class ComplementaryTotals:
    """Totaux depuis la dernière génération : couples formés, couples formés par repli (aucun candidat
    complémentaire), et somme des gains prédits des couples complémentaires."""

    pairs: int = 0
    fallbacks: int = 0
    predicted_gain_sum: int = 0


class ComplementaryPairSelector[G](ParentSelector[G], MetricCollector):
    """Sélection de couples de parents complémentaires dans le temps (accouplement complémentaire).

    Contrat d'appariement : comme ``DistantPairSelector``, ``count / 2`` couples consécutifs ; croisements à deux
    parents seulement.

    Pour chaque couple :
        1. le premier parent est tiré par ``base`` ;
        2. ``candidate_count`` candidats au second rôle aussi, un tirage de ``base`` chacun ;
        3. le gain d'un candidat est le coût du meilleur des deux parents moins le meilleur coût prédit, sur toutes les
           coupes et dans les deux sens (le croisement temporel fait les deux enfants) ; un candidat au génome
           identique au premier parent a un gain nul ;
        4. le candidat au plus grand gain est retenu s'il est positif ; à égalité, le premier tiré. Sinon (**repli**),
           le premier candidat est retenu.

    Les coûts sont ceux de ``CostEvaluator.period_costs`` : coût de couverture plus pénalités de couverture, sans les
    pénalités structurelles. Avec ``candidate_count = 1``, le seul candidat est toujours retenu : les parents sont ceux
    de ``base`` avec le même ``rng``.

    À chaque ``GenerationEnded``, un enregistrement ``parent_pairing`` donne les totaux de la génération
    (``ComplementaryTotals``) ; ``RunStarted`` les remet à zéro. Le catalogue abonne le sélecteur au hub.
    """

    def __init__(
            self,
            base: ParentSelector[G],
            instance: ProblemInstance,
            candidate_count: int = ComplementaryDefaults.CANDIDATE_COUNT,
    ) -> None:
        """
        Raises:
            InvalidComplementaryParameterError: si ``candidate_count`` n'est pas un entier d'au moins 1.
        """
        # bool est une sous-classe d'int : on refuse True et False comme nombre de candidats.
        if (isinstance(candidate_count, bool) or not isinstance(candidate_count, int)
                or candidate_count < ComplementaryDefaults.MIN_CANDIDATE_COUNT):
            raise InvalidComplementaryParameterError(ComplementaryMessages.INVALID_CANDIDATE_COUNT.format(
                minimum=ComplementaryDefaults.MIN_CANDIDATE_COUNT, value=candidate_count
            ))
        self.base = base
        self.candidate_count = candidate_count
        self.evaluator = CostEvaluator(instance)
        # Les coupes et leur score sont ceux de la coupe guidée : la même prédiction, sur les mêmes coupes que le
        # croisement temporel.
        self.scorer = GuidedCutCrossover(instance)
        self.totals = ComplementaryTotals()

    def select(self, population: Sequence[Individu[G]], count: int, rng: random.Random) -> tuple[Individu[G], ...]:
        """``count / 2`` couples consécutifs, tirés comme le décrit la classe.

        Raises:
            voir ``check_selectable`` ;
            InvalidComplementaryParameterError: si ``count`` n'est pas un multiple de 2.
        """
        check_selectable(population, count)
        if count % ComplementaryDefaults.PARENTS_PER_PAIR != 0:
            raise InvalidComplementaryParameterError(ComplementaryMessages.ODD_COUNT.format(
                pair_size=ComplementaryDefaults.PARENTS_PER_PAIR, count=count
            ))
        # Les coûts par période d'un individu ne changent pas pendant l'appel : on les calcule une fois.
        period_costs: dict[int, np.ndarray] = {}
        parents: list[Individu[G]] = []
        for _ in range(count // ComplementaryDefaults.PARENTS_PER_PAIR):
            first, second = self.select_pair(population, rng, period_costs)
            parents.append(first)
            parents.append(second)
        return tuple(parents)

    def select_pair(
            self,
            population: Sequence[Individu[G]],
            rng: random.Random,
            period_costs: dict[int, np.ndarray],
    ) -> tuple[Individu[G], Individu[G]]:
        """Un couple : le premier parent, puis le candidat au plus grand gain positif, ou, à défaut, le premier."""
        first = self.draw_one(population, rng)
        candidates = [self.draw_one(population, rng) for _ in range(self.candidate_count)]

        best_candidate = candidates[0]
        best_gain = 0
        for candidate in candidates:
            gain = self.predicted_gain(first, candidate, period_costs)
            # Strictement plus grand : à égalité, le premier candidat tiré reste retenu.
            if gain > best_gain:
                best_candidate, best_gain = candidate, gain

        self.totals.pairs += 1
        if best_gain < ComplementaryDefaults.MIN_GAIN:
            self.totals.fallbacks += 1
            return first, candidates[0]
        self.totals.predicted_gain_sum += best_gain
        return first, best_candidate

    def draw_one(self, population: Sequence[Individu[G]], rng: random.Random) -> Individu[G]:
        """Un individu tiré par ``base``."""
        return self.base.select(population, ComplementaryDefaults.PARENTS_PER_DRAW, rng)[0]

    def predicted_gain(
            self, first: Individu[G], second: Individu[G], period_costs: dict[int, np.ndarray]
    ) -> int:
        """Coût du meilleur parent moins le meilleur coût prédit d'un enfant, sur les coupes et les deux sens ; 0 si
        les génomes sont identiques. Négatif si aucun enfant prédit ne bat le meilleur parent."""
        if first.genome == second.genome:
            return 0
        first_costs = self.costs_of(first, period_costs)
        second_costs = self.costs_of(second, period_costs)
        best_parent = min(int(first_costs.sum()), int(second_costs.sum()))
        best_child = min(
            min(self.scorer.cut_scores(first_costs, second_costs).values()),
            min(self.scorer.cut_scores(second_costs, first_costs).values()),
        )
        return best_parent - best_child

    def costs_of(self, individual: Individu[G], period_costs: dict[int, np.ndarray]) -> np.ndarray:
        """Les coûts par période de ``individual``, calculés une fois par appel à ``select``."""
        key = id(individual)
        if key not in period_costs:
            period_costs[key] = self.evaluator.period_costs(individual.horaire)
        return period_costs[key]

    def pairing_record(self, generation: int) -> Record:
        """L'enregistrement ``parent_pairing`` de ``generation``, avec les totaux courants."""
        return make_record(ComplementaryRecordNames.PARENT_PAIRING, **{
            ComplementaryFields.GENERATION: int(generation),
            ComplementaryFields.PAIRS: self.totals.pairs,
            ComplementaryFields.FALLBACKS: self.totals.fallbacks,
            ComplementaryFields.PREDICTED_GAIN_SUM: self.totals.predicted_gain_sum,
        })

    def on_event(self, event: Event) -> list[Record]:
        if isinstance(event, RunStarted):
            self.totals = ComplementaryTotals()
        elif isinstance(event, GenerationEnded):
            record = self.pairing_record(event.generation)
            self.totals = ComplementaryTotals()
            return [record]
        return []
