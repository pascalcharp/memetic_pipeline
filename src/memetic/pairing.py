"""Interdiction de l'inceste : sélection de couples de parents assez distants (étape 10i).

Deux parents trop proches donnent un enfant presque identique à l'un d'eux, une quasi-copie dont la réparation est
perdue (``bench4_croisement_sans_appariement.md`` : avec appariement, 57 % des enfants sont à moins de 0,05 de leur
parent le plus proche quand la population converge). Un enfant « entre » ses parents est au plus à la moitié de leur
distance de son parent le plus proche : refuser les couples à moins de ``min_distance`` écarte ces quasi-copies.

``DistantPairSelector`` enveloppe un autre sélecteur de parents (le tournoi, en pratique) et ne change que le choix du
second parent de chaque couple. Il compte les tirages refusés et les replis, et les publie à chaque génération : le
taux de repli dit à quel point la population a convergé.

Ce module est hors de ``src/ga/selection.py`` parce qu'il dépend des événements (``observability.events``), comme
``src/memetic/adaptive.py`` ; ``src/ga`` ne dépend pas de l'observabilité.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from src.ga.individual import Individu
from src.ga.selection import ParentSelector, SelectionError, check_selectable
from src.model.distance import schedule_distance
from src.model.horaire import Horaire
from src.observability.collectors import MetricCollector
from src.observability.events import Event, GenerationEnded, Record, RunStarted, make_record


class PairingDefaults:
    """Paramètres par défaut et bornes de ``DistantPairSelector``."""

    # Seuil de 0,10 : un enfant « entre » des parents à moins de 0,10 est à moins de 0,05 de l'un d'eux, la classe
    # des quasi-copies de bench34_croisement_mesure.md.
    MIN_DISTANCE: float = 0.10
    MIN_DISTANCE_LOWER_BOUND: float = 0.0
    MIN_DISTANCE_UPPER_BOUND: float = 1.0
    MAX_TRIES: int = 10
    MIN_MAX_TRIES: int = 1
    # Avec appariement des employés par défaut, comme le croisement temporel (``OperatorDefaults.TEMPORAL_ALIGN``).
    ALIGN: bool = True
    PARENTS_PER_PAIR: int = 2
    # Un seul parent par appel au sélecteur enveloppé.
    PARENTS_PER_DRAW: int = 1


class PairingRecordNames:
    """Type de l'enregistrement produit à chaque génération."""

    PARENT_PAIRING: str = "parent_pairing"


class PairingFields:
    """Champs de l'enregistrement ``PairingRecordNames.PARENT_PAIRING``."""

    GENERATION: str = "generation"
    PAIRS: str = "pairs"
    REJECTED_DRAWS: str = "rejected_draws"
    FALLBACKS: str = "fallbacks"
    DISTANCE_SUM: str = "distance_sum"


class PairingMessages:
    """Gabarits des messages d'erreur de ``DistantPairSelector``."""

    INVALID_MIN_DISTANCE: str = "La distance minimale doit être entre {minimum} et {maximum} ; trouvé {value}."
    INVALID_MAX_TRIES: str = "Le nombre maximal de tirages doit être au moins {minimum} ; trouvé {value}."
    INVALID_ALIGN: str = "align doit être un booléen ; reçu {value!r}."
    INVALID_PERIOD_COUNT: str = "Le nombre de périodes doit être positif ; trouvé {value}."
    ODD_COUNT: str = "Les parents sont tirés par couples de {pair_size} : {count} n'en est pas un multiple."


class PairingError(SelectionError):
    """Erreur de ``DistantPairSelector``."""


class InvalidPairingParameterError(PairingError):
    """Un paramètre de ``DistantPairSelector`` est hors de son domaine, ou le nombre de parents demandé n'est pas un
    multiple de la taille d'un couple."""


@dataclass
class PairingTotals:
    """Totaux de l'appariement depuis la dernière génération : couples formés, tirages du second parent refusés,
    couples formés par repli, et somme des distances des couples retenus."""

    pairs: int = 0
    rejected_draws: int = 0
    fallbacks: int = 0
    distance_sum: float = 0.0


def employeewise_distance(first: Horaire, second: Horaire, period_count: int) -> float:
    """La part des cellules « employé × période » qui diffèrent, l'employé ``i`` de ``first`` comparé à l'employé
    ``i`` de ``second`` (sans appariement) : la distance que voit un croisement sans appariement.

    Raises:
        InvalidPairingParameterError: si ``period_count`` n'est pas positif.
    """
    if period_count <= 0:
        raise InvalidPairingParameterError(PairingMessages.INVALID_PERIOD_COUNT.format(value=period_count))
    first_grid = first.to_grid(period_count)
    second_grid = second.to_grid(period_count)
    differing_cells = int(np.count_nonzero(first_grid != second_grid))
    return differing_cells / first_grid.size


class DistantPairSelector[G](ParentSelector[G], MetricCollector):
    """Sélection de couples de parents à distance au moins ``min_distance`` l'un de l'autre (interdiction de l'inceste).

    Contrat d'appariement : le moteur groupe les parents rendus par ``select`` dans l'ordre, ``parent_count`` par
    croisement (``Memetic``, lot NR). Ce sélecteur rend donc ``count / 2`` couples consécutifs ; il n'accepte que des
    croisements à deux parents.

    Pour chaque couple :
        1. le premier parent est tiré par ``base`` (un appel à ``base.select`` pour un parent) ;
        2. le second aussi, un candidat à la fois, au plus ``max_tries`` fois : le premier candidat à distance
           ``≥ min_distance`` du premier parent est retenu ;
        3. si aucun ne l'est (**repli**), le candidat le plus éloigné est retenu ; à égalité, le premier tiré.

    Avec ``min_distance = 0``, le premier candidat est toujours retenu : les tirages, et donc les parents, sont ceux de
    ``base`` avec le même ``rng``.

    La distance est la part des cellules « employé × période » qui diffèrent, sur ``period_count`` périodes : après
    appariement des employés (``schedule_distance``) si ``align``, employé ``i`` contre employé ``i`` sinon
    (``employeewise_distance``). Elle doit suivre le réglage ``align`` du croisement : c'est la distance qu'il voit.

    À chaque ``GenerationEnded``, un enregistrement ``parent_pairing`` donne les totaux de la génération
    (``PairingTotals``) ; ``RunStarted`` les remet à zéro. Le sélecteur doit être abonné au hub de l'exécution
    (``ObservationHub.subscribe``) pour publier ses totaux ; le catalogue s'en charge. Les tirages ont lieu dans le fil
    principal, avant les tâches du lot : les totaux sont reproductibles (D7).
    """

    def __init__(
            self,
            base: ParentSelector[G],
            period_count: int,
            min_distance: float = PairingDefaults.MIN_DISTANCE,
            max_tries: int = PairingDefaults.MAX_TRIES,
            align: bool = PairingDefaults.ALIGN,
    ) -> None:
        """
        Raises:
            InvalidPairingParameterError: si ``period_count`` n'est pas positif, si ``min_distance`` n'est pas dans
                [0, 1], si ``max_tries < 1`` ou si ``align`` n'est pas un booléen.
        """
        if period_count <= 0:
            raise InvalidPairingParameterError(PairingMessages.INVALID_PERIOD_COUNT.format(value=period_count))
        if not PairingDefaults.MIN_DISTANCE_LOWER_BOUND <= min_distance <= PairingDefaults.MIN_DISTANCE_UPPER_BOUND:
            raise InvalidPairingParameterError(PairingMessages.INVALID_MIN_DISTANCE.format(
                minimum=PairingDefaults.MIN_DISTANCE_LOWER_BOUND,
                maximum=PairingDefaults.MIN_DISTANCE_UPPER_BOUND,
                value=min_distance,
            ))
        # bool est une sous-classe d'int : on refuse True et False comme nombre de tirages.
        if isinstance(max_tries, bool) or max_tries < PairingDefaults.MIN_MAX_TRIES:
            raise InvalidPairingParameterError(PairingMessages.INVALID_MAX_TRIES.format(
                minimum=PairingDefaults.MIN_MAX_TRIES, value=max_tries
            ))
        if not isinstance(align, bool):
            raise InvalidPairingParameterError(PairingMessages.INVALID_ALIGN.format(value=align))
        self.base = base
        self.period_count = period_count
        self.min_distance = min_distance
        self.max_tries = max_tries
        self.align = align
        self.totals = PairingTotals()

    def select(self, population: Sequence[Individu[G]], count: int, rng: random.Random) -> tuple[Individu[G], ...]:
        """``count / 2`` couples consécutifs, tirés comme le décrit la classe.

        Raises:
            voir ``check_selectable`` ;
            InvalidPairingParameterError: si ``count`` n'est pas un multiple de 2.
        """
        check_selectable(population, count)
        if count % PairingDefaults.PARENTS_PER_PAIR != 0:
            raise InvalidPairingParameterError(PairingMessages.ODD_COUNT.format(
                pair_size=PairingDefaults.PARENTS_PER_PAIR, count=count
            ))

        parents: list[Individu[G]] = []
        pair_count = count // PairingDefaults.PARENTS_PER_PAIR
        for _ in range(pair_count):
            first, second = self.select_pair(population, rng)
            parents.append(first)
            parents.append(second)
        return tuple(parents)

    def select_pair(self, population: Sequence[Individu[G]], rng: random.Random) -> tuple[Individu[G], Individu[G]]:
        """Un couple : le premier parent, puis le premier candidat assez éloigné, ou, à défaut, le plus éloigné."""
        first = self.draw_one(population, rng)

        farthest_candidate: Individu[G] | None = None
        farthest_distance = -1.0
        for _ in range(self.max_tries):
            candidate = self.draw_one(population, rng)
            distance = self.pair_distance(first, candidate)
            if distance >= self.min_distance:
                self.record_pair(distance)
                return first, candidate
            self.totals.rejected_draws += 1
            # Strictement plus loin : à égalité, le premier candidat tiré reste retenu.
            if distance > farthest_distance:
                farthest_candidate = candidate
                farthest_distance = distance

        self.totals.fallbacks += 1
        self.record_pair(farthest_distance)
        return first, farthest_candidate

    def draw_one(self, population: Sequence[Individu[G]], rng: random.Random) -> Individu[G]:
        """Un parent tiré par ``base``."""
        return self.base.select(population, PairingDefaults.PARENTS_PER_DRAW, rng)[0]

    def pair_distance(self, first: Individu[G], second: Individu[G]) -> float:
        """La distance normalisée des horaires de deux individus, avec ou sans appariement selon ``align``."""
        if self.align:
            return schedule_distance(first.horaire, second.horaire, self.period_count).normalized
        return employeewise_distance(first.horaire, second.horaire, self.period_count)

    def record_pair(self, distance: float) -> None:
        self.totals.pairs += 1
        self.totals.distance_sum += distance

    def pairing_record(self, generation: int) -> Record:
        """L'enregistrement ``parent_pairing`` de ``generation``, avec les totaux courants."""
        return make_record(PairingRecordNames.PARENT_PAIRING, **{
            PairingFields.GENERATION: int(generation),
            PairingFields.PAIRS: self.totals.pairs,
            PairingFields.REJECTED_DRAWS: self.totals.rejected_draws,
            PairingFields.FALLBACKS: self.totals.fallbacks,
            PairingFields.DISTANCE_SUM: self.totals.distance_sum,
        })

    def on_event(self, event: Event) -> list[Record]:
        if isinstance(event, RunStarted):
            self.totals = PairingTotals()
        elif isinstance(event, GenerationEnded):
            record = self.pairing_record(event.generation)
            self.totals = PairingTotals()
            return [record]
        return []
