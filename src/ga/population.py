"""Gestion de la population : ``SelectPop``, convergence et ``Restart`` du pseudo-code (décision D4).

Après les boucles NR et NM, la population contient μ parents et λ nouveaux individus, tous évalués.
``SurvivorSelector`` la ramène à μ individus ; ``ConvergenceCriterion`` dit si elle a convergé ; ``RestartPolicy``
la régénère alors en gardant une élite.

D4 (tranchée le 2026-11-16 et 2026-11-21, précisée à la révision de l'étape 8) :
    - remplacement : (μ+λ) sans doublons. Tri stable par ``cost.total`` croissant, un seul exemplaire de chaque
      génome identique, les μ meilleurs ; s'il y a moins de μ génomes distincts, on complète avec les doublons
      écartés, dans l'ordre des coûts. Le meilleur individu n'est jamais perdu ;
    - variante « peine de mort » : les faisables d'abord (sans doublons), puis les meilleurs infaisables
      selon ``cost.total`` pour compléter à μ. S'il manque encore des individus, même complément par les doublons
      écartés (faisables d'abord). Les deux sélecteurs suivent donc la même règle de complétion ;
    - convergence : le coût du meilleur n'a pas baissé depuis G générations ;
    - restart : on garde jusqu'à k meilleurs individus distincts et on régénère le reste avec le
      ``PopulationInitializer`` (étape 6). Pas de complément par des doublons pour l'élite : s'il y a moins de k
      génomes distincts, on en garde moins et on en régénère davantage, la taille de la population est conservée.

Les stratégies ne modifient jamais la population reçue ni ses individus (D7) : elles rendent un nouveau tuple.
"""

import random
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass

from src.ga.individual import Individu
from src.ga.initialization import PopulationInitializer
from src.ga.selection import check_selectable
from src.memetic.local_search import LocalSearchRecord
from src.model.evaluation import CostBreakdown, CostEvaluator


class PopulationDefaults:
    """Paramètres par défaut et bornes de la gestion de la population (D4)."""

    # Nombre de générations sans baisse du coût du meilleur avant de déclarer la convergence (G de D4).
    STAGNATION_GENERATIONS: int = 10
    MIN_STAGNATION_GENERATIONS: int = 1

    # Nombre de meilleurs individus gardés au restart (k de D4). Au moins 1 : le meilleur n'est jamais perdu.
    RESTART_ELITE_COUNT: int = 1
    MIN_RESTART_ELITE_COUNT: int = 1

    # Structure par âge (étape 10i, d'après ALPS) : places réservées aux jeunes lignées, et âge au-delà duquel une
    # lignée n'est plus jeune. 0 place : pas de structure par âge (PlusSurvivorSelector).
    YOUNG_SLOTS: int = 0
    MIN_YOUNG_SLOTS: int = 1
    YOUNG_MAX_AGE: int = 20
    MIN_YOUNG_MAX_AGE: int = 1


class PopulationMessages:
    """Gabarits des messages d'erreur de la gestion de la population."""

    INVALID_STAGNATION_GENERATIONS: str = (
        "Le nombre de générations de stagnation doit être au moins {minimum} ; trouvé {value}."
    )
    INVALID_ELITE_COUNT: str = "La taille de l'élite gardée au restart doit être au moins {minimum} ; trouvé {value}."
    ELITE_LARGER_THAN_POPULATION: str = (
        "L'élite gardée au restart ({elite_count} individus) dépasse la taille de la population ({size})."
    )
    INVALID_STAGNATION_POPULATION: str = "La population ne doit pas être vide."
    INVALID_YOUNG_SLOTS: str = "Le nombre de places réservées aux jeunes doit être un entier d'au moins {minimum} ; trouvé {value!r}."
    INVALID_YOUNG_MAX_AGE: str = "L'âge maximal d'une jeune lignée doit être un entier d'au moins {minimum} ; trouvé {value!r}."


class PopulationError(Exception):
    """Erreur de base de la gestion de la population."""


class InvalidPopulationParameterError(PopulationError):
    """Un paramètre de la gestion de la population (stagnation, élite) est hors de son domaine."""


class EmptyPopulationForConvergenceError(PopulationError):
    """Le critère de convergence a reçu une population vide."""


# ---------------------------------------------------------------------------------------------------------------------
# Interfaces
# ---------------------------------------------------------------------------------------------------------------------

class SurvivorSelector[G](ABC):
    """``SelectPop`` : ramène la population (parents et nouveaux individus) à ``size`` individus."""

    @abstractmethod
    def select(self, population: Sequence[Individu[G]], size: int, rng: random.Random) -> tuple[Individu[G], ...]:
        """Les ``size`` survivants de ``population`` ; ``population`` n'est pas modifiée.

        Raises:
            voir ``src.ga.selection.check_selectable`` (taille invalide, population vide, individu non évalué).
        """

    def select_at(
            self, population: Sequence[Individu[G]], size: int, rng: random.Random, generation: int
    ) -> tuple[Individu[G], ...]:
        """Comme ``select``, à la génération ``generation`` : c'est l'appel du moteur. Seuls les sélecteurs qui
        tiennent compte de l'âge des individus (``AgeLayeredSurvivorSelector``) se servent de ``generation`` ; les
        autres rendent ``select``."""
        return self.select(population, size, rng)


class ConvergenceCriterion[G](ABC):
    """Dit si la population a convergé. Appelé une fois par génération, après ``SelectPop``.

    Un critère peut garder un état d'une génération à l'autre (par exemple le meilleur coût vu et depuis quand) ;
    ``reset`` l'efface après un restart.
    """

    @abstractmethod
    def has_converged(self, population: Sequence[Individu[G]]) -> bool:
        """Vrai si ``population`` (évaluée, après ``SelectPop``) a convergé."""

    @abstractmethod
    def reset(self) -> None:
        """Oublie l'historique : appelé après un restart."""


@dataclass(frozen=True)
class RestartResult[G]:
    """Résultat d'un restart : l'élite gardée, les nouveaux individus (évalués) et les recherches locales faites
    pour les obtenir. Le moteur émet un ``IndividualCreated`` par nouvel individu et un ``LocalSearchDone`` par
    recherche (D8, D10)."""

    elite: tuple[Individu[G], ...]
    newcomers: tuple[Individu[G], ...]
    searches: tuple[LocalSearchRecord, ...] = ()

    @property
    def population(self) -> tuple[Individu[G], ...]:
        """La nouvelle population : l'élite, puis les nouveaux individus."""
        return self.elite + self.newcomers


class RestartPolicy[G](ABC):
    """``Restart`` : régénère une population qui a convergé."""

    @abstractmethod
    def restart(self, population: Sequence[Individu[G]], rng: random.Random) -> RestartResult[G]:
        """Nouvelle population évaluée, de même taille que ``population``, séparée en élite et nouveaux individus ;
        ``population`` n'est pas modifiée."""


# ---------------------------------------------------------------------------------------------------------------------
# Implémentations
# ---------------------------------------------------------------------------------------------------------------------

def _distinct_by_cost[G](
        ordered: Sequence[Individu[G]],
        size: int,
        *,
        fill_duplicates: bool = False,
) -> tuple[Individu[G], ...]:
    """Les ``size`` premiers individus de ``ordered`` en un seul exemplaire par génome (égalité d'``Individu``).

    ``ordered`` est déjà trié par ordre de préférence : l'ordre est conservé. Si ``ordered`` compte moins de
    ``size`` génomes distincts :
        - ``fill_duplicates`` faux : on rend ces génomes distincts, soit moins de ``size`` individus ;
        - ``fill_duplicates`` vrai : on complète avec les doublons écartés pendant le parcours, dans l'ordre où ils
          ont été rencontrés (donc dans l'ordre de préférence).

    Même avec ``fill_duplicates`` vrai, on rend tout ``ordered`` (moins de ``size`` individus) si ``ordered`` compte
    lui-même moins de ``size`` individus : aucune copie n'est inventée. Dans le moteur, cela n'arrive pas, car la
    population de ``SelectPop`` (μ+λ) compte toujours au moins μ individus.
    """
    unique: list[Individu[G]] = []
    duplicates: list[Individu[G]] = []
    for individu in ordered:
        if individu not in unique:
            unique.append(individu)
            if len(unique) == size:
                return tuple(unique)
        elif fill_duplicates:
            duplicates.append(individu)
    if fill_duplicates:
        unique.extend(duplicates[:size - len(unique)])
    return tuple(unique)


class PlusSurvivorSelector[G](SurvivorSelector[G]):
    """(μ+λ) sans doublons (D4) : tri stable par ``cost.total`` croissant, un seul exemplaire de chaque génome
    identique, les ``size`` meilleurs. S'il y a moins de ``size`` génomes distincts, complète avec des doublons,
    dans l'ordre des coûts.
    """

    def select(self, population: Sequence[Individu[G]], size: int, rng: random.Random) -> tuple[Individu[G], ...]:
        """Les ``size`` meilleurs individus distincts de ``population``, complétés par des doublons si besoin.

        Raises:
            voir ``src.ga.selection.check_selectable``.
        """
        check_selectable(population, size)
        ordered: list[Individu[G]] = sorted(population, key=lambda individu: individu.cost.total)
        return _distinct_by_cost(ordered, size, fill_duplicates=True)


class DeathPenaltySurvivorSelector[G](SurvivorSelector[G]):
    """Variante « peine de mort » (D4) : les individus faisables (``cost.is_feasible``) d'abord, sans doublons et
    par ``cost.total`` croissant ; s'il en reste moins de ``size``, complète avec les meilleurs infaisables selon
    ``cost.total``. S'il y a encore moins de ``size`` génomes distincts, complète avec les doublons écartés
    (faisables d'abord, puis par ``cost.total``), comme ``PlusSurvivorSelector``.
    """

    def select(self, population: Sequence[Individu[G]], size: int, rng: random.Random) -> tuple[Individu[G], ...]:
        """Les ``size`` meilleurs individus distincts, faisables d'abord, complétés par des doublons si besoin.

        Raises:
            voir ``src.ga.selection.check_selectable``.
        """
        check_selectable(population, size)
        ordered: list[Individu[G]] = sorted(
            population, key=lambda individu: (not individu.cost.is_feasible, individu.cost.total)
        )
        return _distinct_by_cost(ordered, size, fill_duplicates=True)


class AgeLayeredSurvivorSelector[G](SurvivorSelector[G]):
    """(μ+λ) à deux couches d'âge (étape 10i), d'après ALPS (Hornby, GECCO 2006) : un « restart continu ».

    Un individu est jeune à la génération ``g`` si l'âge de sa lignée, ``g - birth``, est inférieur à ``max_age``.
    Les survivants sont :
        1. les ``young_slots`` meilleurs jeunes distincts (moins s'il y en a moins) ;
        2. puis les meilleurs individus distincts restants, de tout âge, jusqu'à ``size`` ;
        3. s'il manque encore des individus, des doublons, dans l'ordre des coûts (comme ``PlusSurvivorSelector``).
    Ils sont rendus par coût croissant (tri stable).

    Sans ces places, un individu neuf (immigrant, ``MemeticConfig.immigrant_count``) est éliminé dès son arrivée par
    une population plus mûre : les places réservées le laissent mûrir, avec ses descendants, ``max_age`` générations.
    Un enfant hérite de la lignée la plus ancienne de ses parents (``Individu.birth``) : les descendants de l'élite
    ne sont pas jeunes.

    ``select`` (sans génération) prend pour génération courante la naissance la plus récente de la population.
    """

    def __init__(
            self,
            young_slots: int,
            max_age: int = PopulationDefaults.YOUNG_MAX_AGE,
    ) -> None:
        """
        Raises:
            InvalidPopulationParameterError: si ``young_slots < 1`` ou ``max_age < 1``, ou s'ils ne sont pas des
                entiers.
        """
        if not _is_integer_at_least(young_slots, PopulationDefaults.MIN_YOUNG_SLOTS):
            raise InvalidPopulationParameterError(PopulationMessages.INVALID_YOUNG_SLOTS.format(
                minimum=PopulationDefaults.MIN_YOUNG_SLOTS, value=young_slots
            ))
        if not _is_integer_at_least(max_age, PopulationDefaults.MIN_YOUNG_MAX_AGE):
            raise InvalidPopulationParameterError(PopulationMessages.INVALID_YOUNG_MAX_AGE.format(
                minimum=PopulationDefaults.MIN_YOUNG_MAX_AGE, value=max_age
            ))
        self.young_slots = young_slots
        self.max_age = max_age

    def select(self, population: Sequence[Individu[G]], size: int, rng: random.Random) -> tuple[Individu[G], ...]:
        """``select_at`` à la naissance la plus récente de la population.

        Raises:
            voir ``src.ga.selection.check_selectable``.
        """
        check_selectable(population, size)
        return self.select_at(population, size, rng, max(individu.birth for individu in population))

    def select_at(
            self, population: Sequence[Individu[G]], size: int, rng: random.Random, generation: int
    ) -> tuple[Individu[G], ...]:
        """Les ``size`` survivants à la génération ``generation``, comme le décrit la classe.

        Raises:
            voir ``src.ga.selection.check_selectable``.
        """
        check_selectable(population, size)
        ordered: list[Individu[G]] = sorted(population, key=lambda individu: individu.cost.total)
        young = [individu for individu in ordered if generation - individu.birth < self.max_age]
        survivors = list(_distinct_by_cost(young, min(self.young_slots, size)))
        others = [individu for individu in ordered if individu not in survivors]
        survivors.extend(_distinct_by_cost(others, size - len(survivors)))
        # Moins de ``size`` génomes distincts : on complète avec les exemplaires écartés, dans l'ordre des coûts.
        discarded = list(ordered)
        for individu in survivors:
            discarded.remove(individu)
        survivors.extend(discarded[:size - len(survivors)])
        return tuple(sorted(survivors, key=lambda individu: individu.cost.total))


def _is_integer_at_least(value: object, minimum: int) -> bool:
    """Vrai si ``value`` est un entier (pas un booléen) au moins égal à ``minimum``."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= minimum


class StagnationCriterion[G](ConvergenceCriterion[G]):
    """Convergence quand le coût du meilleur individu n'a pas baissé depuis ``generations`` générations (D4)."""

    def __init__(self, generations: int = PopulationDefaults.STAGNATION_GENERATIONS) -> None:
        """
        Raises:
            InvalidPopulationParameterError: si ``generations < PopulationDefaults.MIN_STAGNATION_GENERATIONS``.
        """
        if generations < PopulationDefaults.MIN_STAGNATION_GENERATIONS:
            raise InvalidPopulationParameterError(PopulationMessages.INVALID_STAGNATION_GENERATIONS.format(
                minimum=PopulationDefaults.MIN_STAGNATION_GENERATIONS, value=generations
            ))
        self.generations = generations
        self._best_cost: int | None = None
        self._count: int = 0

    def has_converged(self, population: Sequence[Individu[G]]) -> bool:
        """Vrai si le meilleur coût n'a pas baissé depuis ``generations`` générations.

        La première génération fixe la référence. Une hausse du coût compte comme une génération sans baisse.

        Raises:
            EmptyPopulationForConvergenceError: si ``population`` est vide.
        """
        if len(population) == 0:
            raise EmptyPopulationForConvergenceError(PopulationMessages.INVALID_STAGNATION_POPULATION)
        self._update_convergence(min(individu.cost.total for individu in population))
        return self._count >= self.generations

    def reset(self) -> None:
        self._best_cost = None
        self._count = 0

    def _update_convergence(self, best_cost: int) -> None:
        """Met à jour la référence et le compteur : une baisse du meilleur coût remet le compteur à zéro,
        sinon il augmente d'une génération. Le premier appel (après ``reset`` compris) fixe seulement la référence.
        """
        if self._best_cost is None:
            self._best_cost = best_cost
            self._count = 0
            return
        if self._best_cost > best_cost:
            self._best_cost = best_cost
            self._count = 0
        else:
            self._count += 1


class EliteRestart[G](RestartPolicy[G]):
    """Restart (D4) : garde jusqu'à ``elite_count`` meilleurs individus distincts (``cost.total``) et régénère le
    reste avec ``initializer`` ; les nouveaux individus sont évalués par ``evaluator``. Pour qu'ils passent aussi
    par le ``LocalSolver``, construire ``initializer`` avec son option ``local_solver`` (étape 6).

    L'élite n'est jamais complétée par des doublons : s'il y a moins de ``elite_count`` génomes distincts, on en
    garde moins et on en régénère davantage, de sorte que la taille de la population est conservée.

    Raises (``restart``):
        InvalidPopulationParameterError: si ``elite_count`` dépasse la taille de la population (c'est toujours le
            cas pour une population vide, car ``elite_count`` vaut au moins 1).
    """

    def __init__(
            self,
            initializer: PopulationInitializer[G],
            evaluator: CostEvaluator,
            elite_count: int = PopulationDefaults.RESTART_ELITE_COUNT,
    ) -> None:
        """
        Raises:
            InvalidPopulationParameterError: si ``elite_count < PopulationDefaults.MIN_RESTART_ELITE_COUNT``.
        """
        if elite_count < PopulationDefaults.MIN_RESTART_ELITE_COUNT:
            raise InvalidPopulationParameterError(PopulationMessages.INVALID_ELITE_COUNT.format(
                minimum=PopulationDefaults.MIN_RESTART_ELITE_COUNT, value=elite_count
            ))
        self.initializer = initializer
        self.evaluator = evaluator
        self.elite_count = elite_count

    def restart(self, population: Sequence[Individu[G]], rng: random.Random) -> RestartResult[G]:
        if self.elite_count > len(population):
            raise InvalidPopulationParameterError(PopulationMessages.ELITE_LARGER_THAN_POPULATION.format(
                elite_count=self.elite_count, size=len(population)
            ))
        sorted_population: list[Individu[G]] = sorted(population, key=lambda individu: individu.cost.total)
        elite: tuple[Individu[G], ...] = _distinct_by_cost(sorted_population, self.elite_count, fill_duplicates=False)
        missing_count: int = len(population) - len(elite)
        if missing_count == 0:
            return RestartResult(elite=elite, newcomers=())
        initialization = self.initializer.initialize(missing_count, rng)
        newcomers: list[Individu[G]] = []
        for individu in initialization.individuals:
            cost: CostBreakdown = self.evaluator.evaluate(individu.horaire)
            newcomers.append(individu.with_cost(cost))
        return RestartResult(elite=elite, newcomers=tuple(newcomers), searches=initialization.searches)
