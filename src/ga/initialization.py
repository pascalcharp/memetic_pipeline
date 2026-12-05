"""Initialisation de la population : la ligne « Initialiser population P » du pseudo-code.

Un ``PopulationInitializer`` produit des individus **non évalués** : l'évaluation est la responsabilité du
moteur, qui évalue de la même façon les individus initiaux, les enfants et les mutants.

Premier initialiseur : ``RandomBlockInitializer``, pour l'encodage par blocs (D1). Il tire au hasard des génomes
structurellement faisables, ce qui revient à respecter, pour chaque gène :
    - chaque durée de bloc d_i ≥ ``ShiftStructure.MIN_ACTIVITY_DURATION`` (4) ;
    - 22 ≤ d1 + d2 + d3 + d4 ≤ 30, soit 6 à 8 heures rémunérées (``fin - debut = Σd + 5``, entre
      ``ShiftStructure.MIN_SHIFT_SPAN`` et ``MAX_SHIFT_SPAN``) ;
    - le quart entier dans la plage utile : ``first_useful_period ≤ debut`` et ``fin ≤ last_useful_period`` ;
    - chaque activité dans 1..``activity_count``.
Le test de référence est ``FeasibilityChecker`` : tout individu produit doit être sans violation.

Option : chaque individu initial passe par un ``LocalSolver`` avant d'entrer dans la population. L'initialiseur
rend alors aussi ces recherches locales (``InitializationResult.searches``) : le moteur émet un ``LocalSearchDone``
pour chacune, et la charge du solveur à l'initialisation et au restart est mesurée (D10).
"""

import math
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.ga.chromosome import ActivityBlock, BlockEncoding, BlockGene, BlockGenome
from src.ga.individual import Individu
from src.memetic.local_search import LocalSearchRecord, LocalSolver
from src.utils.io import ProblemInstance
from src.model.shift_rules import ShiftStructure


class InitializationDefaults:
    """Bornes des paramètres de l'initialisation."""

    MIN_POPULATION_SIZE: int = 1
    # Répartition uniforme du surplus entre les blocs (« étoiles et barres ») : 3 barres parmi surplus + 3 positions.
    BAR_COUNT: int = ShiftStructure.ACTIVITIES_PER_SHIFT - 1


class DurationSampling:
    """Loi du tirage des durées des blocs dans ``RandomBlockInitializer`` (paramètre ``duration_sampling``).

    - ``MULTINOMIAL`` (référence, étape 6) : durée totale uniforme, puis le surplus au-dessus du minimum distribué une
      période à la fois à un bloc tiré au hasard. La loi des durées est multinomiale : les blocs de durées voisines
      dominent, et les quarts déséquilibrés (un bloc long, les autres courts) ne sont presque jamais tirés (35 % des
      structures valides de bench_4 jamais tirées en 200 000 quarts, étape 10i).
    - ``UNIFORM`` (étape 10i) : chaque structure valide (début et quatre durées) a la même probabilité. La durée
      totale est tirée en proportion du nombre de structures qui l'ont, puis la répartition du surplus est uniforme
      parmi les répartitions possibles, puis le début est uniforme.
    """

    MULTINOMIAL: str = "multinomial"
    UNIFORM: str = "uniform"
    ALL: tuple[str, ...] = (MULTINOMIAL, UNIFORM)


class InitializationMessages:
    """Gabarits des messages d'erreur de l'initialisation."""

    INVALID_POPULATION_SIZE: str = "La taille de la population doit être au moins {minimum} ; trouvé {value}."
    INVALID_DURATION_SAMPLING: str = "Le tirage des durées doit être parmi {known} ; trouvé {value!r}."


class InitializationError(Exception):
    """Erreur de base de l'initialisation de la population."""


class InvalidPopulationSizeError(InitializationError):
    """La taille demandée est hors de son domaine."""


class InvalidDurationSamplingError(InitializationError):
    """La loi de tirage des durées demandée est inconnue."""


@dataclass(frozen=True)
class InitializationResult[G]:
    """Résultat d'une initialisation : les individus, non évalués, et les recherches locales faites pour les
    obtenir (vide sans ``LocalSolver``), dans l'ordre des individus."""

    individuals: tuple[Individu[G], ...]
    searches: tuple[LocalSearchRecord, ...] = ()


class PopulationInitializer[G](ABC):
    """Stratégie d'initialisation de la population (D5)."""

    @abstractmethod
    def initialize(self, size: int, rng: random.Random) -> InitializationResult[G]:
        """``size`` individus non évalués, avec les recherches locales faites pour les obtenir. Le seul aléa provient
        de ``rng`` : même état ⇒ même résultat.

        Raises:
            InvalidPopulationSizeError: si ``size < InitializationDefaults.MIN_POPULATION_SIZE``.
        """


class RandomBlockInitializer(PopulationInitializer[BlockGenome]):
    """Génomes ``BlockGenome`` structurellement faisables, tirés au hasard (D1).

    Si ``local_solver`` est donné, chaque horaire tiré lui est passé, et l'individu est construit à partir de
    l'horaire rendu (ré-encodé par ``encoding``) ; chaque appel est noté dans ``InitializationResult.searches``.

    ``duration_sampling`` choisit la loi des durées des blocs (``DurationSampling``) ; la référence est
    ``MULTINOMIAL``, qui garde les séries passées reproductibles.

    Raises (``__init__``):
        InvalidDurationSamplingError: si ``duration_sampling`` n'est pas dans ``DurationSampling.ALL``.
    """

    def __init__(
        self,
        instance: ProblemInstance,
        encoding: BlockEncoding,
        local_solver: LocalSolver | None = None,
        duration_sampling: str = DurationSampling.MULTINOMIAL,
    ) -> None:
        if duration_sampling not in DurationSampling.ALL:
            raise InvalidDurationSamplingError(InitializationMessages.INVALID_DURATION_SAMPLING.format(
                known=", ".join(DurationSampling.ALL), value=duration_sampling
            ))
        self.instance = instance
        self.encoding = encoding
        self.local_solver = local_solver
        self.duration_sampling = duration_sampling

    def initialize(self, size: int, rng: random.Random) -> InitializationResult[BlockGenome]:
        """Initialise une population de taille ``size``."""
        if size < InitializationDefaults.MIN_POPULATION_SIZE:
            raise InvalidPopulationSizeError(
                InitializationMessages.INVALID_POPULATION_SIZE.format(
                    minimum=InitializationDefaults.MIN_POPULATION_SIZE,
                    value=size,
                )
            )

        population: list[Individu[BlockGenome]] = []
        searches: list[LocalSearchRecord] = []

        for _ in range(size):
            genome = self.random_genome(rng)
            individu = Individu.from_genome(genome, self.encoding)

            if self.local_solver is not None:
                result = self.local_solver.improve(individu.horaire, rng)
                searches.append(LocalSearchRecord(input_horaire=individu.horaire, result=result))
                genome = self.encoding.encode(result.horaire)
                individu = Individu.from_genome(genome, self.encoding)

            population.append(individu)

        return InitializationResult(individuals=tuple(population), searches=tuple(searches))

    def random_genome(self, rng: random.Random) -> BlockGenome:
        """Génère un génome contenant un gène faisable pour chaque employé."""
        genes: list[BlockGene] = []

        for _ in range(self.instance.employee_count):
            gene = self.random_gene(rng)
            genes.append(gene)

        return tuple(genes)  # Étape 6 (Mély)

    def random_gene(self, rng: random.Random) -> BlockGene:
        """Génère un quart aléatoire structurellement faisable pour un employé, selon ``duration_sampling``."""
        if self.duration_sampling == DurationSampling.UNIFORM:
            return self.uniform_gene(rng)
        return self.multinomial_gene(rng)

    def multinomial_gene(self, rng: random.Random) -> BlockGene:
        """Quart de référence (étape 6, Mély) : durée totale uniforme, surplus distribué période par période."""
        paid_break_duration = 2 * ShiftStructure.BREAK_DURATION

        minimum_total = (
            ShiftStructure.MIN_PAID_HOURS
            * ShiftStructure.PERIODS_PER_HOUR
            - paid_break_duration
        )

        maximum_total = (
            ShiftStructure.MAX_PAID_HOURS
            * ShiftStructure.PERIODS_PER_HOUR
            - paid_break_duration
        )

        available_span = (
            self.instance.last_useful_period
            - self.instance.first_useful_period
        )

        maximum_total = min(
            maximum_total,
            available_span
            - ShiftStructure.BREAK_DURATION
            - ShiftStructure.LUNCH_DURATION,
        )

        total_duration = rng.randint(minimum_total, maximum_total)

        durations: list[int] = []
        for _ in range(ShiftStructure.ACTIVITIES_PER_SHIFT):
            durations.append(ShiftStructure.MIN_ACTIVITY_DURATION)

        remaining = total_duration - sum(durations)
        for _ in range(remaining):
            index = rng.randrange(ShiftStructure.ACTIVITIES_PER_SHIFT)
            durations[index] += 1

        blocks: list[ActivityBlock] = []
        for duration in durations:
            activity = rng.randint(1, self.instance.activity_count)
            blocks.append(ActivityBlock(activity=activity, duration=duration))

        shift_span = (
            total_duration
            + ShiftStructure.BREAK_DURATION
            + ShiftStructure.LUNCH_DURATION
        )

        latest_start = self.instance.last_useful_period - shift_span
        start = rng.randint(self.instance.first_useful_period, latest_start)

        return BlockGene(
            start=start,
            blocks=tuple(blocks),
        )  # Étape 6 (Mély)

    def total_duration_bounds(self) -> tuple[int, int]:
        """Durée travaillée totale (somme des quatre blocs) minimale et maximale, comme ``multinomial_gene``."""
        paid_break_duration = 2 * ShiftStructure.BREAK_DURATION
        minimum_total = ShiftStructure.MIN_PAID_HOURS * ShiftStructure.PERIODS_PER_HOUR - paid_break_duration
        maximum_total = ShiftStructure.MAX_PAID_HOURS * ShiftStructure.PERIODS_PER_HOUR - paid_break_duration
        available_span = self.instance.last_useful_period - self.instance.first_useful_period
        maximum_total = min(
            maximum_total, available_span - ShiftStructure.BREAK_DURATION - ShiftStructure.LUNCH_DURATION
        )
        return minimum_total, maximum_total

    def latest_start(self, total_duration: int) -> int:
        """Dernier début possible pour une durée travaillée totale ``total_duration``, comme ``multinomial_gene``."""
        shift_span = total_duration + ShiftStructure.BREAK_DURATION + ShiftStructure.LUNCH_DURATION
        return self.instance.last_useful_period - shift_span

    def structure_counts(self) -> dict[int, int]:
        """Pour chaque durée travaillée totale, le nombre de structures valides (répartitions × débuts)."""
        minimum_total, maximum_total = self.total_duration_bounds()
        counts: dict[int, int] = {}
        for total in range(minimum_total, maximum_total + 1):
            surplus = total - ShiftStructure.ACTIVITIES_PER_SHIFT * ShiftStructure.MIN_ACTIVITY_DURATION
            compositions = math.comb(surplus + InitializationDefaults.BAR_COUNT, InitializationDefaults.BAR_COUNT)
            starts = self.latest_start(total) - self.instance.first_useful_period + 1
            counts[total] = compositions * max(starts, 0)
        return counts

    @staticmethod
    def uniform_split(surplus: int, rng: random.Random) -> list[int]:
        """Une répartition de ``surplus`` périodes entre les quatre blocs, uniforme parmi toutes les répartitions
        (« étoiles et barres » : 3 barres tirées parmi ``surplus + 3`` positions)."""
        bars = sorted(rng.sample(range(surplus + InitializationDefaults.BAR_COUNT), InitializationDefaults.BAR_COUNT))
        edges = [-1] + bars + [surplus + InitializationDefaults.BAR_COUNT]
        return [edges[i + 1] - edges[i] - 1 for i in range(len(edges) - 1)]

    def uniform_gene(self, rng: random.Random) -> BlockGene:
        """Quart tiré uniformément parmi les structures valides (étape 10i, voir ``DurationSampling.UNIFORM``)."""
        counts = self.structure_counts()
        totals = list(counts)
        total_duration = rng.choices(totals, weights=[counts[total] for total in totals])[0]
        surplus = total_duration - ShiftStructure.ACTIVITIES_PER_SHIFT * ShiftStructure.MIN_ACTIVITY_DURATION
        durations = [ShiftStructure.MIN_ACTIVITY_DURATION + part for part in self.uniform_split(surplus, rng)]
        blocks = tuple(
            ActivityBlock(activity=rng.randint(1, self.instance.activity_count), duration=duration)
            for duration in durations
        )
        start = rng.randint(self.instance.first_useful_period, self.latest_start(total_duration))
        return BlockGene(start=start, blocks=blocks)
