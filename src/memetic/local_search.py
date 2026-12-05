"""Recherche locale par MiniZinc : le ``SolveurLocal`` du pseudo-code (décisions D2 et D11).

Principe (recherche à grand voisinage) : un ``Neighborhood`` choisit les variables à **libérer** (une ``Release``) ;
toutes les autres sont fixées à leur valeur actuelle. MiniZinc ré-optimise les variables libérées, sous la limite
d'effort de son ``SolverAdapter`` (D10). Une ``Release`` libère des employés entiers, ou seulement certains jalons et
certaines activités d'un employé (étape 10k, pour les voisinages structurés comme la fenêtre temporelle).

    - Les employés structurellement infaisables sont toujours libérés : fixés, ils rendraient le sous-problème
      insatisfiable, puisque leurs jalons sont hors domaine.
    - Cas du modèle de référence:
      Si l'entrée est faisable, elle est elle-même une solution du sous-problème : on ajoute la borne
      ``cout_total ≤ coût de couverture de l'entrée``, qui garantit un résultat au moins aussi bon et élague.
    - Cas du modèle assoupli:
      Si l'entrée n'a pas de violation structurelle elle peut être améliorée avec la borne:
      cout_penalise <= CostEvaluator.total(entrée)

    - Sans solution (insatisfiable, ou budget épuisé), on rend l'entrée inchangée, avec l'issue : ce n'est pas
      une erreur.
    - Modèle dur sur les individus faisables (étape 10k, facultatif) : avec un ``feasible_adapter``, une entrée
      faisable est ré-optimisée par cet adaptateur (le modèle de référence, couverture dure), avec sa borne ; le
      sous-problème reste satisfiable, puisque l'entrée en est une solution. Le modèle assoupli ne sert plus qu'aux
      entrées infaisables, à réparer.

Le ``LocalSolver`` travaille sur le phénotype ``Horaire`` (D5) ; le moteur ré-encode le résultat.
Les employés sont numérotés à partir de 1, comme dans MiniZinc et dans ``Violation.employee``.
"""

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import numpy as np

from src.memetic.solver import ModelObjective, SolveOutcome, SolverAdapter, SolverStatistics
from src.model.evaluation import CostEvaluator
from src.model.feasibility import FeasibilityChecker
from src.model.horaire import Horaire, HoraireEmploye
from src.model.shift_rules import ModelVariableNames, ShiftStructure, ModelIndexing
from src.utils.io import ProblemInstance


# ---------------------------------------------------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------------------------------------------------

class LocalSearchConstraints:
    """Gabarits des contraintes MiniZinc ajoutées au sous-problème.

    Les noms de variables viennent de ``ModelVariableNames`` et ``ModelObjective`` ; les employés et les blocs
    d'activité sont numérotés à partir de 1, comme dans ``horaire.mzn``.
    """

    # Ex. : FIX_MILESTONE.format(variable=ModelVariableNames.START, employee=2, value=10)
    #       → "constraint debut[2] = 10;"
    FIX_MILESTONE: str = "constraint {variable}[{employee}] = {value};"

    # Ex. : FIX_ACTIVITY.format(variable=ModelVariableNames.ACTIVITIES, employee=2, block=3, value=1)
    #       → "constraint activites[2, 3] = 1;"
    FIX_ACTIVITY: str = "constraint {variable}[{employee}, {block}] = {value};"

    # Ex. : COST_BOUND.format(objective=ModelObjective.TOTAL_COST, bound=94) → "constraint cout_total <= 94;"
    COST_BOUND: str = "constraint {objective} <= {bound};"
    # Voisinage imposé par un croisement (étape 10i) : au moins une variable libérée change de valeur.
    # Ex. : AT_LEAST_ONE_CHANGE.format(changes="debut[2] != 10 \/ activites[2, 3] != 1")
    #       → "constraint debut[2] != 10 \/ activites[2, 3] != 1;"
    CHANGE_MILESTONE: str = "{variable}[{employee}] != {value}"
    CHANGE_ACTIVITY: str = "{variable}[{employee}, {block}] != {value}"
    CHANGE_SEPARATOR: str = " \\/ "
    AT_LEAST_ONE_CHANGE: str = "constraint {changes};"


class NeighborhoodDefaults:
    """Valeurs par défaut et bornes des voisinages."""

    # Mesure du 2026-11-08 (bench_3, budget de 2 unités) : un employé libéré faisait mieux que deux ou trois.
    RANDOM_EMPLOYEE_COUNT: int = 1

    # k = 0 est permis : seuls les employés infaisables sont alors libérés.
    MIN_RANDOM_EMPLOYEE_COUNT: int = 0

    # Fenêtre temporelle (étape 10k) : au plus K variables libérées. Calibration du 2026-11-29 sur bench_3, en
    # recherche libre (bench3_calibration_fenetre.md) : jusqu'à 28 variables, une fenêtre est prouvée optimale avant
    # le plafond de 5 unités.
    WINDOW_TARGET_VARIABLES: int = 24
    MIN_WINDOW_TARGET_VARIABLES: int = 1
    # Cible des fenêtres de réparation centrées sur une cellule découverte. Calibration du 2026-11-30 (bench_3 et
    # bench_4, bench34_calibration_reparation.md) : 16 couvre plus de 80 % des cellules d'une cible de 24, pour 7 à
    # 15 % de son effort.
    REPAIR_TARGET_VARIABLES: int = 16

    # Choix du centre pondéré par le coût (étape 10k) : chaque période reçoit son coût plus ce plancher, exprimé en
    # part du coût moyen d'une période utile, pour que les périodes sans coût restent possibles.
    WINDOW_WEIGHT_FLOOR_SHARE: float = 0.1
    # Poids de chaque période quand l'horaire n'a aucun coût sur la plage utile (tirage uniforme).
    UNIFORM_WEIGHT: float = 1.0


class RepairModes:
    """Réparation de ``TimeWindowNeighborhood`` quand l'horaire a des cellules découvertes (étape 10k)."""

    # Des employés entiers tirés au hasard (RandomEmployeesNeighborhood) : le comportement d'origine.
    EMPLOYEES: str = "employees"
    # Une fenêtre centrée sur une cellule découverte tirée au hasard, avec repli sur des employés entiers.
    TARGETED_WINDOW: str = "targeted_window"
    ALL: tuple[str, ...] = (EMPLOYEES, TARGETED_WINDOW)


class WindowChoices:
    """Choix du centre de la fenêtre d'amélioration de ``TimeWindowNeighborhood`` (étape 10k)."""

    # Uniforme sur la plage utile : le comportement d'origine.
    UNIFORM: str = "uniform"
    # Probabilité proportionnelle au coût de la période (period_costs), plus un plancher.
    COST_WEIGHTED: str = "cost_weighted"
    ALL: tuple[str, ...] = (UNIFORM, COST_WEIGHTED)


# ---------------------------------------------------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------------------------------------------------

class LocalSearchMessages:
    """Gabarits des messages d'erreur de la recherche locale."""

    INVALID_NEIGHBORHOOD_SIZE: str = "Le nombre d'employés à libérer doit être au moins {minimum} ; trouvé {value}."
    INVALID_WINDOW_TARGET: str = (
        "La fenêtre doit pouvoir libérer au moins {minimum} variable(s) ; cible trouvée : {value}."
    )
    UNKNOWN_WINDOW_MODE: str = "{parameter} inconnu pour la fenêtre : « {value} » ; valeurs permises : {known}."
    INVALID_RELEASED_EMPLOYEE: str = "Employé libéré invalide : {employee} (les employés sont numérotés à partir de {first})."
    INVALID_RELEASED_MILESTONE: str = (
        "Jalon libéré invalide pour l'employé {employee} : « {milestone} » ; jalons connus : {known}."
    )
    INVALID_RELEASED_BLOCK: str = (
        "Bloc d'activité libéré invalide pour l'employé {employee} : {block} (blocs {first} à {last})."
    )
    FOCUS_NOT_SUPPORTED: str = "Le solveur local {solver} n'accepte pas de voisinage imposé par un croisement."


class LocalSearchError(Exception):
    """Erreur de base de la recherche locale (jamais pour une simple absence de solution)."""


class InvalidNeighborhoodError(LocalSearchError):
    """Un paramètre du voisinage est hors de son domaine."""


class InvalidReleaseError(LocalSearchError):
    """Une ``Release`` nomme un employé, un jalon ou un bloc d'activité qui n'existe pas."""


class FocusNotSupportedError(LocalSearchError):
    """Le ``LocalSolver`` ne sait pas faire une recherche locale dans un voisinage imposé (étape 10i)."""


# ---------------------------------------------------------------------------------------------------------------------
# Variables libérées
# ---------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Release:
    """Les variables qu'un voisinage laisse libres dans le sous-problème ; toutes les autres sont fixées.

    - ``employees`` : employés libérés en entier (leurs cinq jalons et leurs quatre activités) ;
    - ``milestones`` : couples (employé, nom du jalon), le nom étant pris dans ``ModelVariableNames.MILESTONES`` ;
    - ``activities`` : couples (employé, bloc), les blocs étant numérotés de 1 à
      ``ShiftStructure.ACTIVITIES_PER_SHIFT``.

    Les employés sont numérotés à partir de 1. Un couple dont l'employé est déjà libéré en entier est permis, et ne
    change rien. Le numéro maximal d'employé n'est pas vérifié ici, faute d'instance.

    ``operator`` (étape 10k, ALNS) nomme le voisinage du portefeuille qui a produit la libération, pour que le choix
    adaptatif apprenne de son résultat ; ``None`` hors d'un portefeuille. Il n'entre pas dans l'égalité : deux
    libérations des mêmes variables sont égales.

    Raises:
        InvalidReleaseError: si un employé, un jalon ou un bloc est hors de son domaine.
    """

    employees: frozenset[int] = frozenset()
    milestones: frozenset[tuple[int, str]] = frozenset()
    activities: frozenset[tuple[int, int]] = frozenset()
    operator: str | None = field(default=None, compare=False)

    def __post_init__(self) -> None:
        touched = set(self.employees)
        touched.update(employee for employee, _ in self.milestones)
        touched.update(employee for employee, _ in self.activities)
        for employee in touched:
            if employee < ModelIndexing.FIRST_INDEX:
                raise InvalidReleaseError(LocalSearchMessages.INVALID_RELEASED_EMPLOYEE.format(
                    employee=employee, first=ModelIndexing.FIRST_INDEX
                ))
        for employee, milestone in self.milestones:
            if milestone not in ModelVariableNames.MILESTONES:
                raise InvalidReleaseError(LocalSearchMessages.INVALID_RELEASED_MILESTONE.format(
                    employee=employee, milestone=milestone, known=", ".join(ModelVariableNames.MILESTONES)
                ))
        last_block = ShiftStructure.ACTIVITIES_PER_SHIFT
        for employee, block in self.activities:
            if not ModelIndexing.FIRST_INDEX <= block <= last_block:
                raise InvalidReleaseError(LocalSearchMessages.INVALID_RELEASED_BLOCK.format(
                    employee=employee, block=block, first=ModelIndexing.FIRST_INDEX, last=last_block
                ))

    @classmethod
    def of_employees(cls, employees: frozenset[int] | set[int]) -> "Release":
        """Une ``Release`` qui libère ces employés en entier, et rien d'autre."""
        return cls(employees=frozenset(employees))

    def is_milestone_free(self, employee: int, milestone: str) -> bool:
        """Vrai si le jalon ``milestone`` de ``employee`` est libre."""
        return employee in self.employees or (employee, milestone) in self.milestones

    def is_activity_free(self, employee: int, block: int) -> bool:
        """Vrai si l'activité du bloc ``block`` de ``employee`` est libre."""
        return employee in self.employees or (employee, block) in self.activities

    @property
    def touched_employees(self) -> frozenset[int]:
        """Les employés dont au moins une variable est libre."""
        partial = {employee for employee, _ in self.milestones} | {employee for employee, _ in self.activities}
        return self.employees | frozenset(partial)

    @property
    def freed_variable_count(self) -> int:
        """Nombre de variables libres : neuf par employé libéré en entier, plus les jalons et les activités des autres
        employés. Mesure la taille du sous-problème."""
        per_employee = len(ModelVariableNames.MILESTONES) + ShiftStructure.ACTIVITIES_PER_SHIFT
        partial_milestones = sum(1 for employee, _ in self.milestones if employee not in self.employees)
        partial_activities = sum(1 for employee, _ in self.activities if employee not in self.employees)
        return per_employee * len(self.employees) + partial_milestones + partial_activities


# ---------------------------------------------------------------------------------------------------------------------
# Résultat
# ---------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class LocalSearchResult:
    """Résultat d'un appel au ``LocalSolver``.

    ``horaire`` est la meilleure solution trouvée, ou l'horaire d'entrée inchangé si ``outcome`` n'a pas de
    solution. ``release`` donne les variables libérées. ``statistics`` mesure la charge du solveur (D10).
    """

    horaire: Horaire
    outcome: SolveOutcome
    release: Release
    statistics: SolverStatistics

    @property
    def freed_employees(self) -> frozenset[int]:
        """Les employés libérés en entier (numéros à partir de 1)."""
        return self.release.employees


@dataclass(frozen=True)
class LocalSearchRecord:
    """Une recherche locale faite hors du moteur (à l'initialisation ou au restart) : l'horaire passé au
    ``LocalSolver`` et son résultat. Le moteur s'en sert pour émettre ``LocalSearchDone`` et mesurer la charge du
    solveur (D10)."""

    input_horaire: Horaire
    result: LocalSearchResult


# ---------------------------------------------------------------------------------------------------------------------
# Interfaces
# ---------------------------------------------------------------------------------------------------------------------

class Neighborhood(ABC):
    """Stratégie de voisinage (D5, D11) : choisit les variables que le sous-problème laisse libres."""

    @abstractmethod
    def select(self, horaire: Horaire, rng: random.Random) -> Release:
        """Variables à libérer dans ``horaire``. Ne modifie pas ``horaire``.

        Les employés structurellement infaisables doivent être libérés en entier : fixés, même en partie, ils
        rendraient le sous-problème insatisfiable (D11). Le seul aléa provient de ``rng`` : même état de ``rng`` ⇒
        même sélection.
        """


class LocalSolver(ABC):
    """Le ``SolveurLocal`` du pseudo-code (D5) : améliore ou répare un horaire."""

    @abstractmethod
    def improve(self, horaire: Horaire, rng: random.Random) -> LocalSearchResult:
        """Meilleur horaire trouvé au voisinage de ``horaire`` ; ``horaire`` lui-même n'est jamais modifié.

        Une absence de solution n'est pas une erreur : le résultat contient alors ``horaire`` inchangé.

        Raises:
            SolverFailureError: propagée depuis le ``SolverAdapter`` en cas de panne du solveur.
        """

    def improve_focused(self, horaire: Horaire, rng: random.Random, focus: Release) -> LocalSearchResult:
        """Meilleur horaire qui change au moins une des variables de ``focus``, les autres variables étant fixées,
        sauf celles des employés structurellement infaisables (D11) ; ``horaire`` n'est jamais modifié (étape 10i).

        Sert aux croisements qui guident la recherche locale de leurs enfants (``FocusedChild.focus``). Le voisinage
        du solveur n'est pas consulté. Une absence de solution n'est pas une erreur : le résultat contient alors
        ``horaire`` inchangé.

        Par défaut, un solveur local n'en est pas capable.

        Raises:
            FocusNotSupportedError: si le solveur local ne sait pas le faire.
            SolverFailureError: propagée depuis le ``SolverAdapter`` en cas de panne du solveur.
        """
        raise FocusNotSupportedError(LocalSearchMessages.FOCUS_NOT_SUPPORTED.format(solver=type(self).__name__))


# ---------------------------------------------------------------------------------------------------------------------
# Implémentations (à écrire, étape 5b)
# ---------------------------------------------------------------------------------------------------------------------

class RandomEmployeesNeighborhood(Neighborhood):
    """Libère ``size`` employés tirés au hasard, plus tous les employés structurellement infaisables (D11).

    Si ``size`` dépasse le nombre d'employés faisables, tous les employés sont libérés.
    """

    def __init__(self, instance: ProblemInstance, size: int = NeighborhoodDefaults.RANDOM_EMPLOYEE_COUNT) -> None:
        """
        Raises:
            InvalidNeighborhoodError: si ``size`` est négatif.
        """
        if size < NeighborhoodDefaults.MIN_RANDOM_EMPLOYEE_COUNT:
            raise InvalidNeighborhoodError(
                LocalSearchMessages.INVALID_NEIGHBORHOOD_SIZE.format(
                    minimum=NeighborhoodDefaults.MIN_RANDOM_EMPLOYEE_COUNT, value=size
                )
            )
        self.instance = instance
        self.size = size
        self.feasibility_checker = FeasibilityChecker(instance)

    def select(self, horaire: Horaire, rng: random.Random) -> Release:
        freed = []
        eligible = set(range(ModelIndexing.FIRST_INDEX, self.instance.employee_count + 1))

        violations = self.feasibility_checker.violations(horaire)
        for violation in violations:
            if violation.employee in eligible:
                eligible.remove(violation.employee)
                freed.append(violation.employee)

        chosen = rng.sample(sorted(eligible), min(self.size, len(eligible)))
        freed.extend(chosen)
        return Release.of_employees(frozenset(freed))


def activity_blocks(schedule: HoraireEmploye) -> tuple[tuple[int, int], ...]:
    """Les quatre blocs d'activité de ``schedule``, comme intervalles de périodes (bornes incluses) : du début à la
    première pause, de la fin de la pause au dîner, de la fin du dîner à la seconde pause, de la fin de la pause à la
    fin du quart."""
    return (
        (schedule.start, schedule.break1 - 1),
        (schedule.break1 + ShiftStructure.BREAK_DURATION, schedule.lunch - 1),
        (schedule.lunch + ShiftStructure.LUNCH_DURATION, schedule.break2 - 1),
        (schedule.break2 + ShiftStructure.BREAK_DURATION, schedule.end),
    )


def window_release(horaire: Horaire, first: int, last: int) -> Release:
    """Variables libérées par la fenêtre de périodes ``[first, last]`` (bornes incluses), chez tous les employés : les
    jalons qui tombent dans la fenêtre et les activités des blocs qui la chevauchent (étape 10k)."""
    milestones: set[tuple[int, str]] = set()
    activities: set[tuple[int, int]] = set()
    for employee, schedule in enumerate(horaire.employees, start=ModelIndexing.FIRST_INDEX):
        for name, value in milestone_values(schedule):
            if first <= value <= last:
                milestones.add((employee, name))
        for block, (low, high) in enumerate(activity_blocks(schedule), start=ModelIndexing.FIRST_INDEX):
            if low <= last and high >= first:
                activities.add((employee, block))
    return Release(milestones=frozenset(milestones), activities=frozenset(activities))


class TimeWindowNeighborhood(Neighborhood):
    """Fenêtre temporelle à taille contrôlée, avec repli sur des employés entiers pour réparer (étape 10k).

    - **Réparation** : si l'horaire a une violation structurelle (D11), une violation de couverture (personne sur une
      cellule à demande non nulle) ou une cellule quasi dure, on délègue à
      ``RandomEmployeesNeighborhood(instance, repair_size)``. La calibration (bench3_calibration_fenetre.md) montre
      qu'une fenêtre ne répare presque pas : elle ne couvre que les cellules qui tombent dedans.
    - **Amélioration** sinon : un centre tiré uniformément dans la plage utile, puis la plus grande fenêtre centrée
      sur lui (coupée à la plage utile) qui libère au plus ``target_variables`` variables. On part de la plage
      entière et on rétrécit d'une période à la fois ; les fenêtres sont emboîtées, donc la taille ne fait que
      décroître.
    - Si aucune fenêtre ne libère entre 1 et ``target_variables`` variables (par exemple un centre où personne ne
      travaille), on se replie aussi sur les employés entiers.

    Deux variantes guidées par la couverture (étape 10k, stratégie hybride, étape 1) ; les valeurs par défaut gardent
    le comportement d'origine :
        - ``repair = RepairModes.TARGETED_WINDOW`` : sans violation structurelle, la réparation libère la plus grande
          fenêtre (dans la cible) centrée sur une cellule découverte tirée au hasard, ce qui libère les variables des
          employés qui peuvent la couvrir. Repli sur les employés entiers si aucune fenêtre ne convient. Une violation
          structurelle déclenche toujours la réparation par employés entiers (D11) ;
        - ``window_choice = WindowChoices.COST_WEIGHTED`` : le centre de la fenêtre d'amélioration est tiré avec une
          probabilité proportionnelle au coût de la période (``CostEvaluator.period_costs``), plus un plancher
          (``NeighborhoodDefaults.WINDOW_WEIGHT_FLOOR_SHARE`` du coût moyen d'une période utile).

    Le seul aléa vient de ``rng`` : un tirage pour le centre ou la cellule, ou ceux du voisinage par employés.
    """

    def __init__(
            self,
            instance: ProblemInstance,
            target_variables: int = NeighborhoodDefaults.WINDOW_TARGET_VARIABLES,
            repair_size: int = NeighborhoodDefaults.RANDOM_EMPLOYEE_COUNT,
            repair: str = RepairModes.EMPLOYEES,
            window_choice: str = WindowChoices.UNIFORM,
            repair_target_variables: int = NeighborhoodDefaults.REPAIR_TARGET_VARIABLES,
    ) -> None:
        """``repair_target_variables`` est la cible des fenêtres de réparation (``repair = "targeted_window"``).

        Raises:
            InvalidNeighborhoodError: si ``target_variables`` ou ``repair_target_variables`` est inférieur à 1,
                ``repair_size`` négatif, ou si ``repair`` ou ``window_choice`` n'est pas une valeur connue.
        """
        for target in (target_variables, repair_target_variables):
            if target < NeighborhoodDefaults.MIN_WINDOW_TARGET_VARIABLES:
                raise InvalidNeighborhoodError(
                    LocalSearchMessages.INVALID_WINDOW_TARGET.format(
                        minimum=NeighborhoodDefaults.MIN_WINDOW_TARGET_VARIABLES, value=target
                    )
                )
        for parameter, value, known in (("repair", repair, RepairModes.ALL),
                                        ("window_choice", window_choice, WindowChoices.ALL)):
            if value not in known:
                raise InvalidNeighborhoodError(LocalSearchMessages.UNKNOWN_WINDOW_MODE.format(
                    parameter=parameter, value=value, known=", ".join(known)
                ))
        self.instance = instance
        self.target_variables = target_variables
        self.repair_target_variables = repair_target_variables
        self.repair = RandomEmployeesNeighborhood(instance, size=repair_size)
        self.repair_mode = repair
        self.window_choice = window_choice
        self.evaluator = CostEvaluator(instance)

    def needs_repair(self, horaire: Horaire) -> bool:
        """Vrai si l'horaire a une violation (structurelle ou de couverture) ou une cellule quasi dure."""
        cost = self.evaluator.evaluate(horaire)
        return not cost.is_feasible or cost.quasi_hard_cells > 0

    def targeted_repair(self, horaire: Horaire, rng: random.Random) -> Release | None:
        """La fenêtre de réparation centrée sur une cellule découverte tirée au hasard, ou ``None`` si l'horaire a une
        violation structurelle (D11 : réparation par employés entiers) ou si aucune fenêtre ne convient."""
        if self.evaluator.evaluate(horaire).structural_violations > 0:
            return None
        periods, _ = np.nonzero(self.evaluator.uncovered_cells(horaire))
        if len(periods) == 0:
            return None
        center = int(periods[rng.randrange(len(periods))]) + ModelIndexing.FIRST_INDEX
        return self.window_around(horaire, center, self.repair_target_variables)

    def choose_center(self, horaire: Horaire, rng: random.Random) -> int:
        """Le centre de la fenêtre d'amélioration, selon ``window_choice``."""
        first, last = self.instance.first_useful_period, self.instance.last_useful_period
        if self.window_choice == WindowChoices.UNIFORM:
            return rng.randint(first, last)
        costs = self.evaluator.period_costs(horaire)[first - ModelIndexing.FIRST_INDEX:last]
        mean_cost = float(costs.mean())
        if mean_cost > 0:
            weights = [float(cost) + NeighborhoodDefaults.WINDOW_WEIGHT_FLOOR_SHARE * mean_cost for cost in costs]
        else:
            weights = [NeighborhoodDefaults.UNIFORM_WEIGHT] * len(costs)
        return rng.choices(range(first, last + 1), weights=weights)[0]

    def centered_window(self, center: int, width: int) -> tuple[int, int]:
        """La fenêtre de ``width`` périodes centrée sur ``center``, coupée à la plage utile."""
        first = max(center - (width - 1) // 2, self.instance.first_useful_period)
        last = min(center + width // 2, self.instance.last_useful_period)
        return first, last

    def window_around(self, horaire: Horaire, center: int, target: int | None = None) -> Release | None:
        """La plus grande fenêtre centrée sur ``center`` qui libère entre 1 et ``target`` variables (par défaut
        ``target_variables``), ou ``None`` s'il n'y en a pas."""
        if target is None:
            target = self.target_variables
        useful_width = self.instance.last_useful_period - self.instance.first_useful_period + 1
        for width in range(useful_width, 0, -1):
            first, last = self.centered_window(center, width)
            release = window_release(horaire, first, last)
            if release.freed_variable_count <= target:
                return release if release.freed_variable_count > 0 else None
        return None

    def select(self, horaire: Horaire, rng: random.Random) -> Release:
        if self.needs_repair(horaire):
            if self.repair_mode == RepairModes.TARGETED_WINDOW:
                release = self.targeted_repair(horaire, rng)
                if release is not None:
                    return release
            return self.repair.select(horaire, rng)
        center = self.choose_center(horaire, rng)
        release = self.window_around(horaire, center)
        if release is None:
            return self.repair.select(horaire, rng)
        return release


def milestone_values(schedule: HoraireEmploye) -> tuple[tuple[str, int], ...]:
    """Les cinq jalons de ``schedule`` avec leur valeur, dans l'ordre de ``ModelVariableNames.MILESTONES``."""
    values = (schedule.start, schedule.break1, schedule.lunch, schedule.break2, schedule.end)
    return tuple(zip(ModelVariableNames.MILESTONES, values))


class IdentityLocalSolver(LocalSolver):
    """Témoin « GA seul » (étape 10i) : ne cherche rien, rend l'horaire reçu tel quel.

    Remplace ``MiniZincLocalSolver`` quand l'algorithme doit tourner sans solveur : les enfants et les mutants sont
    seulement évalués (coût de couverture plus pénalités, ``CostEvaluator``), et la sélection fait tout le travail.
    Aucun solveur n'est appelé : l'issue est ``NO_SOLUTION`` (aucune solution produite, l'horaire d'entrée est rendu
    inchangé, comme le prévoit ``LocalSolver.improve``), rien n'est libéré, et les statistiques sont vides (aucun
    effort de solveur). Le collecteur d'effort compte tout de même les appels : leur nombre est celui des individus
    évalués hors de l'initialisation.

    Accepte aussi ``improve_focused``, pour que les croisements qui guident la recherche locale restent utilisables :
    le voisinage imposé est ignoré.
    """

    def improve(self, horaire: Horaire, rng: random.Random) -> LocalSearchResult:
        return LocalSearchResult(horaire=horaire, outcome=SolveOutcome.NO_SOLUTION, release=Release(),
                                 statistics=SolverStatistics())

    def improve_focused(self, horaire: Horaire, rng: random.Random, focus: Release) -> LocalSearchResult:
        return self.improve(horaire, rng)


class MiniZincLocalSolver(LocalSolver):
    """Recherche locale par MiniZinc : fixe les employés non libérés et ré-optimise les autres (D11).

    ``adapter`` résout chaque sous-problème. ``feasible_adapter`` (étape 10k, facultatif) le remplace quand
    l'entrée est faisable (``CostBreakdown.is_feasible`` : ni violation structurelle, ni violation de couverture) :
    on y met le modèle de référence, à couverture dure, pour une propagation plus forte que la pénalité du modèle
    assoupli. Les deux adaptateurs partagent la même instance ; chacun garde sa limite d'effort.
    """

    def __init__(
        self,
        instance: ProblemInstance,
        adapter: SolverAdapter,
        neighborhood: Neighborhood,
        evaluator: CostEvaluator,
        feasible_adapter: SolverAdapter | None = None,
    ) -> None:
        self.instance = instance
        self.adapter = adapter
        self.neighborhood = neighborhood
        self.evaluator = evaluator
        self.feasible_adapter = feasible_adapter
        self.feasibility_checker = FeasibilityChecker(instance)

    def adapter_for(self, horaire: Horaire) -> SolverAdapter:
        """L'adaptateur qui ré-optimise ``horaire`` : ``feasible_adapter`` si l'entrée est faisable et qu'il est
        donné, ``adapter`` sinon."""
        if self.feasible_adapter is not None and self.evaluator.evaluate(horaire).is_feasible:
            return self.feasible_adapter
        return self.adapter

    def improve(self, horaire: Horaire, rng: random.Random) -> LocalSearchResult:
        release = self.neighborhood.select(horaire, rng)
        adapter = self.adapter_for(horaire)
        additional_constraints = self.fixing_constraints(horaire, release)
        additional_constraints.extend(self.cost_bound_constraints(horaire, adapter))

        solver_run = adapter.solve(self.instance, additional_constraints)

        return LocalSearchResult(
            horaire=Horaire.from_model_variables(solver_run.variables) if solver_run.outcome.has_solution else horaire,
            outcome=solver_run.outcome,
            release=release,
            statistics=solver_run.statistics,
        )

    def improve_focused(self, horaire: Horaire, rng: random.Random, focus: Release) -> LocalSearchResult:
        """Voisinage imposé (étape 10i) : ``focus``, plus les employés structurellement infaisables (D11), avec la
        contrainte qu'au moins une variable de ``focus`` change.

        Toujours avec ``adapter`` (le modèle assoupli), et sans borne de coût : l'enfant doit quitter l'horaire
        d'entrée, quitte à coûter plus cher, comme l'acceptation de Metropolis d'EDX. Le modèle dur et la borne
        rendraient souvent le sous-problème insatisfiable, puisque l'entrée n'en est plus une solution.
        """
        infeasible = {violation.employee for violation in self.feasibility_checker.violations(horaire)}
        release = Release(
            employees=focus.employees | frozenset(infeasible),
            milestones=focus.milestones,
            activities=focus.activities,
            operator=focus.operator,
        )
        additional_constraints = self.fixing_constraints(horaire, release)
        additional_constraints.extend(self.change_constraints(horaire, focus))

        solver_run = self.adapter.solve(self.instance, additional_constraints)

        return LocalSearchResult(
            horaire=Horaire.from_model_variables(solver_run.variables) if solver_run.outcome.has_solution else horaire,
            outcome=solver_run.outcome,
            release=release,
            statistics=solver_run.statistics,
        )

    @staticmethod
    def change_constraints(horaire: Horaire, focus: Release) -> list[str]:
        """La contrainte « au moins une variable de ``focus`` change de valeur » (aucune si ``focus`` est vide).

        Ordre des termes : celui de ``fixing_constraints`` (employé par employé, jalons puis activités).
        """
        changes: list[str] = []
        for number, schedule in enumerate(horaire.employees, start=ModelIndexing.FIRST_INDEX):
            for name, value in milestone_values(schedule):
                if focus.is_milestone_free(number, name):
                    changes.append(LocalSearchConstraints.CHANGE_MILESTONE.format(
                        variable=name, employee=number, value=value
                    ))
            for block, activity in enumerate(schedule.activities, start=ModelIndexing.FIRST_INDEX):
                if focus.is_activity_free(number, block):
                    changes.append(LocalSearchConstraints.CHANGE_ACTIVITY.format(
                        variable=ModelVariableNames.ACTIVITIES, employee=number, block=block, value=activity
                    ))
        if not changes:
            return []
        return [LocalSearchConstraints.AT_LEAST_ONE_CHANGE.format(
            changes=LocalSearchConstraints.CHANGE_SEPARATOR.join(changes)
        )]

    def fixing_constraints(self, horaire: Horaire, release: Release) -> list[str]:
        """Contraintes MiniZinc qui fixent chaque jalon et chaque activité que ``release`` ne libère pas.

        Ordre : employé par employé, ses cinq jalons (ordre de ``ModelVariableNames.MILESTONES``) puis ses quatre
        activités. Pour une ``Release`` d'employés entiers, c'est exactement le texte d'avant l'étape 10k : les
        trajectoires des exécutions passées restent reproductibles.

        Utilise ``LocalSearchConstraints.FIX_MILESTONE`` et ``FIX_ACTIVITY``, avec les noms de
        ``ModelVariableNames``.
        """
        constraints = []

        for number, schedule in enumerate(horaire.employees, start=ModelIndexing.FIRST_INDEX):
            for name, value in milestone_values(schedule):
                if not release.is_milestone_free(number, name):
                    constraints.append(
                        LocalSearchConstraints.FIX_MILESTONE.format(variable=name, employee=number, value=value)
                    )

            for block, activity in enumerate(schedule.activities, start=ModelIndexing.FIRST_INDEX):
                if not release.is_activity_free(number, block):
                    constraints.append(
                        LocalSearchConstraints.FIX_ACTIVITY.format(
                            variable=ModelVariableNames.ACTIVITIES,
                            employee=number,
                            block=block,
                            value=activity
                        )
                    )

        return constraints

    def cost_bound_constraints(self, horaire: Horaire, adapter: SolverAdapter | None = None) -> list[str]:
        """La borne de coût du sous-problème, sur l'objectif du modèle résolu par ``adapter`` (``self.adapter`` par
        défaut ; D12).

        Une borne n'est sûre que si ``horaire`` est lui-même une solution du sous-problème :
            - modèle assoupli (``model.penalizes_coverage``) : ``cout_penalise ≤ CostEvaluator.total(horaire)``
              dès que ``horaire`` n'a aucune violation structurelle, même s'il viole « au moins 1 » ;
            - modèle de référence : ``cout_total ≤ coût de couverture de horaire`` seulement si ``horaire`` est
              faisable (aucune violation structurelle ni de couverture) ;
            - sinon, aucune borne (liste vide).

        Utilise ``LocalSearchConstraints.COST_BOUND`` et l'objectif du modèle de ``adapter``.
        """
        model = (self.adapter if adapter is None else adapter).model
        breakdown = self.evaluator.evaluate(horaire)
        if model.penalizes_coverage:
            if breakdown.structural_violations == 0:
                return [LocalSearchConstraints.COST_BOUND.format(objective=model.objective, bound=breakdown.total)]
        else:
            if breakdown.is_feasible:
                return [LocalSearchConstraints.COST_BOUND.format(objective=model.objective, bound=breakdown.total)]
        return []
