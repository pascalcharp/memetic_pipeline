"""Évaluation d'un horaire : coût de couverture de ``horaire.mzn`` et pénalités des violations.

Le coût de couverture est identique à ``cout_total`` du modèle. Pour chaque période p de la plage utile
et chaque activité a, ``total[p, a]`` est le nombre d'employés qui exercent l'activité a à la période p :

    cout_total = Σ (p, a)   max(0, demande[p, a] − total[p, a]) × souscout[p, a]     (employés manquants)
                          + max(0, total[p, a] − demande[p, a]) × surcout[p, a]      (employés de trop)

L'évaluation est définie pour tout horaire, faisable ou non (décision D6). Deux sortes de violations,
qui sont des contraintes dures dans le modèle, deviennent ici des pénalités (étape 4) :
    - « au moins 1 employé si demande > 0 » : une violation par cellule (p, a) de la plage utile où
      ``demande[p, a] > 0`` et ``total[p, a] = 0`` ;
    - les violations structurelles d'un quart, telles que les rapporte ``FeasibilityChecker``.

Le résultat est une décomposition (``CostBreakdown``, décision D8), pas seulement un scalaire.

Le coût se décompose aussi dans l'espace (étape 10k) : ``CostEvaluator.cell_costs`` donne, pour chaque cellule
(période, activité), les deux termes de ``cout_total`` et la pénalité de non-couverture, et
``CostEvaluator.period_costs`` leur somme par période. Les pénalités structurelles portent sur un employé, pas sur
une cellule : elles n'y figurent pas. Ils servent à guider
la recherche locale vers les moments de la journée les plus coûteux. Le coût ne se répartit pas par employé : il ne
dépend que du nombre d'employés présents dans chaque cellule, et les employés sont interchangeables.
"""

from dataclasses import dataclass

import numpy as np

from src.model.feasibility import FeasibilityChecker
from src.model.horaire import Horaire
from src.model.shift_rules import ModelIndexing, ShiftStructure
from src.utils.io import ProblemInstance


class EvaluationDefaults:
    """Valeurs par défaut de l'évaluation : poids des pénalités et seuil des cellules quasi dures."""

    # Même ordre de grandeur que le sous-coût quasi dur des instances : une violation coûte autant
    # qu'un employé manquant là où c'est pratiquement interdit.
    COVERAGE_VIOLATION_PENALTY: int = 1_000_000
    STRUCTURAL_VIOLATION_PENALTY: int = 1_000_000

    # Sous-coût à partir duquel une cellule est dite quasi dure (docs/PROBLEME.md).
    QUASI_HARD_UNDER_COST: int = 1_000_000


@dataclass(frozen=True)
class PenaltyWeights:
    """Poids des pénalités ajoutées au coût de couverture, par violation."""

    coverage_violation: int = EvaluationDefaults.COVERAGE_VIOLATION_PENALTY
    structural_violation: int = EvaluationDefaults.STRUCTURAL_VIOLATION_PENALTY


@dataclass(frozen=True)
class CostBreakdown:
    """Décomposition du coût d'un horaire (D8). Le coût à minimiser par l'algorithme est ``total``.

    ``under_coverage_cost`` et ``over_coverage_cost`` sont les deux termes de ``cout_total``.
    ``quasi_hard_cells`` compte les cellules sous-couvertes dont le sous-coût atteint le seuil quasi dur ;
    c'est une information de diagnostic, déjà comptée dans ``under_coverage_cost``.
    ``coverage_violations`` et ``structural_violations`` comptent les violations ; ``penalty_cost`` est
    leur somme pondérée par ``PenaltyWeights``.
    """

    under_coverage_cost: int
    over_coverage_cost: int
    quasi_hard_cells: int
    coverage_violations: int
    structural_violations: int
    penalty_cost: int

    @property
    def coverage_cost(self) -> int:
        """Coût de couverture, identique à ``cout_total`` de ``horaire.mzn``."""
        return self.under_coverage_cost + self.over_coverage_cost

    @property
    def total(self) -> int:
        """Coût à minimiser : coût de couverture plus pénalités."""
        return self.coverage_cost + self.penalty_cost

    @property
    def is_feasible(self) -> bool:
        """Vrai si l'horaire respecte toutes les contraintes dures du modèle (aucune violation)."""
        return self.coverage_violations == 0 and self.structural_violations == 0


@dataclass(frozen=True, eq=False)
class CellCosts:
    """Coût de chaque cellule (période, activité) d'un horaire (étape 10k).

    ``under[p - 1, a - 1]`` est le coût des employés manquants dans la cellule (p, a), ``over[p - 1, a - 1]`` celui des
    employés de trop : les deux termes de ``cout_total``. ``coverage_penalty[p - 1, a - 1]`` vaut le poids de la
    pénalité de couverture si la cellule viole « au moins 1 employé si demande > 0 », 0 sinon. Le sous-coût d'une
    cellule non couverte peut être faible (1 ou 2 sur bench_3, 0 sur bench_1) : sans la pénalité, une violation
    serait presque invisible.

    Les trois tableaux ont la forme (period_count, activity_count) de ``instance.demand`` ; les périodes hors de la
    plage utile valent 0. Ils sont en lecture seule.
    """

    under: np.ndarray
    over: np.ndarray
    coverage_penalty: np.ndarray

    @property
    def coverage_cost(self) -> np.ndarray:
        """Coût de couverture de chaque cellule : ``under + over``. Sa somme vaut ``CostBreakdown.coverage_cost``."""
        return self.under + self.over

    @property
    def total(self) -> np.ndarray:
        """Coût de couverture plus pénalité de couverture, par cellule. Sa somme vaut ``CostBreakdown.coverage_cost``
        plus les pénalités de couverture (sans les pénalités structurelles)."""
        return self.coverage_cost + self.coverage_penalty


class CostEvaluator:
    """Évalue des horaires pour une instance donnée. Ne modifie jamais l'horaire qu'on lui passe."""

    # PenaltyWeights est figée : partager l'instance par défaut entre évaluateurs est sans danger.
    def __init__(self, instance: ProblemInstance, weights: PenaltyWeights = PenaltyWeights()) -> None:
        self.instance = instance
        self.weights = weights
        self.feasibility_checker = FeasibilityChecker(instance)

    def coverage_totals(self, horaire: Horaire) -> np.ndarray:
        """Le tableau ``total`` de ``horaire.mzn`` : nombre d'employés par période et par activité.

        Tableau numpy de forme (period_count, activity_count), comme ``instance.demand`` : la cellule
        (p, a) se lit à l'indice ``[p - 1, a - 1]``. Seules les périodes de la plage utile sont comptées ;
        les autres cellules valent 0. Une activité hors de 1..activity_count (horaire infaisable) n'a pas
        de colonne : elle n'est comptée nulle part. Comme les quatre ``sum`` du modèle, les quatre blocs
        sont testés indépendamment : un employé dont les blocs se chevauchent (horaire infaisable) est
        compté une fois par bloc.
        """
        total = np.zeros((self.instance.period_count, self.instance.activity_count), dtype=int)

        for employee in horaire.employees:
            activity1, activity2, activity3, activity4 = employee.activities
            for period in range(self.instance.first_useful_period, self.instance.last_useful_period + 1):
                if employee.start <= period < employee.break1:
                    if 1 <= activity1 <= self.instance.activity_count:
                        total[period - 1, activity1 - 1] += 1
                if employee.break1 + ShiftStructure.BREAK_DURATION <= period < employee.lunch:
                    if 1 <= activity2 <= self.instance.activity_count:
                        total[period - 1, activity2 - 1] += 1
                if employee.lunch + ShiftStructure.LUNCH_DURATION <= period < employee.break2:
                    if 1 <= activity3 <= self.instance.activity_count:
                        total[period - 1, activity3 - 1] += 1
                if employee.break2 + ShiftStructure.BREAK_DURATION <= period <= employee.end:
                    if 1 <= activity4 <= self.instance.activity_count:
                        total[period - 1, activity4 - 1] += 1

        return total

    def useful_period_mask(self) -> np.ndarray:
        """Masque booléen de forme (period_count, 1) : vrai pour les périodes de la plage utile."""
        periods = np.arange(self.instance.period_count) + ModelIndexing.FIRST_INDEX
        in_useful_range = (periods >= self.instance.first_useful_period) & (periods <= self.instance.last_useful_period)
        return in_useful_range[:, np.newaxis]

    def coverage_violation_cells(self, coverage: np.ndarray) -> np.ndarray:
        """Masque booléen de la forme de la demande : vrai pour les cellules de la plage utile où ``demande > 0`` et
        où personne ne travaille (``coverage`` est le résultat de ``coverage_totals``)."""
        return self.useful_period_mask() & (self.instance.demand > 0) & (coverage == 0)

    def quasi_hard_cells_mask(self, coverage: np.ndarray) -> np.ndarray:
        """Masque booléen de la forme de la demande : vrai pour les cellules de la plage utile sous-couvertes dont le
        sous-coût unitaire atteint le seuil quasi dur (``EvaluationDefaults.QUASI_HARD_UNDER_COST``)."""
        return (
                self.useful_period_mask()
                & (self.instance.demand > coverage)
                & (self.instance.under_cost >= EvaluationDefaults.QUASI_HARD_UNDER_COST)
        )

    def uncovered_cells(self, horaire: Horaire) -> np.ndarray:
        """Masque booléen de la forme de la demande : vrai pour les **cellules découvertes** de ``horaire``, celles
        qui valent au moins 10⁶ dans le coût total. C'est une violation de couverture (personne alors que la demande
        est non nulle) ou une cellule quasi dure (étape 10k, réparation guidée par la couverture)."""
        coverage = self.coverage_totals(horaire)
        return self.coverage_violation_cells(coverage) | self.quasi_hard_cells_mask(coverage)

    def cell_costs_from(self, coverage: np.ndarray) -> CellCosts:
        """``CellCosts`` pour le tableau ``coverage`` (le résultat de ``coverage_totals``)."""
        useful = self.useful_period_mask()
        difference = self.instance.demand - coverage
        shortage = np.where(useful, np.maximum(0, difference), 0)
        surplus = np.where(useful, np.maximum(0, -difference), 0)

        under = shortage * self.instance.under_cost
        over = surplus * self.instance.over_cost
        coverage_penalty = self.coverage_violation_cells(coverage) * self.weights.coverage_violation
        for array in (under, over, coverage_penalty):
            array.setflags(write=False)
        return CellCosts(under=under, over=over, coverage_penalty=coverage_penalty)

    def cell_costs(self, horaire: Horaire) -> CellCosts:
        """Coût de sous-couverture, de surcouverture et pénalité de couverture de chaque cellule (période, activité)
        de ``horaire``.

        Défini pour tout horaire, faisable ou non, comme ``coverage_totals``. Les sommes de ``under`` et de ``over``
        valent ``under_coverage_cost`` et ``over_coverage_cost`` de ``evaluate`` ; celle de ``coverage_penalty``,
        ``coverage_violations`` fois le poids de la pénalité de couverture.
        """
        return self.cell_costs_from(self.coverage_totals(horaire))

    def period_costs(self, horaire: Horaire) -> np.ndarray:
        """Coût de chaque période de ``horaire``, pénalités de couverture comprises (``CellCosts.total`` sommé sur
        les activités) : tableau de forme (period_count,), la période p à l'indice ``p - 1``. Sa somme vaut
        ``coverage_cost`` plus les pénalités de couverture ; les périodes hors de la plage utile valent 0."""
        return self.cell_costs(horaire).total.sum(axis=1)

    def evaluate(self, horaire: Horaire) -> CostBreakdown:
        """Décomposition du coût de ``horaire``, faisable ou non.

        Raises:
            EmployeeCountMismatchError: si l'horaire n'a pas ``instance.employee_count`` employés
                (propagée depuis ``FeasibilityChecker``).
        """

        # En premier, car si l'exception est levée, les autres calculs seront inutiles
        total_structural_violations = len(self.feasibility_checker.violations(horaire))

        coverage = self.coverage_totals(horaire)
        cell_costs = self.cell_costs_from(coverage)
        total_under_cost = int(np.sum(cell_costs.under))
        total_over_cost = int(np.sum(cell_costs.over))

        total_coverage_violations = int(np.count_nonzero(self.coverage_violation_cells(coverage)))

        total_quasi_hard_cells = int(np.count_nonzero(self.quasi_hard_cells_mask(coverage)))

        penalty_cost = (
                total_coverage_violations * self.weights.coverage_violation
                + total_structural_violations * self.weights.structural_violation
        )

        return CostBreakdown(
            under_coverage_cost=total_under_cost,
            over_coverage_cost=total_over_cost,
            quasi_hard_cells=total_quasi_hard_cells,
            coverage_violations=total_coverage_violations,
            structural_violations=total_structural_violations,
            penalty_cost=penalty_cost,
        )

