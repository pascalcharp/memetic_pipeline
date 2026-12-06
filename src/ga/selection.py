"""Sélection : ``SelectParent`` et ``SelectMutable`` du pseudo-code (décisions D5 et D7).

Les sélecteurs tirent **par lot** (D7) : tous les individus d'une boucle NR ou NM sont tirés dans la population
avant de produire le moindre enfant. Ils comparent les individus sur ``cost.total`` (le coût à minimiser) ;
la population doit donc être entièrement évaluée.

Un sélecteur ne modifie jamais la population ni les individus. Le même individu peut être tiré plusieurs fois
(tirage avec remise). Le seul aléa provient du ``random.Random`` passé à chaque appel.
"""

import random
from abc import ABC, abstractmethod
from collections.abc import Sequence

from src.ga.individual import Individu


class SelectionDefaults:
    """Paramètres par défaut et bornes des sélecteurs."""

    TOURNAMENT_SIZE: int = 2
    MIN_TOURNAMENT_SIZE: int = 1
    MIN_SELECTION_COUNT: int = 1
    # Tournoi par couches d'âge (étape 10i, d'après ALPS) : part des couples tirés parmi les jeunes lignées, et âge
    # maximal d'une jeune lignée (le même que celui d'AgeLayeredSurvivorSelector).
    YOUNG_SHARE: float = 0.3
    MIN_YOUNG_SHARE: float = 0.0
    MAX_YOUNG_SHARE: float = 1.0
    YOUNG_MAX_AGE: int = 20
    MIN_YOUNG_MAX_AGE: int = 1
    PARENTS_PER_PAIR: int = 2


class SelectionMessages:
    """Gabarits des messages d'erreur de la sélection."""

    EMPTY_POPULATION: str = "Impossible de sélectionner dans une population vide."
    UNEVALUATED_INDIVIDUAL: str = "L'individu d'indice {index} n'est pas évalué : la sélection compare les coûts."
    INVALID_SELECTION_COUNT: str = "Le nombre d'individus à sélectionner doit être au moins {minimum} ; trouvé {value}."
    INVALID_TOURNAMENT_SIZE: str = "La taille du tournoi doit être au moins {minimum} ; trouvé {value}."
    INVALID_YOUNG_SHARE: str = "La part des couples jeunes doit être entre {minimum} et {maximum} ; trouvé {value!r}."
    INVALID_YOUNG_MAX_AGE: str = "L'âge maximal d'une jeune lignée doit être un entier d'au moins {minimum} ; trouvé {value!r}."
    ODD_COUNT: str = "Les parents sont tirés par couples de {pair_size} : {count} n'en est pas un multiple."


class SelectionError(Exception):
    """Erreur de base de la sélection."""


class EmptyPopulationError(SelectionError):
    """La population est vide."""


class UnevaluatedIndividualError(SelectionError):
    """Un individu de la population n'a pas de coût."""


class InvalidSelectionParameterError(SelectionError):
    """Un paramètre de sélection (nombre d'individus, taille du tournoi) est hors de son domaine."""


def check_selectable(population: Sequence[Individu], count: int) -> None:
    """Vérifications communes à tous les sélecteurs, à appeler au début de chaque ``select``.

    Raises:
        InvalidSelectionParameterError: si ``count < SelectionDefaults.MIN_SELECTION_COUNT``.
        EmptyPopulationError: si la population est vide.
        UnevaluatedIndividualError: si un individu n'est pas évalué (son indice est dans le message).
    """
    if count < SelectionDefaults.MIN_SELECTION_COUNT:
        raise InvalidSelectionParameterError(
            SelectionMessages.INVALID_SELECTION_COUNT.format(minimum=SelectionDefaults.MIN_SELECTION_COUNT, value=count)
        )
    if len(population) == 0:
        raise EmptyPopulationError(SelectionMessages.EMPTY_POPULATION)
    for index, individual in enumerate(population):
        if not individual.is_evaluated():
            raise UnevaluatedIndividualError(SelectionMessages.UNEVALUATED_INDIVIDUAL.format(index=index))


class ParentSelector[G](ABC):
    """``SelectParent`` : tire les parents des croisements d'une boucle NR.

    Le moteur groupe les parents rendus **dans l'ordre**, ``parent_count`` par croisement : un sélecteur peut donc
    former des couples (``DistantPairSelector``, ``src/memetic/pairing.py``, étape 10i).
    """

    @abstractmethod
    def select(self, population: Sequence[Individu[G]], count: int, rng: random.Random) -> tuple[Individu[G], ...]:
        """``count`` parents tirés dans ``population``, avec remise.

        Raises:
            voir ``check_selectable``.
        """


class MutableSelector[G](ABC):
    """``SelectMutable`` : tire les individus à muter d'une boucle NM."""

    @abstractmethod
    def select(self, population: Sequence[Individu[G]], count: int, rng: random.Random) -> tuple[Individu[G], ...]:
        """``count`` individus à muter tirés dans ``population``, avec remise.

        Raises:
            voir ``check_selectable``.
        """


class TournamentSelector[G](ParentSelector[G]):
    """Sélection par tournoi : pour chaque parent, tire ``size`` individus au hasard (avec remise) et retient
    celui de plus faible ``cost.total``. Un tournoi de taille 1 est un tirage uniforme.
    """

    def __init__(self, size: int = SelectionDefaults.TOURNAMENT_SIZE) -> None:
        """
        Raises:
            InvalidSelectionParameterError: si ``size < SelectionDefaults.MIN_TOURNAMENT_SIZE``.
        """
        if size < SelectionDefaults.MIN_TOURNAMENT_SIZE:
            raise InvalidSelectionParameterError(
                SelectionMessages.INVALID_TOURNAMENT_SIZE.format(minimum=SelectionDefaults.MIN_TOURNAMENT_SIZE, value=size)
            )
        self.size = size

    def select(self, population: Sequence[Individu[G]], count: int, rng: random.Random) -> tuple[Individu[G], ...]:
        check_selectable(population, count)
        return tuple(self._play_tournament_round(population, rng) for _ in range(count))

    def _play_tournament_round(self, population: Sequence[Individu[G]], rng: random.Random) -> Individu[G]:
        round_population: list[Individu[G]] = rng.choices(population, k=self.size)
        round_winner = min(round_population, key=lambda element: element.cost.total)
        return round_winner


class AgeLayeredTournamentSelector[G](ParentSelector[G]):
    """Tournoi par couches d'âge (étape 10i), d'après ALPS (Hornby, GECCO 2006), à utiliser avec
    ``AgeLayeredSurvivorSelector`` et des immigrants.

    Un individu est jeune si l'âge de sa lignée, mesuré depuis la naissance la plus récente de la population
    (``max(birth) - birth``), est inférieur à ``max_age``. Avec des immigrants à chaque génération, cette naissance
    la plus récente est celle des immigrants de la génération précédente.

    Les parents sont tirés par couples consécutifs (croisements à deux parents) : chaque couple est, avec la
    probabilité ``young_share`` et s'il y a au moins un jeune, formé de deux tournois parmi les jeunes ; sinon, de deux
    tournois dans toute la population. Sans cela, un jeune (coûteux) perd presque tous ses tournois contre la
    population mûre, et la couche jeune survit sans se reproduire. Avec ``young_share = 0``, les parents sont ceux de
    ``TournamentSelector`` avec le même ``rng``, à un tirage près par couple.
    """

    def __init__(
            self,
            size: int = SelectionDefaults.TOURNAMENT_SIZE,
            young_share: float = SelectionDefaults.YOUNG_SHARE,
            max_age: int = SelectionDefaults.YOUNG_MAX_AGE,
    ) -> None:
        """
        Raises:
            InvalidSelectionParameterError: si ``size < 1``, si ``young_share`` n'est pas dans [0, 1] ou si
                ``max_age`` n'est pas un entier d'au moins 1.
        """
        self.tournament = TournamentSelector(size)
        if (isinstance(young_share, bool) or not isinstance(young_share, (int, float))
                or not SelectionDefaults.MIN_YOUNG_SHARE <= young_share <= SelectionDefaults.MAX_YOUNG_SHARE):
            raise InvalidSelectionParameterError(SelectionMessages.INVALID_YOUNG_SHARE.format(
                minimum=SelectionDefaults.MIN_YOUNG_SHARE, maximum=SelectionDefaults.MAX_YOUNG_SHARE, value=young_share
            ))
        if isinstance(max_age, bool) or not isinstance(max_age, int) or max_age < SelectionDefaults.MIN_YOUNG_MAX_AGE:
            raise InvalidSelectionParameterError(SelectionMessages.INVALID_YOUNG_MAX_AGE.format(
                minimum=SelectionDefaults.MIN_YOUNG_MAX_AGE, value=max_age
            ))
        self.young_share = young_share
        self.max_age = max_age

    def select(self, population: Sequence[Individu[G]], count: int, rng: random.Random) -> tuple[Individu[G], ...]:
        """``count / 2`` couples consécutifs, tirés comme le décrit la classe.

        Raises:
            voir ``check_selectable`` ;
            InvalidSelectionParameterError: si ``count`` n'est pas un multiple de 2.
        """
        check_selectable(population, count)
        if count % SelectionDefaults.PARENTS_PER_PAIR != 0:
            raise InvalidSelectionParameterError(SelectionMessages.ODD_COUNT.format(
                pair_size=SelectionDefaults.PARENTS_PER_PAIR, count=count
            ))
        newest = max(individual.birth for individual in population)
        young = [individual for individual in population if newest - individual.birth < self.max_age]
        parents: list[Individu[G]] = []
        for _ in range(count // SelectionDefaults.PARENTS_PER_PAIR):
            pool = young if young and rng.random() < self.young_share else population
            parents.extend(self.tournament.select(pool, SelectionDefaults.PARENTS_PER_PAIR, rng))
        return tuple(parents)


class UniformMutableSelector[G](MutableSelector[G]):
    """Tirage uniforme des individus à muter, sans regard au coût."""

    def select(self, population: Sequence[Individu[G]], count: int, rng: random.Random) -> tuple[Individu[G], ...]:
        check_selectable(population, count)
        return tuple(rng.choices(population, k=count))
