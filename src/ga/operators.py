"""Opérateurs de variation : ``Recombine`` et ``Mute`` du pseudo-code (décisions D5 et D7).

Un opérateur de variation est lié à un encodage (D5) : il manipule des **génomes** de type ``G``, jamais des
individus. Le moteur construit ensuite les individus (``Individu.from_genome``) et les évalue. La compatibilité
entre un opérateur et l'encodage choisi est vérifiée à l'assemblage (``OperatorRegistry``, ``src/ga/registry.py``).

Les opérateurs ne modifient jamais leurs entrées : ils rendent de nouveaux génomes (D7). Le seul aléa provient
du ``random.Random`` passé à chaque appel : même état ⇒ même résultat.

Opérateurs pour l'encodage par blocs (D1) ; un gène est le quart complet d'un employé :
    - ``UniformGeneCrossover`` : échange de gènes entiers entre deux parents ;
    - ``AlignedUniformCrossover`` : le même échange, après appariement des employés des deux parents (étape 10i) ;
    - ``GreedyCoverageCrossover`` : choisit, un à un, les quarts des deux parents qui couvrent le mieux la demande
      (étape 10i) ;
    - ``TemporalCutCrossover`` : coupe l'horaire à une période ; avant elle, les quarts viennent d'un parent, après,
      de l'autre (étape 10i). Avec deux coupes, le milieu de la journée vient du second parent ;
    - ``LinearInterpolationCrossover`` : interpole les jalons des quarts appariés des deux parents (étape 10i) ;
    - ``ShiftStartMutation`` : décale un quart entier ;
    - ``BlockBoundaryMutation`` : déplace la frontière entre deux blocs voisins (Σd conservée) ;
    - ``ActivityMutation`` : change l'activité d'un bloc.
Opérateurs témoins (étape 10d) : ils ignorent leurs entrées et rendent des génomes tirés au hasard, comme à
l'initialisation, pour mesurer ce que les vrais opérateurs apportent :
    - ``RandomGenomeCrossover`` : deux génomes aléatoires, quels que soient les parents ;
    - ``RandomGenomeMutation`` : un génome aléatoire, quel que soit le génome reçu.
Témoin du croisement temporel (étape 10i) :
    - ``CutBreakCrossover`` : copie chaque parent et casse les quarts qui chevauchent une période tirée au hasard, sans
      rien prendre à l'autre parent.
Un opérateur peut produire un génome infaisable (D6) ; la première expérience de l'étape 10 mesurera le taux
de faisabilité des enfants par opérateur.
"""

import itertools
import math
import random
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Generator, Literal

import numpy as np

from src.ga.chromosome import ActivityBlock, BlockEncoding, BlockGene, BlockGenome, Encoding
from src.ga.initialization import RandomBlockInitializer
from src.memetic.local_search import Release, activity_blocks, milestone_values, window_release
from src.model.distance import employee_mismatches, min_cost_assignment
from src.model.evaluation import CostEvaluator
from src.model.feasibility import FeasibilityChecker
from src.model.horaire import Horaire, HoraireEmploye
from src.model.shift_rules import ModelIndexing, ShiftStructure
from src.utils.io import ProblemInstance


class OperatorDefaults:
    """Paramètres par défaut des opérateurs de variation."""

    # Les croisements de ce module prennent deux parents.
    CROSSOVER_PARENT_COUNT: int = 2

    # RandomGenomeCrossover rend autant d'enfants que UniformGeneCrossover : le témoin de l'étape 10d soumet ainsi
    # au solveur le même nombre d'individus par génération (2 × NR) que le mémétique.
    RANDOM_CROSSOVER_CHILD_COUNT: int = 2

    # BlockBoundaryMutation : nombre de périodes déplacées d'un bloc à l'autre, tiré dans cet intervalle (bornes
    # incluses). Une petite amplitude garde la mutation locale (voir docs/archive/TODO.md, 7b, pour une amplitude calculée).
    MIN_BOUNDARY_TRANSFER: int = 1
    MAX_BOUNDARY_TRANSFER: int = 3

    # ShiftStartMutation : amplitude du décalage du début, en périodes, tirée dans cet intervalle (bornes incluses),
    # puis appliquée dans l'une des deux directions (vers le plus tôt, vers le plus tard). Jamais nulle.
    MIN_SHIFT_AMPLITUDE: int = 1
    MAX_SHIFT_AMPLITUDE: int = 3
    SHIFT_DIRECTIONS: tuple[int, int] = (-1, 1)

    # ActivityMutation : il faut au moins deux activités pour qu'un bloc puisse en changer.
    MIN_ACTIVITY_COUNT_TO_MUTATE: int = 2

    # GreedyCoverageCrossover : deux enfants, comme UniformGeneCrossover, pour garder 2 × NR enfants par génération.
    GREEDY_CHILD_COUNT: int = 2
    # À chaque étape, le quart est tiré parmi les GREEDY_CANDIDATE_COUNT meilleurs. Avec 1, le glouton est pur et ses
    # deux enfants sont presque toujours identiques ; avec 2, ils diffèrent tout en restant proches du glouton.
    GREEDY_CANDIDATE_COUNT: int = 2
    MIN_GREEDY_CANDIDATE_COUNT: int = 1

    # TemporalCutCrossover : la période de coupe t est tirée dans [début de la plage utile + CUT_MARGIN,
    # fin de la plage utile] ; chaque côté de la coupe garde ainsi au moins une période utile.
    CUT_MARGIN: int = 1
    # TemporalCutCrossover : nombre de coupes. 1 : début d'un parent, fin de l'autre ; 2 : le milieu de la journée
    # vient du second parent (croisement à deux points).
    CUT_COUNT: int = 1
    MIN_CUT_COUNT: int = 1
    MAX_CUT_COUNT: int = 2
    # TemporalCutCrossover : appariement des employés du second parent à ceux du premier avant la coupe. False sert
    # de témoin : chaque employé prend le début de son quart à un parent et la fin au même employé (même indice) de
    # l'autre, sans tenir compte de la ressemblance des quarts.
    TEMPORAL_ALIGN: bool = True
    # GuidedCutCrossover : la coupe de chaque enfant est tirée parmi les GUIDED_CUT_CANDIDATE_COUNT coupes au meilleur
    # score (coût du début pris au premier parent plus coût de la fin pris au second). Avec 1, la coupe est la meilleure ;
    # avec le nombre de coupes possibles (43 sur bench_4), le tirage redevient uniforme. 4 garde environ le dixième des
    # coupes de bench_4 et de bench_5.
    GUIDED_CUT_CANDIDATE_COUNT: int = 4
    MIN_GUIDED_CUT_CANDIDATE_COUNT: int = 1
    # OnePointBlockCrossover : chaque gène occupe GENE_POSITIONS positions dans la suite de blocs (le début, puis les
    # quatre blocs d'activité). La coupe k est tirée dans [ONE_POINT_MIN_CUT, positions - 1] : chaque parent donne au
    # moins une position, sinon l'enfant serait une copie.
    GENE_POSITIONS: int = 1 + ShiftStructure.ACTIVITIES_PER_SHIFT
    ONE_POINT_MIN_CUT: int = 1

    # CutBreakCrossover (témoin de temporal_cut) : nombre de quarts cassés par enfant parmi ceux qui chevauchent la
    # coupe. Calibration du 2026-12-02 : un enfant temporel libère en moyenne 7 (bench_4) à 10 (bench_5) variables de
    # plus qu'un mutant, soit environ un employé (9 variables).
    BREAK_COUNT: int = 1
    MIN_BREAK_COUNT: int = 1

    # LinearInterpolationCrossover : le poids d du second parent est tiré dans [0, max_weight]. max_weight règle la
    # distance des enfants à leurs parents : 0,5 couvre tout, du parent au mi-chemin.
    INTERPOLATION_MAX_WEIGHT: float = 0.5
    MIN_INTERPOLATION_WEIGHT: float = 0.0
    MAX_INTERPOLATION_WEIGHT: float = 0.5
    # Arrondi des jalons interpolés : floor(x + 1/2), croissant, qui préserve les écarts entiers (voir la classe).
    ROUNDING_OFFSET: float = 0.5

    # ConsensusCrossover : au plus ce nombre de variables du consensus libérées autour du centre. Même cible que les
    # fenêtres de réparation (NeighborhoodDefaults.REPAIR_TARGET_VARIABLES, calibrée le 2026-11-30) : une fenêtre de
    # 16 variables est presque toujours résolue jusqu'au bout, pour une fraction de l'effort d'un enfant temporel.
    CONSENSUS_TARGET_VARIABLES: int = 16
    MIN_CONSENSUS_TARGET_VARIABLES: int = 1
    # La fenêtre grandit d'une période de chaque côté à la fois, à partir d'un rayon nul (la seule période du centre).
    INITIAL_WINDOW_RADIUS: int = 0
    WINDOW_RADIUS_STEP: int = 1

    # MixedCrossover : les poids des croisements mélangés sont strictement positifs.
    MIN_MIXED_WEIGHT_EXCLUSIVE: float = 0.0


class JunctionModes:
    """Raccord des morceaux d'un quart dans ``TemporalCutCrossover`` (paramètre ``junction``).

    - ``FREE`` : chaque jalon vient du parent de son segment, même si les morceaux se raccordent mal ; le quart peut
      être structurellement infaisable, et la recherche locale le libère en entier (D11).
    - ``CLEAN`` : si le raccord libre est infaisable, on prend le découpage faisable le plus proche (le moins de jalons
      changés de parent) ; deux parents faisables donnent des enfants faisables.
    """

    FREE: str = "free"
    CLEAN: str = "clean"
    ALL: tuple[str, ...] = (FREE, CLEAN)


class OperatorMessages:
    """Gabarits des messages d'erreur des opérateurs de variation."""

    WRONG_PARENT_COUNT: str = "Le croisement {operator} attend {expected} parents ; reçu {found}."
    PARENT_LENGTH_MISMATCH: str = "Les parents du croisement {operator} n'ont pas le même nombre de gènes : {lengths}."
    EMPTY_GENOME: str = "La mutation {operator} a reçu un génome sans aucun gène."
    GENE_CANNOT_GIVE: str = "Aucun bloc du gène ne peut céder {transfer} périodes à un voisin sans descendre sous {minimum}."
    INVALID_CANDIDATE_COUNT: str = "Le croisement {operator} attend candidate_count ≥ {minimum} ; reçu {value}."
    INVALID_CUT_COUNT: str = "Le croisement {operator} attend {minimum} ≤ cut_count ≤ {maximum} ; reçu {value}."
    INVALID_JUNCTION: str = "Le croisement {operator} attend junction parmi {known} ; reçu {value}."
    INVALID_ALIGN: str = "Le croisement {operator} attend un booléen pour align ; reçu {value!r}."
    INVALID_BREAK_COUNT: str = "Le croisement {operator} attend break_count ≥ {minimum} ; reçu {value}."
    INVALID_MAX_WEIGHT: str = "Le croisement {operator} attend {minimum} < max_weight ≤ {maximum} ; reçu {value}."
    INVALID_TARGET_VARIABLES: str = "Le croisement {operator} attend target_variables ≥ {minimum} ; reçu {value}."
    INVALID_MIX: str = (
        "Le croisement {operator} attend au moins un croisement et un poids strictement positif par croisement ; "
        "reçu {count} croisement(s) et les poids {weights}."
    )
    INVALID_MUTATION_MIX: str = (
        "La mutation {operator} attend au moins une mutation et un poids strictement positif par mutation ; "
        "reçu {count} mutation(s) et les poids {weights}."
    )
    INCOMPATIBLE_MUTATION: str = "La mutation {component} ne manipule pas les génomes de {encoding} ; {operator} ne peut pas la mélanger."
    MIXED_PARENT_COUNTS: str = "Les croisements mélangés par {operator} n'attendent pas le même nombre de parents : {counts}."
    INCOMPATIBLE_COMPONENT: str = "Le croisement {component} ne manipule pas les génomes de {encoding} ; {operator} ne peut pas le mélanger."


class OperatorError(Exception):
    """Erreur de base des opérateurs de variation (pas pour un génome qui décode en horaire infaisable)."""


class WrongParentCountError(OperatorError):
    """Le croisement n'a pas reçu le nombre de parents attendu."""


class ParentLengthMismatchError(OperatorError):
    """Les parents d'un croisement n'ont pas le même nombre de gènes."""

class EmptyGenomeError(OperatorError):
    """La mutation a reçu un génome sans aucun gène : c'est une erreur d'appel, pas un cas de l'exécution."""

class GeneCannotMutateBoundaryError(OperatorError):
    """Le gène n'a aucun bloc valide permettant une mutation qui respecte Σd."""


class InvalidOperatorParameterError(OperatorError):
    """Un paramètre d'opérateur est hors de son domaine (par exemple, ``candidate_count < 1``)."""


class VariationOperator[G](ABC):
    """Base des opérateurs de variation : déclare l'encodage avec lequel l'opérateur est compatible (D5)."""

    @classmethod
    @abstractmethod
    def encoding_type(cls) -> type[Encoding[G]]:
        """Type d'encodage dont cet opérateur manipule les génomes."""

    @classmethod
    def is_compatible_with(cls, encoding: Encoding) -> bool:
        """Vrai si ``encoding`` est une instance du type d'encodage de cet opérateur."""
        return isinstance(encoding, cls.encoding_type())


@dataclass(frozen=True)
class FocusedChild[G]:
    """Un enfant d'un croisement, avec ce que le moteur doit savoir pour sa recherche locale (étape 10i).

    - ``genome`` : le génome de l'enfant ;
    - ``operator`` : le nom de l'opérateur qui l'a produit (nom de classe), pour les événements ; un mélange de
      croisements (``MixedCrossover``) y met le croisement tiré, pas le sien ;
    - ``focus`` : ``None`` pour la recherche locale habituelle (son voisinage choisit les variables libérées) ; sinon,
      les variables que la recherche locale doit libérer, et dont elle doit changer au moins une
      (``LocalSolver.improve_focused``). Les employés sont numérotés à partir de 1, dans l'ordre de ``genome``.
    """

    genome: G
    operator: str
    focus: Release | None = None


class Crossover[G](VariationOperator[G]):
    """``Recombine`` : produit des enfants à partir de parents."""

    @abstractmethod
    def parent_count(self) -> int:
        """Nombre de parents attendus par ``recombine``."""

    @abstractmethod
    def recombine(self, parents: Sequence[G], rng: random.Random) -> tuple[G, ...]:
        """Enfants de ``parents`` ; les parents ne sont pas modifiés.

        Raises:
            WrongParentCountError: si ``len(parents) != parent_count()``.
        """

    def recombine_focused(self, parents: Sequence[G], rng: random.Random) -> tuple[FocusedChild[G], ...]:
        """Enfants de ``parents``, chacun avec le nom de son opérateur et son éventuel voisinage imposé ; c'est ce que
        le moteur appelle (étape 10i).

        Par défaut : les enfants de ``recombine``, avec le même aléa, sans voisinage imposé. Seuls les croisements qui
        guident la recherche locale de leurs enfants (``ConsensusCrossover``) ou qui en délèguent la production
        (``MixedCrossover``) la redéfinissent.

        Raises:
            WrongParentCountError: si ``len(parents) != parent_count()``.
        """
        operator = type(self).__name__
        return tuple(FocusedChild(genome=genome, operator=operator) for genome in self.recombine(parents, rng))


class Mutation[G](VariationOperator[G]):
    """``Mute`` : modifie un génome."""

    @abstractmethod
    def mutate(self, genome: G, rng: random.Random) -> G:
        """Nouveau génome muté ; ``genome`` n'est pas modifié."""


# ---------------------------------------------------------------------------------------------------------------------
# Opérateurs pour BlockEncoding (à écrire, étape 7b)
# ---------------------------------------------------------------------------------------------------------------------

class UniformGeneCrossover(Crossover[BlockGenome]):
    """Croisement uniforme de gènes entiers : pour chaque employé, chaque enfant reçoit le gène de l'un des
    deux parents. Un quart faisable reste faisable : seule la couverture change.

    Rend deux enfants complémentaires.

    Raises (``recombine``):
        WrongParentCountError: si le nombre de parents n'est pas 2.
        ParentLengthMismatchError: si les parents n'ont pas le même nombre de gènes.
    """

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def parent_count(self) -> int:
        return OperatorDefaults.CROSSOVER_PARENT_COUNT

    def recombine(self, parents: Sequence[BlockGenome], rng: random.Random) -> tuple[BlockGenome, ...]:
        def _create_mask(length: int) -> Generator[tuple[int, Literal[0] | Literal[1]]]:
            """
            Generator function to create a mask to be used to create children

            From *Uniform Crossover in genetic Algorithms* Syswerda 1989
            The generated mask is constituted of 0 and 1,
            where 0 means using its parent, and 1 using the other parent.
            Child 1 uses parent 1, and child 2 uses parent 2.

            Example:
                Parent 1:   1, 0, 1
                Parent 2:   0, 1, 1
                Mask:       1, 1, 0
                Children 1: 0, 1, 1
                Children 2: 1, 1, 1
            """
            zero: Literal[0] = 0
            one: Literal[1] = 1
            for i in range(length):
                yield i, rng.choice([zero, one])

        progenitor_1, progenitor_2 = self._valid_parent(parents)
        mask_length = len(progenitor_1)

        child_1 = list(progenitor_1)
        child_2 = list(progenitor_2)

        for i, mask in _create_mask(mask_length):
            if mask:
                child_1[i] = progenitor_2[i]
                child_2[i] = progenitor_1[i]

        return tuple(child_1), tuple(child_2)

    def _valid_parent(self, parents: Sequence[BlockGenome]) -> tuple[BlockGenome, BlockGenome]:
        """
        Validates the parents: their number and their lengths.
        """
        if not len(parents) == self.parent_count():
            raise WrongParentCountError(OperatorMessages.WRONG_PARENT_COUNT.format(
                operator=type(self).__name__, expected=self.parent_count(), found=len(parents)
            ))

        progenitors = (parents[0], parents[1])

        if not len(progenitors[0]) == len(parents[1]):
            raise ParentLengthMismatchError(OperatorMessages.PARENT_LENGTH_MISMATCH.format(
                operator=type(self).__name__, lengths=[len(parent) for parent in progenitors]
            ))

        return progenitors


class AlignedUniformCrossover(Crossover[BlockGenome]):
    """Croisement uniforme après alignement des employés (étape 10i, limite D3).

    Les employés sont interchangeables : deux horaires qui ne diffèrent que par l'ordre des employés sont le même
    horaire. Le croisement uniforme échange pourtant les gènes par position : si l'employé 1 du premier parent fait
    le quart de l'employé 3 du second, l'échange mélange des quarts sans rapport, et un enfant peut recevoir deux fois
    le même quart et perdre celui qui couvrait d'autres périodes.

    Ce croisement apparie d'abord les employés : l'employé ``i`` du premier parent reçoit l'employé du second parent
    dont la ligne de la grille « employé × période » lui ressemble le plus, par une affectation de coût minimal sur la
    matrice des écarts (algorithme hongrois, ``src/model/distance.py``). Les gènes du second parent sont remis dans
    cet ordre, puis ``UniformGeneCrossover`` fait l'échange.

    Propriétés :
        - chaque enfant prend, pour chaque paire appariée, le quart de l'un des deux parents : il est « entre » ses
          parents, au sens où ``d(enfant, parent 1) + d(enfant, parent 2) = d(parent 1, parent 2)`` (distance de
          ``schedule_distance``) ;
        - deux parents identiques à l'ordre des employés près donnent deux copies du premier parent ;
        - l'aléa est celui de ``UniformGeneCrossover`` : un tirage par gène, rien d'autre. L'appariement est
          déterministe ; à parents déjà alignés, les enfants sont ceux de ``UniformGeneCrossover`` avec le même ``rng``.

    Rend deux enfants complémentaires.

    Raises (``recombine``):
        WrongParentCountError: si le nombre de parents n'est pas 2.
        ParentLengthMismatchError: si les parents n'ont pas le même nombre de gènes.
    """

    def __init__(self, instance: ProblemInstance) -> None:
        self.instance = instance
        self.encoding = BlockEncoding()
        self.uniform = UniformGeneCrossover()

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def parent_count(self) -> int:
        return OperatorDefaults.CROSSOVER_PARENT_COUNT

    def recombine(self, parents: Sequence[BlockGenome], rng: random.Random) -> tuple[BlockGenome, ...]:
        first, second = self._valid_parents(parents)
        return self.uniform.recombine((first, self.aligned(first, second)), rng)

    def matching(self, first: BlockGenome, second: BlockGenome) -> tuple[int, ...]:
        """Pour chaque employé ``i`` de ``first``, l'indice de l'employé de ``second`` qui lui est apparié."""
        first_grid = self.encoding.decode(first).to_grid(self.instance.period_count)
        second_grid = self.encoding.decode(second).to_grid(self.instance.period_count)
        return min_cost_assignment(employee_mismatches(first_grid, second_grid)).columns

    def aligned(self, first: BlockGenome, second: BlockGenome) -> BlockGenome:
        """Les gènes de ``second``, remis dans l'ordre des employés de ``first`` qui leur sont appariés."""
        return tuple(second[column] for column in self.matching(first, second))

    def _valid_parents(self, parents: Sequence[BlockGenome]) -> tuple[BlockGenome, BlockGenome]:
        if len(parents) != self.parent_count():
            raise WrongParentCountError(OperatorMessages.WRONG_PARENT_COUNT.format(
                operator=type(self).__name__, expected=self.parent_count(), found=len(parents)
            ))
        first, second = parents[0], parents[1]
        if len(first) != len(second):
            raise ParentLengthMismatchError(OperatorMessages.PARENT_LENGTH_MISMATCH.format(
                operator=type(self).__name__, lengths=[len(first), len(second)]
            ))
        return first, second


class LinearOrderCrossover(Crossover[BlockGenome]):
    """Croisement LOX (*linear order crossover*, Falkenauer et Bouffouix, 1991), transposé aux employés (étape 10i).

    LOX est fait pour les permutations : un segment du premier parent reste en place, et les autres positions
    reçoivent, de gauche à droite, les éléments du second parent dans l'ordre où ils y apparaissent, en sautant ceux
    du segment. Ici, le génome est vu comme la suite des quarts des employés, et un quart du second parent est
    « déjà présent » s'il est apparié (algorithme hongrois, comme dans ``AlignedUniformCrossover``) à un quart du
    segment.

    Pour deux points de coupe ``c1 < c2`` (segment ``[c1, c2)``, jamais le génome entier) :
        - premier enfant : les quarts ``c1`` à ``c2 - 1`` du premier parent, en place ; les autres positions, de gauche
          à droite, reçoivent les quarts du second parent non appariés au segment, dans l'ordre du second parent ;
        - second enfant : les rôles des parents sont inversés, sur le même segment ; un quart du premier parent est
          sauté s'il est apparié à un quart du segment du second.

    Propriété : l'appariement est une bijection, donc chaque enfant contient, pour chaque paire appariée, exactement
    un des deux quarts. À la position des employés près (sans effet sur l'horaire, D3), c'est le croisement uniforme
    apparié avec pour masque les employés du segment ; seules la loi du masque (un segment contigu dans l'ordre,
    arbitraire, du premier parent) et l'ordre des gènes de l'enfant diffèrent.

    Aléa : un seul tirage, celui du segment, uniforme parmi les segments ``[c1, c2)`` non vides autres que le génome
    entier (qui donnerait une copie). L'appariement est déterministe.

    Raises (``recombine``):
        WrongParentCountError: si le nombre de parents n'est pas 2.
        ParentLengthMismatchError: si les parents n'ont pas le même nombre de gènes.
    """

    def __init__(self, instance: ProblemInstance) -> None:
        self.instance = instance
        self.alignment = AlignedUniformCrossover(instance)

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def parent_count(self) -> int:
        return OperatorDefaults.CROSSOVER_PARENT_COUNT

    def recombine(self, parents: Sequence[BlockGenome], rng: random.Random) -> tuple[BlockGenome, ...]:
        first, second = self._valid_parents(parents)
        matching = self.alignment.matching(first, second)
        inverse = self.inverse_matching(matching)
        start, end = self.draw_segment(len(first), rng)
        return (self.linear_order_child(first, second, matching, start, end),
                self.linear_order_child(second, first, inverse, start, end))

    def _valid_parents(self, parents: Sequence[BlockGenome]) -> tuple[BlockGenome, BlockGenome]:
        if len(parents) != self.parent_count():
            raise WrongParentCountError(OperatorMessages.WRONG_PARENT_COUNT.format(
                operator=type(self).__name__, expected=self.parent_count(), found=len(parents)
            ))
        first, second = parents[0], parents[1]
        if len(first) != len(second):
            raise ParentLengthMismatchError(OperatorMessages.PARENT_LENGTH_MISMATCH.format(
                operator=type(self).__name__, lengths=[len(first), len(second)]
            ))
        return first, second

    @staticmethod
    def inverse_matching(matching: Sequence[int]) -> tuple[int, ...]:
        """Pour chaque employé du second parent, l'indice de l'employé du premier qui lui est apparié."""
        inverse = [0] * len(matching)
        for first_index, second_index in enumerate(matching):
            inverse[second_index] = first_index
        return tuple(inverse)

    @staticmethod
    def segments(length: int) -> list[tuple[int, int]]:
        """Les segments ``[c1, c2)`` non vides d'un génome de ``length`` gènes, sauf le génome entier."""
        return [
            (start, end)
            for start in range(length)
            for end in range(start + 1, length + 1)
            if not (start == 0 and end == length)
        ]

    def draw_segment(self, length: int, rng: random.Random) -> tuple[int, int]:
        """Le segment gardé en place, tiré uniformément par ``rng.choice`` parmi ``segments(length)``."""
        return rng.choice(self.segments(length))

    @staticmethod
    def linear_order_child(kept: BlockGenome, filler: BlockGenome, matching: Sequence[int],
                           start: int, end: int) -> BlockGenome:
        """L'enfant qui garde ``kept[start:end]`` en place et remplit le reste avec ``filler``.

        ``matching[i]`` est l'indice, dans ``filler``, du quart apparié à ``kept[i]``. Les quarts de ``filler``
        appariés au segment sont sautés ; les autres remplissent, dans l'ordre de ``filler``, les positions hors du
        segment, de gauche à droite.
        """
        skipped = {matching[index] for index in range(start, end)}
        remaining = iter(gene for index, gene in enumerate(filler) if index not in skipped)
        return tuple(
            kept[index] if start <= index < end else next(remaining)
            for index in range(len(kept))
        )


class GreedyCoverageCrossover(Crossover[BlockGenome]):
    """Croisement glouton guidé par la couverture (étape 10i).

    Les employés sont interchangeables : le coût ne dépend que du nombre d'employés présents dans chaque cellule
    (période, activité). Les deux parents fournissent donc une réserve de 2E quarts, dont l'enfant en garde E. Le
    croisement les choisit un à un : à chaque étape, il ajoute le quart de la réserve qui rend le coût de l'horaire
    partiel le plus bas. Ce coût est celui de la couverture (``CellCosts.total`` : sous-couverture, surcouverture et
    pénalité « au moins 1 »), plus la pénalité structurelle du quart lui-même s'il en a une.

    Chaque quart de la réserve sert au plus une fois ; deux parents qui ont le même quart le fournissent deux fois. Le
    quart ajouté est tiré au hasard parmi les ``candidate_count`` meilleurs de l'étape, et les égalités sont départagées
    au hasard. Avec ``candidate_count = 1``, c'est le glouton pur.

    Contrairement aux croisements uniformes, un enfant n'est pas forcément « entre » ses parents : il peut prendre
    deux quarts semblables, un de chaque parent. L'ordre de ses employés est celui du choix ; il est sans importance.

    Rend ``OperatorDefaults.GREEDY_CHILD_COUNT`` enfants, construits indépendamment.

    Raises (``__init__``):
        InvalidOperatorParameterError: si ``candidate_count < OperatorDefaults.MIN_GREEDY_CANDIDATE_COUNT``.
    Raises (``recombine``):
        WrongParentCountError: si le nombre de parents n'est pas 2.
        ParentLengthMismatchError: si les parents n'ont pas le même nombre de gènes.
    """

    def __init__(
            self,
            instance: ProblemInstance,
            candidate_count: int = OperatorDefaults.GREEDY_CANDIDATE_COUNT,
    ) -> None:
        if candidate_count < OperatorDefaults.MIN_GREEDY_CANDIDATE_COUNT:
            raise InvalidOperatorParameterError(OperatorMessages.INVALID_CANDIDATE_COUNT.format(
                operator=type(self).__name__, minimum=OperatorDefaults.MIN_GREEDY_CANDIDATE_COUNT,
                value=candidate_count
            ))
        self.instance = instance
        self.candidate_count = candidate_count
        self.encoding = BlockEncoding()
        self.evaluator = CostEvaluator(instance)

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def parent_count(self) -> int:
        return OperatorDefaults.CROSSOVER_PARENT_COUNT

    def recombine(self, parents: Sequence[BlockGenome], rng: random.Random) -> tuple[BlockGenome, ...]:
        first, second = self._valid_parents(parents)
        pool: BlockGenome = first + second
        contributions: list[np.ndarray] = [self.gene_coverage(gene) for gene in pool]
        structural_costs: list[int] = [self.gene_structural_cost(gene) for gene in pool]
        return tuple(
            self.build_child(pool, contributions, structural_costs, len(first), rng)
            for _ in range(OperatorDefaults.GREEDY_CHILD_COUNT)
        )

    def gene_coverage(self, gene: BlockGene) -> np.ndarray:
        """Contribution du quart ``gene`` à la couverture : le tableau ``coverage_totals`` d'un horaire d'un seul
        employé, de forme (period_count, activity_count)."""
        horaire = Horaire(employees=(self.encoding.decode_gene(gene),))
        return self.evaluator.coverage_totals(horaire)

    def gene_structural_cost(self, gene: BlockGene) -> int:
        """Pénalité structurelle du quart ``gene`` seul : nombre de ses violations fois leur poids."""
        violations = self.evaluator.feasibility_checker.employee_violations(
            ModelIndexing.FIRST_INDEX, self.encoding.decode_gene(gene)
        )
        return len(violations) * self.evaluator.weights.structural_violation

    def partial_cost(self, coverage: np.ndarray) -> int:
        """Coût de couverture d'un horaire partiel dont la couverture est ``coverage``, pénalités de couverture
        comprises."""
        return int(self.evaluator.cell_costs_from(coverage).total.sum())

    def build_child(
            self,
            pool: BlockGenome,
            contributions: Sequence[np.ndarray],
            structural_costs: Sequence[int],
            gene_count: int,
            rng: random.Random,
    ) -> BlockGenome:
        """Un enfant de ``gene_count`` quarts choisis un à un dans ``pool`` (voir la classe)."""
        coverage = np.zeros((self.instance.period_count, self.instance.activity_count), dtype=int)
        remaining: list[int] = list(range(len(pool)))
        child: list[BlockGene] = []
        for _ in range(gene_count):
            chosen: int = self.choose(remaining, coverage, contributions, structural_costs, rng)
            remaining.remove(chosen)
            coverage = coverage + contributions[chosen]
            child.append(pool[chosen])
        return tuple(child)

    def choose(
            self,
            remaining: Sequence[int],
            coverage: np.ndarray,
            contributions: Sequence[np.ndarray],
            structural_costs: Sequence[int],
            rng: random.Random,
    ) -> int:
        """Indice du quart ajouté : tiré parmi les ``candidate_count`` quarts de ``remaining`` qui rendent le coût de
        l'horaire partiel le plus bas. Le mélange préalable départage les égalités au hasard (le tri est stable)."""
        candidates: list[int] = list(remaining)
        rng.shuffle(candidates)
        candidates.sort(key=lambda index: self.partial_cost(coverage + contributions[index]) + structural_costs[index])
        return rng.choice(candidates[:self.candidate_count])

    def _valid_parents(self, parents: Sequence[BlockGenome]) -> tuple[BlockGenome, BlockGenome]:
        if len(parents) != self.parent_count():
            raise WrongParentCountError(OperatorMessages.WRONG_PARENT_COUNT.format(
                operator=type(self).__name__, expected=self.parent_count(), found=len(parents)
            ))
        first, second = parents[0], parents[1]
        if len(first) != len(second):
            raise ParentLengthMismatchError(OperatorMessages.PARENT_LENGTH_MISMATCH.format(
                operator=type(self).__name__, lengths=[len(first), len(second)]
            ))
        return first, second


class TemporalCutCrossover(Crossover[BlockGenome]):
    """Croisement temporel : une ou deux coupes dans le temps, communes à tout l'horaire (étape 10i).

    Les employés du second parent sont d'abord appariés à ceux du premier, comme dans ``AlignedUniformCrossover`` :
    couper le quart d'un employé n'a de sens qu'entre deux quarts semblables. Puis ``cut_count`` périodes de coupe
    sont tirées dans la plage utile ; elles partagent la journée en segments qui viennent tour à tour du premier et
    du second parent :
        - une coupe ``t`` : avant ``t``, le premier parent ; à partir de ``t``, le second ;
        - deux coupes ``t1 < t2`` : avant ``t1``, le premier parent ; de ``t1`` à ``t2``, le second ; à partir de
          ``t2``, de nouveau le premier (croisement à deux points). Le milieu de la journée change de parent, le
          début et la fin restent.
    Le second enfant fait l'inverse : il commence par le second parent.

    Règle de coupe d'un quart (jalons dans l'ordre : début, pause 1, dîner, pause 2, fin) : on parcourt les jalons
    en commençant par le parent du premier segment. Tant que le jalon du parent courant tombe avant la fin de son
    segment, on le garde ; sinon, on passe au segment suivant et à son parent, et on refait le test. Les jalons de
    chaque parent forment donc des tranches consécutives. L'activité de chaque bloc vient du parent qui a fourni le
    jalon où le bloc commence. Avec une coupe, c'est la règle « chaque jalon vient du parent d'avant s'il tombe avant
    ``t`` » ; un quart qui finit avant la première coupe est copié du premier parent.

    Sur les périodes loin des coupes, la couverture de l'enfant est celle d'un parent. Près d'une coupe, les deux
    morceaux d'un quart peuvent ne pas se raccorder (bloc trop court, jalons dans le désordre) : l'enfant est alors
    structurellement infaisable (D6), et la recherche locale répare. Les quarts cassés sont tous libérés (D11) : la
    recherche locale reçoit un grand sous-problème autour des coupes (``bench4_croisement_temporel.md``). Deux coupes
    font deux jonctions, donc en principe plus de quarts cassés.

    Raccord propre (``junction = "clean"``, étape 10i) : un quart dont le raccord libre est structurellement infaisable
    prend le découpage faisable le plus proche. Un découpage dit, pour chaque jalon, de quel segment il vient ; les
    segments se suivent dans l'ordre des jalons. Parmi les découpages dont le quart est faisable, on garde celui qui
    change de parent le moins de jalons par rapport au raccord libre (à égalité, le premier dans l'ordre
    lexicographique des segments). Le quart entier d'un parent est un découpage : si les parents sont faisables, il
    en existe toujours un. Si aucun ne l'est (parents infaisables), le raccord libre est gardé. Un raccord libre
    faisable n'est jamais changé ; le raccord propre ne consomme pas d'aléa de plus.

    Sans appariement (``align = False``, témoin, étape 10i) : l'employé ``i`` d'un enfant prend le début du quart de
    l'employé ``i`` d'un parent et la fin de celui de l'employé ``i`` de l'autre, dans l'ordre où les génomes les
    rangent. Les employés étant interchangeables (D3), ces deux quarts n'ont en général rien de commun : on mesure
    ainsi ce que l'appariement apporte au croisement temporel. Les coupes sont tirées de la même façon.

    Rend deux enfants. L'appariement est déterministe ; le seul aléa est le tirage des coupes (un tirage pour une
    coupe, ``rng.sample`` pour deux coupes distinctes).

    Raises (``__init__``):
        InvalidOperatorParameterError: si ``cut_count`` n'est pas 1 ou 2, si ``junction`` est inconnu, ou si
            ``align`` n'est pas un booléen.
    Raises (``recombine``):
        WrongParentCountError: si le nombre de parents n'est pas 2.
        ParentLengthMismatchError: si les parents n'ont pas le même nombre de gènes.
    """

    def __init__(
            self,
            instance: ProblemInstance,
            cut_count: int = OperatorDefaults.CUT_COUNT,
            junction: str = JunctionModes.FREE,
            align: bool = OperatorDefaults.TEMPORAL_ALIGN,
    ) -> None:
        if not OperatorDefaults.MIN_CUT_COUNT <= cut_count <= OperatorDefaults.MAX_CUT_COUNT:
            raise InvalidOperatorParameterError(OperatorMessages.INVALID_CUT_COUNT.format(
                operator=type(self).__name__, minimum=OperatorDefaults.MIN_CUT_COUNT,
                maximum=OperatorDefaults.MAX_CUT_COUNT, value=cut_count
            ))
        if junction not in JunctionModes.ALL:
            raise InvalidOperatorParameterError(OperatorMessages.INVALID_JUNCTION.format(
                operator=type(self).__name__, known=", ".join(JunctionModes.ALL), value=junction
            ))
        if not isinstance(align, bool):
            raise InvalidOperatorParameterError(OperatorMessages.INVALID_ALIGN.format(
                operator=type(self).__name__, value=align
            ))
        self.instance = instance
        self.cut_count = cut_count
        self.junction = junction
        self.align = align
        self.encoding = BlockEncoding()
        self.alignment = AlignedUniformCrossover(instance)
        self.checker = FeasibilityChecker(instance)

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def parent_count(self) -> int:
        return OperatorDefaults.CROSSOVER_PARENT_COUNT

    def recombine(self, parents: Sequence[BlockGenome], rng: random.Random) -> tuple[BlockGenome, ...]:
        first, second = self._valid_parents(parents)
        if self.align:
            second = self.alignment.aligned(first, second)
        cuts = self.draw_cuts(rng)
        return self.cut_genomes(first, second, *cuts), self.cut_genomes(second, first, *cuts)

    def draw_cut(self, rng: random.Random) -> int:
        """Une période de coupe : la première période du segment suivant."""
        return rng.randint(self.instance.first_useful_period + OperatorDefaults.CUT_MARGIN,
                           self.instance.last_useful_period)

    def draw_cuts(self, rng: random.Random) -> tuple[int, ...]:
        """Les ``cut_count`` périodes de coupe, distinctes et croissantes. Une coupe : ``draw_cut`` (même tirage
        qu'avant l'ajout des deux coupes, pour que les séries passées restent reproductibles)."""
        if self.cut_count == OperatorDefaults.MIN_CUT_COUNT:
            return (self.draw_cut(rng),)
        periods = range(self.instance.first_useful_period + OperatorDefaults.CUT_MARGIN,
                        self.instance.last_useful_period + 1)
        return tuple(sorted(rng.sample(periods, self.cut_count)))

    def cut_genomes(self, before: BlockGenome, after: BlockGenome, *cuts: int) -> BlockGenome:
        """Génome dont chaque quart est coupé aux périodes ``cuts`` : le premier segment vient de ``before``, puis
        les segments alternent (gènes de même rang)."""
        return tuple(
            self.encoding.encode_shift(self.cut_shift(
                self.encoding.decode_gene(gene_before), self.encoding.decode_gene(gene_after), *cuts
            ))
            for gene_before, gene_after in zip(before, after)
        )

    def cut_shift(self, before: HoraireEmploye, after: HoraireEmploye, *cuts: int) -> HoraireEmploye:
        """Quart coupé aux périodes ``cuts`` (croissantes) : segments alternés, en commençant par ``before``. Avec le
        raccord propre, un raccord libre infaisable est remplacé par le découpage faisable le plus proche."""
        free_segments = self.free_segments(before, after, *cuts)
        free_shift = self.shift_from_segments(before, after, free_segments)
        if self.junction == JunctionModes.FREE or self.is_feasible_shift(free_shift):
            return free_shift
        clean_shift = self.closest_feasible_shift(before, after, free_segments, len(cuts))
        return free_shift if clean_shift is None else clean_shift

    def free_segments(self, before: HoraireEmploye, after: HoraireEmploye, *cuts: int) -> tuple[int, ...]:
        """Raccord libre : pour chaque jalon, le numéro de son segment (0 pour le premier)."""
        milestones_by_source = (self.milestones_of(before), self.milestones_of(after))
        segment = 0
        segments: list[int] = []
        for position in range(len(milestones_by_source[0])):
            # Passer aux segments suivants tant que le jalon du parent courant tombe après la fin de son segment.
            while segment < len(cuts) and milestones_by_source[segment % len(milestones_by_source)][position] >= cuts[segment]:
                segment += 1
            segments.append(segment)
        return tuple(segments)

    def closest_feasible_shift(
            self, before: HoraireEmploye, after: HoraireEmploye, free_segments: tuple[int, ...], cut_count: int
    ) -> HoraireEmploye | None:
        """Le quart faisable du découpage le plus proche de ``free_segments`` (moins de jalons changés de parent ;
        à égalité, le premier dans l'ordre lexicographique), ou ``None`` si aucun découpage n'est faisable."""
        source_count = OperatorDefaults.CROSSOVER_PARENT_COUNT
        best_shift: HoraireEmploye | None = None
        best_changes: int | None = None
        # Découpages : suites croissantes de numéros de segment, une par jalon, ordre lexicographique.
        for segments in itertools.combinations_with_replacement(range(cut_count + 1), len(free_segments)):
            changes = sum(segment % source_count != free % source_count
                          for segment, free in zip(segments, free_segments))
            if best_changes is not None and changes >= best_changes:
                continue
            candidate = self.shift_from_segments(before, after, segments)
            if self.is_feasible_shift(candidate):
                best_shift, best_changes = candidate, changes
        return best_shift

    def shift_from_segments(
            self, before: HoraireEmploye, after: HoraireEmploye, segments: Sequence[int]
    ) -> HoraireEmploye:
        """Quart dont chaque jalon vient du parent de son segment (pairs : ``before``, impairs : ``after``) ; le bloc i
        prend l'activité du parent qui fournit le jalon i (début, pause 1, dîner, pause 2)."""
        sources = (before, after)
        milestones_by_source = (self.milestones_of(before), self.milestones_of(after))
        chosen_sources = [segment % len(sources) for segment in segments]
        start, break1, lunch, break2, end = (
            milestones_by_source[source][position] for position, source in enumerate(chosen_sources)
        )
        activities = tuple(
            sources[source].activities[block] for block, source in enumerate(chosen_sources[:len(before.activities)])
        )
        return HoraireEmploye(start=start, break1=break1, lunch=lunch, break2=break2, end=end, activities=activities)

    def is_feasible_shift(self, shift: HoraireEmploye) -> bool:
        """Vrai si ``shift`` ne viole aucune règle structurelle d'un quart."""
        return not self.checker.employee_violations(ModelIndexing.FIRST_INDEX, shift)

    @staticmethod
    def milestones_of(shift: HoraireEmploye) -> tuple[int, ...]:
        """Les cinq jalons de ``shift`` : début, pause 1, dîner, pause 2, fin."""
        return shift.start, shift.break1, shift.lunch, shift.break2, shift.end

    def _valid_parents(self, parents: Sequence[BlockGenome]) -> tuple[BlockGenome, BlockGenome]:
        if len(parents) != self.parent_count():
            raise WrongParentCountError(OperatorMessages.WRONG_PARENT_COUNT.format(
                operator=type(self).__name__, expected=self.parent_count(), found=len(parents)
            ))
        first, second = parents[0], parents[1]
        if len(first) != len(second):
            raise ParentLengthMismatchError(OperatorMessages.PARENT_LENGTH_MISMATCH.format(
                operator=type(self).__name__, lengths=[len(first), len(second)]
            ))
        return first, second


class LinearInterpolationCrossover(Crossover[BlockGenome]):
    """Croisement par interpolation linéaire des jalons (étape 10i ; design de l'étape 7c, idée de Pascal).

    Les employés du second parent sont d'abord appariés à ceux du premier, comme dans ``AlignedUniformCrossover`` :
    interpoler un quart du matin avec un quart du soir donnerait un quart de midi qu'aucun parent ne voulait.

    Un poids ``d`` est tiré dans ``[0, max_weight]``, commun à tous les employés. Pour chaque paire appariée, chaque
    jalon (début, pause 1, dîner, pause 2, fin) du premier enfant vaut ``j1 + d·(j2 − j1)``, arrondi par
    ``floor(x + 1/2)`` ; le second enfant utilise le poids ``1 − d``. Les durées se déduisent des jalons. Les
    activités ne s'interpolent pas numériquement : l'interpolation est probabiliste. Chaque bloc prend l'activité du
    second parent avec une probabilité égale au poids de ce parent (``d`` pour le premier enfant, ``1 − d`` pour le
    second), sinon celle du premier parent ; un tirage par bloc.

    Garantie : les règles d'un quart sont des inégalités linéaires à bornes entières (écarts minimaux entre jalons,
    amplitude, fenêtres). Si deux quarts les respectent, leur interpolation réelle aussi ; et l'arrondi
    ``floor(x + 1/2)`` est croissant et commute avec l'ajout d'un entier, donc il préserve ces inégalités. Deux parents
    structurellement faisables donnent deux enfants structurellement faisables. ``round()`` arrondit au pair et
    casserait cette garantie.

    ``max_weight`` règle la distance : petit, les enfants restent près de leurs parents ; 0,5, ils peuvent aller
    jusqu'au mi-chemin.

    Rend deux enfants. L'appariement est déterministe. Aléa, dans l'ordre : le tirage de ``d``, puis un tirage par bloc
    d'activité du premier enfant, puis du second.

    Raises (``__init__``):
        InvalidOperatorParameterError: si ``max_weight`` n'est pas dans ``]0, 0,5]``.
    Raises (``recombine``):
        WrongParentCountError: si le nombre de parents n'est pas 2.
        ParentLengthMismatchError: si les parents n'ont pas le même nombre de gènes.
    """

    def __init__(
            self,
            instance: ProblemInstance,
            max_weight: float = OperatorDefaults.INTERPOLATION_MAX_WEIGHT,
    ) -> None:
        if not OperatorDefaults.MIN_INTERPOLATION_WEIGHT < max_weight <= OperatorDefaults.MAX_INTERPOLATION_WEIGHT:
            raise InvalidOperatorParameterError(OperatorMessages.INVALID_MAX_WEIGHT.format(
                operator=type(self).__name__, minimum=OperatorDefaults.MIN_INTERPOLATION_WEIGHT,
                maximum=OperatorDefaults.MAX_INTERPOLATION_WEIGHT, value=max_weight
            ))
        self.instance = instance
        self.max_weight = max_weight
        self.encoding = BlockEncoding()
        self.alignment = AlignedUniformCrossover(instance)

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def parent_count(self) -> int:
        return OperatorDefaults.CROSSOVER_PARENT_COUNT

    def recombine(self, parents: Sequence[BlockGenome], rng: random.Random) -> tuple[BlockGenome, ...]:
        first, second = self._valid_parents(parents)
        second = self.alignment.aligned(first, second)
        weight = self.draw_weight(rng)
        first_child = self.interpolate_genomes(first, second, weight, rng)
        second_child = self.interpolate_genomes(first, second, 1 - weight, rng)
        return first_child, second_child

    def draw_weight(self, rng: random.Random) -> float:
        """Poids ``d`` du second parent pour le premier enfant, tiré uniformément dans ``[0, max_weight]``."""
        return rng.uniform(OperatorDefaults.MIN_INTERPOLATION_WEIGHT, self.max_weight)

    def interpolate_genomes(
            self, first: BlockGenome, second: BlockGenome, weight: float, rng: random.Random
    ) -> BlockGenome:
        """Génome dont chaque quart interpole ceux de même rang de ``first`` et ``second`` avec le poids ``weight``
        de ``second`` (gènes dans l'ordre, un tirage par bloc d'activité)."""
        return tuple(
            self.encoding.encode_shift(self.interpolate_shift(
                self.encoding.decode_gene(gene_first), self.encoding.decode_gene(gene_second), weight, rng
            ))
            for gene_first, gene_second in zip(first, second)
        )

    def interpolate_shift(
            self, first: HoraireEmploye, second: HoraireEmploye, weight: float, rng: random.Random
    ) -> HoraireEmploye:
        """Quart dont chaque jalon vaut ``floor(j1 + weight·(j2 − j1) + 1/2)`` et dont chaque bloc prend l'activité
        de ``second`` avec la probabilité ``weight``, sinon celle de ``first``."""
        milestones_first = (first.start, first.break1, first.lunch, first.break2, first.end)
        milestones_second = (second.start, second.break1, second.lunch, second.break2, second.end)
        start, break1, lunch, break2, end = (
            self.rounded(milestone_first + weight * (milestone_second - milestone_first))
            for milestone_first, milestone_second in zip(milestones_first, milestones_second)
        )
        activities = tuple(self.interpolated_activity(activity_first, activity_second, weight, rng)
                           for activity_first, activity_second in zip(first.activities, second.activities))
        return HoraireEmploye(start=start, break1=break1, lunch=lunch, break2=break2, end=end, activities=activities)

    @staticmethod
    def interpolated_activity(activity_first: int, activity_second: int, weight: float, rng: random.Random) -> int:
        """Interpolation probabiliste d'une activité : celle du second parent avec la probabilité ``weight``."""
        return activity_second if rng.random() < weight else activity_first

    @staticmethod
    def rounded(value: float) -> int:
        """``floor(value + 1/2)`` : arrondi croissant, qui commute avec l'ajout d'un entier."""
        return math.floor(value + OperatorDefaults.ROUNDING_OFFSET)

    def _valid_parents(self, parents: Sequence[BlockGenome]) -> tuple[BlockGenome, BlockGenome]:
        if len(parents) != self.parent_count():
            raise WrongParentCountError(OperatorMessages.WRONG_PARENT_COUNT.format(
                operator=type(self).__name__, expected=self.parent_count(), found=len(parents)
            ))
        first, second = parents[0], parents[1]
        if len(first) != len(second):
            raise ParentLengthMismatchError(OperatorMessages.PARENT_LENGTH_MISMATCH.format(
                operator=type(self).__name__, lengths=[len(first), len(second)]
            ))
        return first, second


class ShiftStartMutation(Mutation[BlockGenome]):
    """Décale le quart entier d'un employé tiré au hasard, en gardant le quart dans la plage utile de l'instance."""

    def __init__(self, instance: ProblemInstance) -> None:
        self.instance = instance

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def mutate(self, genome: BlockGenome, rng: random.Random) -> BlockGenome:
        if len(genome) == 0:
            raise EmptyGenomeError(OperatorMessages.EMPTY_GENOME.format(operator=type(self).__name__))
        return self._mutate_by(
            index=rng.randrange(len(genome)),
            amount=rng.choice(OperatorDefaults.SHIFT_DIRECTIONS)
                   * rng.randint(OperatorDefaults.MIN_SHIFT_AMPLITUDE, OperatorDefaults.MAX_SHIFT_AMPLITUDE),
            genome=genome
        )

    def _mutate_by(self, index: int, amount: int, genome: BlockGenome) -> BlockGenome:
        mutated = list(genome)
        start = self._clamp(mutated[index], amount)
        mutated[index] = BlockGene(start, mutated[index].blocks)
        return tuple(mutated)

    def _clamp(self, gene: BlockGene, value: int):
        windows = self.instance.windows
        debut_min = windows.start.earliest

        longueur = sum(block.duration for block in gene.blocks)
        longueur += (ShiftStructure.BREAK_DURATION + ShiftStructure.BREAK_DURATION
                + ShiftStructure.LUNCH_DURATION - ShiftStructure.INCLUSIVE_BOUNDS_CORRECTION)
        debut_maximal = min(windows.start.latest, windows.end.latest - longueur)

        nouveau_debut = gene.start + value
        if debut_min > nouveau_debut: return debut_min
        if debut_maximal < nouveau_debut: return debut_maximal
        return nouveau_debut



class BlockBoundaryMutation(Mutation[BlockGenome]):
    """Déplace la frontière entre deux blocs voisins d'un employé tiré au hasard : une durée augmente, l'autre
    diminue d'autant. Σd est conservée ; chaque durée reste au moins ``ShiftStructure.MIN_ACTIVITY_DURATION``.
    """

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def mutate(self, genome: BlockGenome, rng: random.Random) -> BlockGenome:
        def validate(genes):
            if len(genes) == 0:
                raise EmptyGenomeError(OperatorMessages.EMPTY_GENOME.format(operator=type(self).__name__))

        min_transfer, max_transfer = self.get_transfer_bounds(genome)
        transfer = rng.randint(min_transfer, max_transfer)
        genes_to_try = [x for x in range(len(genome))]
        validate(genes_to_try)
        mutated = list(genome)

        while True:
            if not genes_to_try:
                return genome
            index = rng.randrange(len(genes_to_try))
            try:
                gene_index = genes_to_try[index]
                mutated_gene = mutated[gene_index]
                first_index, second_index = self._get_2_valid_block_to_mutate(mutated_gene, transfer, rng)

                blocks = list(mutated_gene.blocks)
                old_first = blocks[first_index]
                old_second = blocks[second_index]

                new_first = ActivityBlock(old_first.activity, old_first.duration + transfer)
                new_second = ActivityBlock(old_second.activity, old_second.duration - transfer)

                blocks[first_index] = new_first
                blocks[second_index] = new_second

                mutated[gene_index] = BlockGene(mutated_gene.start, tuple(blocks))
                break
            except GeneCannotMutateBoundaryError:
                del genes_to_try[index]

        return tuple(mutated)

    def get_transfer_bounds(self, genome: BlockGenome) -> tuple[int, int]:
        """Bornes (incluses) du nombre de périodes que ``mutate`` peut déplacer d'un bloc à l'autre dans ``genome``.

        Politique actuelle : bornes fixes, ``OperatorDefaults.MIN_BOUNDARY_TRANSFER`` et
        ``OperatorDefaults.MAX_BOUNDARY_TRANSFER``, quel que soit le génome. Le paramètre ``genome`` prépare une
        politique calculée à partir des durées des blocs (voir docs/archive/TODO.md, 7b).
        """
        return OperatorDefaults.MIN_BOUNDARY_TRANSFER, OperatorDefaults.MAX_BOUNDARY_TRANSFER

    def _get_2_valid_block_to_mutate(self, gene: BlockGene, add: int, rng: random.Random):
        minimum_duration = ShiftStructure.MIN_ACTIVITY_DURATION + add
        blocks = gene.blocks

        valid_pairs = []
        for i in range(len(blocks) - 1):
            if blocks[i].duration >= minimum_duration:
                valid_pairs.append((i + 1, i))
            if blocks[i + 1].duration >= minimum_duration:
                valid_pairs.append((i, i + 1))

        if not valid_pairs:
            raise GeneCannotMutateBoundaryError(OperatorMessages.GENE_CANNOT_GIVE.format(
                transfer=add, minimum=ShiftStructure.MIN_ACTIVITY_DURATION
            ))

        return rng.choice(valid_pairs)


class ActivityMutation(Mutation[BlockGenome]):
    """Change l'activité d'un bloc tiré au hasard, pour une autre activité de 1..``instance.activity_count``.

    Cas limite : une instance à une seule activité (bench_1) n'offre aucune autre activité ; le génome est
    alors rendu inchangé.

    Raises (``mutate``):
        EmptyGenomeError: si le génome ne contient aucun gène.
    """

    def __init__(self, instance: ProblemInstance) -> None:
        self.instance = instance

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def mutate(self, genome: BlockGenome, rng: random.Random) -> BlockGenome:
        if len(genome) == 0:
            raise EmptyGenomeError(OperatorMessages.EMPTY_GENOME.format(operator=type(self).__name__))

        mutated = list(genome)
        max_activity = self.instance.activity_count

        if max_activity < OperatorDefaults.MIN_ACTIVITY_COUNT_TO_MUTATE:
            return tuple(mutated)

        gene_index = rng.randrange(len(mutated))
        old_gene = mutated[gene_index]

        blocks = list(old_gene.blocks)

        block_index = rng.randrange(len(blocks))
        old_block = blocks[block_index]

        all_activities = range(ModelIndexing.FIRST_INDEX, max_activity + ModelIndexing.FIRST_INDEX)
        new_activities = [x for x in all_activities if not x == old_block.activity]
        new_activity = rng.choice(new_activities)

        blocks[block_index] = ActivityBlock(new_activity, old_block.duration)

        mutated[gene_index] = BlockGene(old_gene.start, tuple(blocks))

        return tuple(mutated)


# ---------------------------------------------------------------------------------------------------------------------
# Opérateurs témoins pour BlockEncoding (étape 10d)
# ---------------------------------------------------------------------------------------------------------------------

class RandomGenomeCrossover(Crossover[BlockGenome]):
    """Croisement témoin (étape 10d) : ignore les gènes de ses parents et rend deux génomes tirés au hasard.

    Les génomes suivent exactement la loi de l'initialisation : ce sont ceux que rendrait
    ``RandomBlockInitializer.random_genome`` avec le même ``rng``. Garde le nombre de parents et d'enfants de
    ``UniformGeneCrossover`` (2 → 2) : le remplacer ne change ni la sélection des parents ni le nombre d'appels au
    solveur par génération.

    Contrat de ``recombine`` :
        - vérifie seulement le nombre de parents, sans lire leurs gènes ;
        - premier enfant : ``random_genome(rng)`` ; deuxième : le tirage ``random_genome(rng)`` suivant ;
        - ne consomme rien d'autre dans ``rng`` : la recherche locale qui suit, dans la même tâche, voit le même état
          du générateur qu'après deux appels à ``random_genome``.

    Raises (``recombine``):
        WrongParentCountError: si le nombre de parents n'est pas 2.
    """

    def __init__(self, instance: ProblemInstance) -> None:
        self.instance = instance
        # Composition : le tirage est celui de l'initialiseur, sans LocalSolver (le moteur s'en charge ensuite).
        self.generator = RandomBlockInitializer(instance, BlockEncoding())

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def parent_count(self) -> int:
        return OperatorDefaults.CROSSOVER_PARENT_COUNT

    def recombine(self, parents: Sequence[BlockGenome], rng: random.Random) -> tuple[BlockGenome, ...]:
        # Seul le nombre de parents compte : leurs gènes ne sont jamais lus.
        if len(parents) != self.parent_count():
            raise WrongParentCountError(OperatorMessages.WRONG_PARENT_COUNT.format(
                operator=type(self).__name__, expected=self.parent_count(), found=len(parents)
            ))
        children = []
        for _ in range(OperatorDefaults.RANDOM_CROSSOVER_CHILD_COUNT):
            children.append(self.generator.random_genome(rng))
        return tuple(children)


class GuidedCutCrossover(TemporalCutCrossover):
    """Croisement temporel à coupe guidée par le coût (étape 10i).

    Même croisement que ``TemporalCutCrossover`` à une coupe et raccord libre, mais la coupe n'est plus tirée
    uniformément. Pour l'enfant qui prend le début de ``A`` et la fin de ``B``, la coupe ``t`` a pour score :

        score(t) = somme des coûts de A aux périodes p < t  +  somme des coûts de B aux périodes p ≥ t

    où le coût d'une période est ``CostEvaluator.period_costs`` (coût de couverture plus pénalités de couverture).
    C'est une estimation du coût de couverture de l'enfant : loin de la coupe, sa couverture est celle d'un parent.
    La coupe est tirée uniformément parmi les ``candidate_count`` coupes au plus petit score, et toutes celles qui
    sont à égalité avec la dernière retenue : départager les égalités par la période pousserait la coupe vers un bord
    de la journée, donc vers des enfants proches d'un parent. Les parents réparés coûtent peu, et beaucoup de coupes
    ont le même score. L'enfant prend donc le meilleur début et la meilleure fin des deux parents, tout en
    gardant une jonction localisée, que la recherche locale répare (``bench4_croisement_temporel.md``). Le guidage
    choisit où l'on coupe, pas combien on casse : le raccord reste libre (le raccord propre perdait,
    ``croisement_raccord_propre.md``).

    Chaque enfant a sa propre coupe : le second enfant (début de ``B``, fin de ``A``) a son propre score. Avec une
    coupe commune, le second enfant serait le pire des deux.

    Limite connue : si un parent est meilleur que l'autre sur toute la journée, les meilleures coupes sont aux
    bords, et les enfants sont proches de ce parent. ``candidate_count`` règle ce risque : plus il est grand, plus le
    tirage se rapproche du tirage uniforme.

    Rend deux enfants. Aléa : un tirage par enfant (``rng.choice``), le premier enfant d'abord.

    Raises (``__init__``):
        InvalidOperatorParameterError: si ``candidate_count < 1``, ou si ``align`` n'est pas un booléen.
    Raises (``recombine``):
        WrongParentCountError: si le nombre de parents n'est pas 2.
        ParentLengthMismatchError: si les parents n'ont pas le même nombre de gènes.
    """

    def __init__(
            self,
            instance: ProblemInstance,
            candidate_count: int = OperatorDefaults.GUIDED_CUT_CANDIDATE_COUNT,
            align: bool = OperatorDefaults.TEMPORAL_ALIGN,
    ) -> None:
        if candidate_count < OperatorDefaults.MIN_GUIDED_CUT_CANDIDATE_COUNT:
            raise InvalidOperatorParameterError(OperatorMessages.INVALID_CANDIDATE_COUNT.format(
                operator=type(self).__name__, minimum=OperatorDefaults.MIN_GUIDED_CUT_CANDIDATE_COUNT,
                value=candidate_count
            ))
        super().__init__(instance, align=align)
        self.candidate_count = candidate_count
        self.evaluator = CostEvaluator(instance)

    def recombine(self, parents: Sequence[BlockGenome], rng: random.Random) -> tuple[BlockGenome, ...]:
        first, second = self._valid_parents(parents)
        if self.align:
            second = self.alignment.aligned(first, second)
        first_costs = self.period_costs(first)
        second_costs = self.period_costs(second)
        first_cut = self.draw_guided_cut(first_costs, second_costs, rng)
        second_cut = self.draw_guided_cut(second_costs, first_costs, rng)
        return self.cut_genomes(first, second, first_cut), self.cut_genomes(second, first, second_cut)

    def period_costs(self, genome: BlockGenome) -> np.ndarray:
        """Coût de chaque période de l'horaire de ``genome`` (la période p à l'indice ``p - 1``)."""
        return self.evaluator.period_costs(self.encoding.decode(genome))

    def candidate_cuts(self) -> range:
        """Les coupes possibles, les mêmes que celles de ``draw_cut``."""
        return range(self.instance.first_useful_period + OperatorDefaults.CUT_MARGIN,
                     self.instance.last_useful_period + 1)

    def cut_scores(self, before_costs: np.ndarray, after_costs: np.ndarray) -> dict[int, int]:
        """Score de chaque coupe ``t`` : coûts de ``before`` aux périodes p < t plus coûts de ``after`` aux périodes
        p ≥ t (tableaux de ``period_costs``)."""
        scores: dict[int, int] = {}
        for cut in self.candidate_cuts():
            # La période p est à l'indice p - 1 : les périodes p < t sont les indices 0 à t - 2.
            boundary = cut - ModelIndexing.FIRST_INDEX
            scores[cut] = int(before_costs[:boundary].sum() + after_costs[boundary:].sum())
        return scores

    def best_cuts(self, before_costs: np.ndarray, after_costs: np.ndarray) -> list[int]:
        """Les coupes dont le score ne dépasse pas celui de la ``candidate_count``-ième meilleure, dans l'ordre des
        périodes. Il y en a au moins ``candidate_count`` (ou toutes, s'il y a moins de coupes), plus en cas
        d'égalité."""
        scores = self.cut_scores(before_costs, after_costs)
        ranked_scores = sorted(scores.values())
        threshold = ranked_scores[min(self.candidate_count, len(ranked_scores)) - 1]
        return [cut for cut, score in scores.items() if score <= threshold]

    def draw_guided_cut(self, before_costs: np.ndarray, after_costs: np.ndarray, rng: random.Random) -> int:
        """La coupe d'un enfant, tirée uniformément parmi ``best_cuts``."""
        return rng.choice(self.best_cuts(before_costs, after_costs))


class OnePointBlockCrossover(Crossover[BlockGenome]):
    """Croisement en un point classique sur le génome vu comme une suite de blocs (demande de Pascal, étape 10i).

    Le génome de E employés est lu comme une suite de 5E positions, employé après employé :
    ``t1, b11, b12, b13, b14, t2, b21, …`` (le début du quart, puis ses quatre blocs d'activité, chacun avec son
    activité et sa durée). Une coupe ``k`` est tirée uniformément dans ``[1, 5E - 1]`` : le premier enfant prend les
    ``k`` premières positions du premier parent et les suivantes du second ; le second enfant fait l'inverse.

    Les employés avant le gène coupé viennent en entier du premier parent, ceux d'après en entier du second : c'est
    ``uniform_gene`` avec un masque « préfixe des employés ». Le gène coupé est hybride : début et premiers blocs
    d'un parent, blocs suivants de l'autre. Les durées étant relatives au début, les blocs du second parent sont
    décalés dans le temps, et le quart hybride peut être structurellement infaisable (la recherche locale le libère,
    D11). Une coupe juste après un début donne le quart du second parent translaté au début de celui du premier ; une
    coupe entre deux gènes ne casse aucun quart.

    Aucun appariement des employés : c'est la version de manuel. C'est le croisement en un point d'une linéarisation
    « employé d'abord » de l'horaire ; le croisement temporel (``TemporalCutCrossover``) est celui d'une linéarisation
    « temps d'abord ». Comparer les deux isole l'ordre des gènes.

    Rend deux enfants. Aléa : un seul tirage (la coupe).

    Raises (``recombine``):
        WrongParentCountError: si le nombre de parents n'est pas 2.
        ParentLengthMismatchError: si les parents n'ont pas le même nombre de gènes.
    """

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def parent_count(self) -> int:
        return OperatorDefaults.CROSSOVER_PARENT_COUNT

    def recombine(self, parents: Sequence[BlockGenome], rng: random.Random) -> tuple[BlockGenome, ...]:
        first, second = self._valid_parents(parents)
        cut = self.draw_cut(len(first), rng)
        first_positions, second_positions = self.positions(first), self.positions(second)
        first_child = self.genome_from_positions(first_positions[:cut] + second_positions[cut:])
        second_child = self.genome_from_positions(second_positions[:cut] + first_positions[cut:])
        return first_child, second_child

    @staticmethod
    def draw_cut(gene_count: int, rng: random.Random) -> int:
        """La coupe : le nombre de positions prises au parent du début, dans ``[1, 5E - 1]``."""
        return rng.randint(OperatorDefaults.ONE_POINT_MIN_CUT, gene_count * OperatorDefaults.GENE_POSITIONS - 1)

    @staticmethod
    def positions(genome: BlockGenome) -> list[int | ActivityBlock]:
        """La suite de blocs : pour chaque gène, son début puis ses quatre blocs."""
        sequence: list[int | ActivityBlock] = []
        for gene in genome:
            sequence.append(gene.start)
            sequence.extend(gene.blocks)
        return sequence

    @staticmethod
    def genome_from_positions(sequence: Sequence[int | ActivityBlock]) -> BlockGenome:
        """Le génome d'une suite de blocs (l'inverse de ``positions``)."""
        genes: list[BlockGene] = []
        for offset in range(0, len(sequence), OperatorDefaults.GENE_POSITIONS):
            start = sequence[offset]
            blocks = tuple(sequence[offset + 1:offset + OperatorDefaults.GENE_POSITIONS])
            genes.append(BlockGene(start=start, blocks=blocks))
        return tuple(genes)

    def _valid_parents(self, parents: Sequence[BlockGenome]) -> tuple[BlockGenome, BlockGenome]:
        if len(parents) != self.parent_count():
            raise WrongParentCountError(OperatorMessages.WRONG_PARENT_COUNT.format(
                operator=type(self).__name__, expected=self.parent_count(), found=len(parents)
            ))
        first, second = parents[0], parents[1]
        if len(first) != len(second):
            raise ParentLengthMismatchError(OperatorMessages.PARENT_LENGTH_MISMATCH.format(
                operator=type(self).__name__, lengths=[len(first), len(second)]
            ))
        return first, second


class CutBreakCrossover(Crossover[BlockGenome]):
    """Témoin du croisement temporel (étape 10i) : la coupe et la casse, sans la recombinaison.

    ``TemporalCutCrossover`` fait deux choses à la fois : il recombine deux moitiés de journée, et il casse des quarts
    à la coupe, ce qui donne à la recherche locale un grand sous-problème autour de la coupe (D11). Ce témoin ne garde
    que la seconde : une période de coupe ``t`` est tirée comme dans ``TemporalCutCrossover`` ; chaque enfant est une
    copie de son parent (le premier enfant du premier parent, le second du second), dont ``break_count`` quarts tirés
    parmi ceux qui chevauchent ``t`` sont cassés. Rien ne vient de l'autre parent. Si ce témoin fait aussi bien que
    ``temporal_cut``, le gain vient du grand sous-problème ; s'il fait moins bien, la recombinaison compte.

    Un quart chevauche ``t`` si ``début < t ≤ fin``. Casser un quart : le premier jalon qui tombe à ``t`` ou après
    prend la valeur du jalon qui le précède. L'écart entre ces deux jalons devient nul, sous l'écart minimal d'une
    activité : le quart est structurellement infaisable, et la recherche locale le libère en entier (D11). Ses autres
    jalons et ses activités ne changent pas. S'il y a moins de ``break_count`` quarts qui chevauchent ``t``, ils sont
    tous cassés ; s'il n'y en a aucun, l'enfant est une copie exacte.

    Calibration de ``break_count`` (défaut 1) : un enfant temporel libère en moyenne environ un employé de plus qu'un
    mutant (``OperatorDefaults.BREAK_COUNT``).

    Garde le nombre de parents et d'enfants des croisements (2 → 2) : le remplacer ne change ni la sélection des
    parents ni le nombre d'appels au solveur par génération. Aléa, dans l'ordre : le tirage de ``t``, puis le choix des
    quarts cassés du premier enfant, puis du second.

    Raises (``__init__``):
        InvalidOperatorParameterError: si ``break_count < 1``.
    Raises (``recombine``):
        WrongParentCountError: si le nombre de parents n'est pas 2.
        ParentLengthMismatchError: si les parents n'ont pas le même nombre de gènes.
    """

    def __init__(self, instance: ProblemInstance, break_count: int = OperatorDefaults.BREAK_COUNT) -> None:
        if break_count < OperatorDefaults.MIN_BREAK_COUNT:
            raise InvalidOperatorParameterError(OperatorMessages.INVALID_BREAK_COUNT.format(
                operator=type(self).__name__, minimum=OperatorDefaults.MIN_BREAK_COUNT, value=break_count
            ))
        self.instance = instance
        self.break_count = break_count
        self.encoding = BlockEncoding()
        self.cutter = TemporalCutCrossover(instance)

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def parent_count(self) -> int:
        return OperatorDefaults.CROSSOVER_PARENT_COUNT

    def recombine(self, parents: Sequence[BlockGenome], rng: random.Random) -> tuple[BlockGenome, ...]:
        first, second = self._valid_parents(parents)
        cut = self.cutter.draw_cut(rng)
        return self.broken_copy(first, cut, rng), self.broken_copy(second, cut, rng)

    def spanning_employees(self, genome: BlockGenome, cut: int) -> list[int]:
        """Indices (à partir de 0) des gènes dont le quart chevauche ``cut`` : ``début < cut ≤ fin``."""
        spanning: list[int] = []
        for index, gene in enumerate(genome):
            shift = self.encoding.decode_gene(gene)
            if shift.start < cut <= shift.end:
                spanning.append(index)
        return spanning

    def broken_copy(self, genome: BlockGenome, cut: int, rng: random.Random) -> BlockGenome:
        """Copie de ``genome`` dont au plus ``break_count`` quarts qui chevauchent ``cut`` sont cassés."""
        spanning = self.spanning_employees(genome, cut)
        chosen = set(rng.sample(spanning, min(self.break_count, len(spanning))))
        return tuple(
            self.encoding.encode_shift(self.break_shift(self.encoding.decode_gene(gene), cut)) if index in chosen
            else gene
            for index, gene in enumerate(genome)
        )

    @staticmethod
    def break_shift(shift: HoraireEmploye, cut: int) -> HoraireEmploye:
        """Quart cassé à ``cut`` : le premier jalon qui tombe à ``cut`` ou après prend la valeur du précédent.

        Suppose que le quart chevauche ``cut`` (``début < cut ≤ fin``) : ce jalon existe et n'est pas le début.
        """
        milestones = [shift.start, shift.break1, shift.lunch, shift.break2, shift.end]
        first_after = next(position for position, milestone in enumerate(milestones) if milestone >= cut)
        milestones[first_after] = milestones[first_after - 1]
        start, break1, lunch, break2, end = milestones
        return HoraireEmploye(start=start, break1=break1, lunch=lunch, break2=break2, end=end,
                              activities=shift.activities)

    def _valid_parents(self, parents: Sequence[BlockGenome]) -> tuple[BlockGenome, BlockGenome]:
        if len(parents) != self.parent_count():
            raise WrongParentCountError(OperatorMessages.WRONG_PARENT_COUNT.format(
                operator=type(self).__name__, expected=self.parent_count(), found=len(parents)
            ))
        first, second = parents[0], parents[1]
        if len(first) != len(second):
            raise ParentLengthMismatchError(OperatorMessages.PARENT_LENGTH_MISMATCH.format(
                operator=type(self).__name__, lengths=[len(first), len(second)]
            ))
        return first, second


class RandomGenomeMutation(Mutation[BlockGenome]):
    """Mutation témoin (étape 10d) : ignore le génome reçu et rend un génome tiré au hasard.

    Le génome suit exactement la loi de l'initialisation : c'est celui que rendrait
    ``RandomBlockInitializer.random_genome`` avec le même ``rng``. Contrairement aux autres mutations, un génome
    vide est accepté, puisqu'il n'est pas lu.

    Contrat de ``mutate`` :
        - rend ``random_genome(rng)`` ;
        - ne consomme rien d'autre dans ``rng``.
    """

    def __init__(self, instance: ProblemInstance) -> None:
        self.instance = instance
        self.generator = RandomBlockInitializer(instance, BlockEncoding())

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def mutate(self, genome: BlockGenome, rng: random.Random) -> BlockGenome:
        # Le génome reçu n'est pas lu : un génome vide est accepté.
        return self.generator.random_genome(rng)


class ConsensusCrossover(Crossover[BlockGenome]):
    """Croisement par extrapolation du consensus (étape 10i), d'après EDX (Sakuma et Kobayashi, GECCO 2000).

    Idée d'EDX : les croisements par interpolation gardent leurs enfants entre les parents, et la population
    converge ; EDX part d'un parent et s'en éloigne en s'éloignant aussi de l'autre parent, guidé par le coût. Ici,
    le guidage par le coût est celui de la recherche locale : le croisement ne modifie pas les génomes, il dit à la
    recherche locale où chercher.

    Les employés du second parent sont d'abord appariés à ceux du premier (``AlignedUniformCrossover``). Le
    **consensus** est l'ensemble des variables où les deux parents alignés s'accordent : jalons de même valeur,
    activités de même valeur dans le même bloc. C'est ce que la population a figé, et qu'aucune interpolation
    n'explorera. Le croisement tire une variable du consensus au hasard, place le centre de la fenêtre à sa période
    (la valeur du jalon, ou la première période du bloc d'activité, chez le premier parent), puis élargit la fenêtre
    d'une période de chaque côté tant qu'elle libère au plus ``target_variables`` variables du consensus (au moins la
    fenêtre d'une seule période, même si elle en libère plus). Le voisinage imposé est l'intersection de la fenêtre
    (``window_release``, calculée sur le premier parent) et du consensus.

    Les deux enfants sont des copies exactes des parents (le second, aligné), avec ce même voisinage imposé : la
    recherche locale doit changer au moins une de ces variables, ce qui éloigne l'enfant des deux parents à la fois.
    Si les parents n'ont aucune variable en commun, les enfants n'ont pas de voisinage imposé (recherche locale
    habituelle). Le seul aléa est le tirage de la variable centrale.

    Raises (``__init__``):
        InvalidOperatorParameterError: si ``target_variables < 1``.
    Raises (``recombine``, ``recombine_focused``):
        WrongParentCountError: si le nombre de parents n'est pas 2.
        ParentLengthMismatchError: si les parents n'ont pas le même nombre de gènes.
    """

    def __init__(
            self, instance: ProblemInstance, target_variables: int = OperatorDefaults.CONSENSUS_TARGET_VARIABLES
    ) -> None:
        if target_variables < OperatorDefaults.MIN_CONSENSUS_TARGET_VARIABLES:
            raise InvalidOperatorParameterError(OperatorMessages.INVALID_TARGET_VARIABLES.format(
                operator=type(self).__name__, minimum=OperatorDefaults.MIN_CONSENSUS_TARGET_VARIABLES,
                value=target_variables
            ))
        self.instance = instance
        self.target_variables = target_variables
        self.encoding = BlockEncoding()
        self.alignment = AlignedUniformCrossover(instance)

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def parent_count(self) -> int:
        return OperatorDefaults.CROSSOVER_PARENT_COUNT

    def recombine(self, parents: Sequence[BlockGenome], rng: random.Random) -> tuple[BlockGenome, ...]:
        return tuple(child.genome for child in self.recombine_focused(parents, rng))

    def recombine_focused(
            self, parents: Sequence[BlockGenome], rng: random.Random
    ) -> tuple[FocusedChild[BlockGenome], ...]:
        first, second = self._valid_parents(parents)
        second = self.alignment.aligned(first, second)
        first_horaire = self.encoding.decode(first)
        consensus = self.consensus(first_horaire, self.encoding.decode(second))
        focus = None
        if consensus.freed_variable_count > 0:
            focus = self.window_on(first_horaire, consensus, self.draw_center(first_horaire, consensus, rng))
        operator = type(self).__name__
        return (FocusedChild(genome=first, operator=operator, focus=focus),
                FocusedChild(genome=second, operator=operator, focus=focus))

    @staticmethod
    def consensus(first: Horaire, second: Horaire) -> Release:
        """Les variables où ``first`` et ``second`` (employés de même rang) ont la même valeur."""
        milestones: set[tuple[int, str]] = set()
        activities: set[tuple[int, int]] = set()
        for employee, (shift_first, shift_second) in enumerate(
                zip(first.employees, second.employees), start=ModelIndexing.FIRST_INDEX):
            for (name, value_first), (_, value_second) in zip(
                    ConsensusCrossover.named_milestones(shift_first), ConsensusCrossover.named_milestones(shift_second)):
                if value_first == value_second:
                    milestones.add((employee, name))
            for block, (activity_first, activity_second) in enumerate(
                    zip(shift_first.activities, shift_second.activities), start=ModelIndexing.FIRST_INDEX):
                if activity_first == activity_second:
                    activities.add((employee, block))
        return Release(milestones=frozenset(milestones), activities=frozenset(activities))

    @staticmethod
    def named_milestones(shift: HoraireEmploye) -> tuple[tuple[str, int], ...]:
        """Les cinq jalons de ``shift`` avec leur nom de variable MiniZinc, dans l'ordre."""
        return milestone_values(shift)

    @staticmethod
    def periods_of(horaire: Horaire, release: Release) -> list[int]:
        """La période de chaque variable de ``release`` dans ``horaire``, dans un ordre fixe (jalons triés, puis
        activités triées) : la valeur d'un jalon, la première période d'un bloc d'activité."""
        periods: list[int] = []
        for employee, name in sorted(release.milestones):
            shift = horaire.employees[employee - ModelIndexing.FIRST_INDEX]
            periods.append(dict(ConsensusCrossover.named_milestones(shift))[name])
        for employee, block in sorted(release.activities):
            shift = horaire.employees[employee - ModelIndexing.FIRST_INDEX]
            first_period, _ = activity_blocks(shift)[block - ModelIndexing.FIRST_INDEX]
            periods.append(first_period)
        return periods

    def draw_center(self, horaire: Horaire, consensus: Release, rng: random.Random) -> int:
        """La période d'une variable du consensus tirée uniformément."""
        return rng.choice(self.periods_of(horaire, consensus))

    def window_on(self, horaire: Horaire, consensus: Release, center: int) -> Release:
        """Variables du consensus dans la plus grande fenêtre centrée sur ``center`` qui en libère au plus
        ``target_variables`` (au moins la fenêtre d'une seule période)."""
        radius = OperatorDefaults.INITIAL_WINDOW_RADIUS
        chosen = self.consensus_in_window(horaire, consensus, center, radius)
        while radius < self.instance.period_count:
            radius += OperatorDefaults.WINDOW_RADIUS_STEP
            wider = self.consensus_in_window(horaire, consensus, center, radius)
            if wider.freed_variable_count > self.target_variables:
                break
            chosen = wider
        return chosen

    @staticmethod
    def consensus_in_window(horaire: Horaire, consensus: Release, center: int, radius: int) -> Release:
        """Les variables du consensus que libère la fenêtre ``[center − radius, center + radius]``."""
        window = window_release(horaire, center - radius, center + radius)
        return Release(milestones=window.milestones & consensus.milestones,
                       activities=window.activities & consensus.activities)

    def _valid_parents(self, parents: Sequence[BlockGenome]) -> tuple[BlockGenome, BlockGenome]:
        if len(parents) != self.parent_count():
            raise WrongParentCountError(OperatorMessages.WRONG_PARENT_COUNT.format(
                operator=type(self).__name__, expected=self.parent_count(), found=len(parents)
            ))
        first, second = parents[0], parents[1]
        if len(first) != len(second):
            raise ParentLengthMismatchError(OperatorMessages.PARENT_LENGTH_MISMATCH.format(
                operator=type(self).__name__, lengths=[len(first), len(second)]
            ))
        return first, second


class MixedMutation(Mutation[BlockGenome]):
    """Mélange de mutations (étape 10i) : à chaque appel, une mutation est tirée selon les poids, puis mute le génome.

    Sert au témoin « GA seul » : ``ShiftStartMutation`` ne fait que translater un quart, sans changer ni les
    activités ni les durées des blocs. Sans recherche locale, ces pas manquent ; le mélange les rend possibles
    (``ActivityMutation``, ``BlockBoundaryMutation``).

    Aléa, dans l'ordre : le tirage de la mutation (``rng.choices``), puis l'aléa de la mutation tirée.

    Raises (``__init__``):
        InvalidOperatorParameterError: s'il n'y a aucune mutation, si les poids ne sont pas un par mutation et
            strictement positifs, ou si une mutation ne manipule pas les génomes de ``BlockEncoding``.
    Raises (``mutate``): ceux de la mutation tirée.
    """

    def __init__(self, mutations: Sequence[Mutation], weights: Sequence[float]) -> None:
        operator = type(self).__name__
        has_valid_weights = (
            len(mutations) > 0
            and len(weights) == len(mutations)
            and all(weight > OperatorDefaults.MIN_MIXED_WEIGHT_EXCLUSIVE for weight in weights)
        )
        if not has_valid_weights:
            raise InvalidOperatorParameterError(OperatorMessages.INVALID_MUTATION_MIX.format(
                operator=operator, count=len(mutations), weights=list(weights)
            ))
        for mutation in mutations:
            if not mutation.is_compatible_with(BlockEncoding()):
                raise InvalidOperatorParameterError(OperatorMessages.INCOMPATIBLE_MUTATION.format(
                    component=type(mutation).__name__, encoding=BlockEncoding.__name__, operator=operator
                ))
        self.mutations = tuple(mutations)
        self.weights = tuple(weights)

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def mutate(self, genome: BlockGenome, rng: random.Random) -> BlockGenome:
        return self.draw(rng).mutate(genome, rng)

    def draw(self, rng: random.Random) -> Mutation:
        """La mutation tirée selon les poids."""
        return rng.choices(self.mutations, weights=self.weights)[0]


class MixedCrossover(Crossover[BlockGenome]):
    """Mélange de croisements (étape 10i) : à chaque appel, un croisement est tiré selon les poids, puis produit les
    enfants.

    Sert à combiner deux rôles, comme EDX et JOX dans le papier de Sakuma et Kobayashi : un croisement qui exploite
    l'espace entre les parents (``TemporalCutCrossover``) et un qui explore hors de cet espace
    (``ConsensusCrossover``). Les enfants portent le nom du croisement tiré (``FocusedChild.operator``) : les mesures
    par opérateur restent séparées.

    Aléa, dans l'ordre : le tirage du croisement (``rng.choices``), puis l'aléa du croisement tiré.

    Raises (``__init__``):
        InvalidOperatorParameterError: s'il n'y a aucun croisement, si les poids ne sont pas un par croisement et
            strictement positifs, si un croisement ne manipule pas les génomes de ``BlockEncoding``, ou si les
            croisements n'attendent pas le même nombre de parents.
    Raises (``recombine``, ``recombine_focused``): ceux du croisement tiré.
    """

    def __init__(self, crossovers: Sequence[Crossover], weights: Sequence[float]) -> None:
        operator = type(self).__name__
        has_valid_weights = (
            len(crossovers) > 0
            and len(weights) == len(crossovers)
            and all(weight > OperatorDefaults.MIN_MIXED_WEIGHT_EXCLUSIVE for weight in weights)
        )
        if not has_valid_weights:
            raise InvalidOperatorParameterError(OperatorMessages.INVALID_MIX.format(
                operator=operator, count=len(crossovers), weights=list(weights)
            ))
        for crossover in crossovers:
            if not crossover.is_compatible_with(BlockEncoding()):
                raise InvalidOperatorParameterError(OperatorMessages.INCOMPATIBLE_COMPONENT.format(
                    component=type(crossover).__name__, encoding=BlockEncoding.__name__, operator=operator
                ))
        parent_counts = sorted({crossover.parent_count() for crossover in crossovers})
        if len(parent_counts) > 1:
            raise InvalidOperatorParameterError(OperatorMessages.MIXED_PARENT_COUNTS.format(
                operator=operator, counts=parent_counts
            ))
        self.crossovers = tuple(crossovers)
        self.weights = tuple(weights)

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def parent_count(self) -> int:
        return self.crossovers[0].parent_count()

    def recombine(self, parents: Sequence[BlockGenome], rng: random.Random) -> tuple[BlockGenome, ...]:
        return tuple(child.genome for child in self.recombine_focused(parents, rng))

    def recombine_focused(
            self, parents: Sequence[BlockGenome], rng: random.Random
    ) -> tuple[FocusedChild[BlockGenome], ...]:
        return self.draw(rng).recombine_focused(parents, rng)

    def draw(self, rng: random.Random) -> Crossover:
        """Le croisement tiré selon les poids."""
        return rng.choices(self.crossovers, weights=self.weights)[0]
