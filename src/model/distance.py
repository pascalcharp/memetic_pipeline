"""Distance entre deux horaires, insensible à la permutation des employés (étape 10i).

Les employés sont interchangeables : deux horaires qui ne diffèrent que par l'ordre de leurs employés sont le même
horaire. La distance compare donc les grilles « employé × période → activité ou 0 » (``Horaire.to_grid``) **après
le meilleur appariement des employés** :

    distance(A, B) = min sur les permutations σ de  Σ_i  #{périodes p : A[i, p] ≠ B[σ(i), p]}

C'est un **problème d'affectation** : la case (i, j) de la matrice des écarts (``employee_mismatches``) est le nombre
de périodes où l'employé i de A et l'employé j de B diffèrent, et l'on cherche la permutation de coût total minimal.
Essayer toutes les permutations coûterait E! (40 320 pour les 8 employés de bench_5), pour chaque enfant de chaque
génération. L'**algorithme hongrois** (Kuhn 1955, Munkres 1957 ; ``min_cost_assignment``) la trouve en E³.

La distance normalisée divise le nombre de cellules qui diffèrent par le nombre de cellules (employés × périodes) :
elle est dans [0, 1]. L'appariement sert aussi au croisement avec alignement des employés (TASKS, 10i).
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from src.model.horaire import Horaire


class DistanceMessages:
    """Gabarits des messages d'erreur."""

    NOT_SQUARE: str = "La matrice des coûts d'une affectation doit être carrée ; forme trouvée : {shape}."
    EMPTY_MATRIX: str = "La matrice des coûts d'une affectation est vide."
    SHAPE_MISMATCH: str = "Les deux grilles n'ont pas la même forme : {first} et {second}."
    NON_POSITIVE_PERIODS: str = "Le nombre de périodes doit être positif ; trouvé {value}."
    NO_PARENTS: str = "Il faut au moins un parent pour mesurer la distance d'un enfant à ses parents."


class DistanceError(Exception):
    """Erreur du calcul d'une distance ou d'une affectation."""


@dataclass(frozen=True)
class Assignment:
    """Une affectation des lignes aux colonnes d'une matrice de coûts carrée.

    ``columns[i]`` est la colonne affectée à la ligne i ; c'est une permutation de 0..n−1. ``cost`` est la somme des
    coûts des cases choisies.
    """

    columns: tuple[int, ...]
    cost: float


@dataclass(frozen=True)
class ScheduleDistance:
    """La distance de deux horaires A et B, avec l'appariement qui la réalise.

    ``matching[i]`` est l'employé de B (indice à partir de 0) apparié à l'employé i de A. ``cells`` est le nombre de
    cellules employé × période qui diffèrent après cet appariement, ``cell_count`` le nombre total de cellules.
    """

    cells: int
    cell_count: int
    matching: tuple[int, ...]

    @property
    def normalized(self) -> float:
        """La distance dans [0, 1] : la part des cellules qui diffèrent."""
        return self.cells / self.cell_count


def min_cost_assignment(costs: np.ndarray) -> Assignment:
    """L'affectation de coût total minimal des lignes aux colonnes de ``costs`` (algorithme hongrois, en n³).

    Principe. On tient un **potentiel** u[i] par ligne et v[j] par colonne, tels que u[i] + v[j] ≤ coût[i, j] pour
    toute case. Retrancher ces potentiels ne change pas quelle affectation est optimale (toute affectation contient
    exactement une case par ligne et par colonne). Une case est **serrée** quand u[i] + v[j] = coût[i, j]. On ajoute
    les lignes une à une : pour la nouvelle ligne, on cherche un chemin qui alterne cases serrées libres et cases
    serrées déjà affectées, jusqu'à une colonne libre, puis on inverse les affectations le long du chemin. Quand
    aucun chemin serré n'existe, on ajuste les potentiels du plus petit écart possible : une nouvelle case devient
    serrée, sans qu'aucune case du chemin en cours ne cesse de l'être. Quand toutes les lignes sont affectées
    uniquement par des cases serrées, l'affectation est optimale.

    Raises:
        DistanceError: si ``costs`` est vide ou n'est pas carrée.
    """
    matrix = np.asarray(costs, dtype=float)
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
        raise DistanceError(DistanceMessages.NOT_SQUARE.format(shape=matrix.shape))
    size = matrix.shape[0]
    if size == 0:
        raise DistanceError(DistanceMessages.EMPTY_MATRIX)

    # Indices décalés de 1 : la colonne 0 est une colonne fictive, point de départ de chaque chemin.
    no_row = 0
    row_potential = [0.0] * (size + 1)
    column_potential = [0.0] * (size + 1)
    row_of_column = [no_row] * (size + 1)       # row_of_column[j] : la ligne affectée à la colonne j (0 si libre).
    previous_column = [0] * (size + 1)          # Colonne précédente sur le chemin le plus court vers j.

    for row in range(1, size + 1):
        row_of_column[0] = row
        current_column = 0
        smallest_slack = [float("inf")] * (size + 1)   # Plus petit écart vers chaque colonne hors du chemin.
        on_path = [False] * (size + 1)
        while True:
            on_path[current_column] = True
            current_row = row_of_column[current_column]
            delta = float("inf")
            next_column = 0
            for column in range(1, size + 1):
                if on_path[column]:
                    continue
                slack = (matrix[current_row - 1, column - 1]
                         - row_potential[current_row] - column_potential[column])
                if slack < smallest_slack[column]:
                    smallest_slack[column] = slack
                    previous_column[column] = current_column
                if smallest_slack[column] < delta:
                    delta = smallest_slack[column]
                    next_column = column
            # Ajustement des potentiels : les cases du chemin restent serrées, une nouvelle case le devient.
            for column in range(size + 1):
                if on_path[column]:
                    row_potential[row_of_column[column]] += delta
                    column_potential[column] -= delta
                else:
                    smallest_slack[column] -= delta
            current_column = next_column
            if row_of_column[current_column] == no_row:
                break
        # Colonne libre atteinte : on inverse les affectations le long du chemin.
        while current_column != 0:
            column_before = previous_column[current_column]
            row_of_column[current_column] = row_of_column[column_before]
            current_column = column_before

    columns = [0] * size
    for column in range(1, size + 1):
        columns[row_of_column[column] - 1] = column - 1
    total = float(sum(matrix[row_index, columns[row_index]] for row_index in range(size)))
    return Assignment(columns=tuple(columns), cost=total)


def employee_mismatches(first_grid: np.ndarray, second_grid: np.ndarray) -> np.ndarray:
    """La matrice des écarts : case (i, j) = nombre de périodes où l'employé i de la première grille et l'employé j
    de la seconde font une activité différente (ou l'un travaille et l'autre non).

    Raises:
        DistanceError: si les deux grilles n'ont pas la même forme.
    """
    if first_grid.shape != second_grid.shape:
        raise DistanceError(DistanceMessages.SHAPE_MISMATCH.format(first=first_grid.shape,
                                                                    second=second_grid.shape))
    # differs[i, j, p] est vrai si l'employé i de la première grille et l'employé j de la seconde diffèrent en p.
    differs = first_grid[:, np.newaxis, :] != second_grid[np.newaxis, :, :]
    return differs.sum(axis=2)


def grid_distance(first_grid: np.ndarray, second_grid: np.ndarray) -> ScheduleDistance:
    """La distance de deux grilles « employé × période », après le meilleur appariement des employés.

    Raises:
        DistanceError: si les deux grilles n'ont pas la même forme.
    """
    assignment = min_cost_assignment(employee_mismatches(first_grid, second_grid))
    return ScheduleDistance(cells=int(round(assignment.cost)), cell_count=int(first_grid.size),
                            matching=assignment.columns)


def schedule_distance(first: Horaire, second: Horaire, period_count: int) -> ScheduleDistance:
    """La distance de deux horaires sur les périodes 1..``period_count``, insensible à l'ordre des employés.

    Raises:
        DistanceError: si ``period_count`` n'est pas positif, ou si les horaires n'ont pas le même nombre d'employés.
    """
    if period_count <= 0:
        raise DistanceError(DistanceMessages.NON_POSITIVE_PERIODS.format(value=period_count))
    return grid_distance(first.to_grid(period_count), second.to_grid(period_count))


def nearest_and_farthest(child: Horaire, parents: Sequence[Horaire], period_count: int
                         ) -> tuple[ScheduleDistance, ScheduleDistance]:
    """Les distances de ``child`` à son parent le plus proche et à son parent le plus éloigné (le même parent pour
    un mutant).

    Raises:
        DistanceError: comme ``schedule_distance``, ou si ``parents`` est vide.
    """
    if not parents:
        raise DistanceError(DistanceMessages.NO_PARENTS)
    distances = sorted((schedule_distance(child, parent, period_count) for parent in parents),
                       key=lambda distance: distance.cells)
    return distances[0], distances[-1]
