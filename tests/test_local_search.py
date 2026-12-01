"""Tests de la recherche locale (src/memetic/local_search.py) — étape 5b, Pascal ; modèle assoupli, étape 5c (D12).

Trois niveaux :
    - contrat du scaffold (interfaces, résultat figé, gabarits des contraintes) ;
    - logique Python sans MiniZinc : voisinage, contraintes de fixation, borne de coût, et ``improve`` avec un
      adaptateur scénarisé (``ScriptedAdapter``) qui rend un ``SolverRun`` choisi d'avance ;
    - résolutions réelles avec CP-SAT sur bench_1 (et bench_5 pour un budget épuisé).

Employés numérotés à partir de 1, comme dans MiniZinc.
"""

import dataclasses
import random
import unittest
import warnings
from collections.abc import Sequence
from typing import Any

import numpy as np
from minizinc.error import MiniZincWarning

from src.memetic.local_search import (
    InvalidNeighborhoodError,
    InvalidReleaseError,
    LocalSearchConstraints,
    LocalSearchError,
    LocalSearchResult,
    LocalSolver,
    MiniZincLocalSolver,
    Neighborhood,
    NeighborhoodDefaults,
    RandomEmployeesNeighborhood,
    Release,
    RepairModes,
    TimeWindowNeighborhood,
    WindowChoices,
    milestone_values,
    window_release,
)
from src.memetic.solver import (
    CpSatAdapter,
    DeterministicTimeLimit,
    EffortLimit,
    ModelObjective,
    ModelVariant,
    ModelVariants,
    SolveOutcome,
    SolverAdapter,
    SolverOptions,
    SolverRun,
    SolverStatistics,
)
from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding
from src.ga.initialization import RandomBlockInitializer
from src.model.evaluation import CostEvaluator, PenaltyWeights
from src.model.feasibility import FeasibilityChecker
from src.model.horaire import Horaire, HoraireEmploye
from src.model.shift_rules import ModelIndexing, ModelVariableNames, ShiftStructure
from src.utils.io import ProblemInstance, load_instance
from tests.fixtures import synthetic_instance
from tests.test_catalog import FEASIBLE_BENCH_3
from tests.test_feasibility import REFERENCE_SHIFT, shift, single
from tests.test_horaire import BENCH_1_OPTIMUM_VARIABLES

INSTANCE_EXTENSION: str = ".json"
SEED: int = 0
OTHER_SEED: int = 1

# Optimum de bench_1, prouvé par CP-SAT (étape 0).
BENCH_1_OPTIMUM: int = 94

# Budget largement suffisant pour bench_1 ; trop faible pour la moindre solution de bench_5 (mesures du 2026-11-08).
GENEROUS_UNITS: float = 5.0
TINY_UNITS: float = 0.5

# Quart trop court d'une période (fin - debut = 26) : structurellement infaisable sur l'instance synthétique.
SHORT_SHIFT: HoraireEmploye = shift(10, 14, 19, 28, 36)

# Quart dont tous les jalons sont hors domaine : infaisable sur toute instance.
DEGENERATE_SHIFT: HoraireEmploye = HoraireEmploye(start=1, break1=1, lunch=1, break2=1, end=1, activities=(1, 1, 1, 1))

# Nombre de tirages pour vérifier qu'un voisinage aléatoire finit par libérer chaque employé.
DRAW_COUNT: int = 200

MILESTONE_VARIABLES: tuple[str, ...] = (
    ModelVariableNames.START,
    ModelVariableNames.BREAK1,
    ModelVariableNames.LUNCH,
    ModelVariableNames.BREAK2,
    ModelVariableNames.END,
)


def bench(name: str) -> ProblemInstance:
    return load_instance(ProjectPaths.DATA_DIR / (name + INSTANCE_EXTENSION))


def bench_1_optimum() -> Horaire:
    return Horaire.from_model_variables(BENCH_1_OPTIMUM_VARIABLES)


def with_employee(horaire: Horaire, employee: int, replacement: HoraireEmploye) -> Horaire:
    """Copie de ``horaire`` où l'employé ``employee`` (à partir de 1) a le quart ``replacement``."""
    employees = list(horaire.employees)
    employees[employee - ModelIndexing.FIRST_INDEX] = replacement
    return Horaire(employees=tuple(employees))


def expected_fixing_constraints(horaire: Horaire, employee: int) -> set[str]:
    """Les neuf contraintes qui fixent l'employé ``employee`` : cinq jalons et quatre activités."""
    employee_shift = horaire.employees[employee - ModelIndexing.FIRST_INDEX]
    milestone_values = (employee_shift.start, employee_shift.break1, employee_shift.lunch,
                        employee_shift.break2, employee_shift.end)
    constraints = {
        LocalSearchConstraints.FIX_MILESTONE.format(variable=variable, employee=employee, value=value)
        for variable, value in zip(MILESTONE_VARIABLES, milestone_values)
    }
    for block, activity in enumerate(employee_shift.activities, start=ModelIndexing.FIRST_INDEX):
        constraints.add(
            LocalSearchConstraints.FIX_ACTIVITY.format(
                variable=ModelVariableNames.ACTIVITIES, employee=employee, block=block, value=activity
            )
        )
    return constraints


def model_variables(horaire: Horaire) -> dict[str, list[Any]]:
    """Variables de ``horaire`` sous la forme de ``SolverRun.variables`` (inverse de ``from_model_variables``)."""
    return {
        ModelVariableNames.START: [employee.start for employee in horaire.employees],
        ModelVariableNames.BREAK1: [employee.break1 for employee in horaire.employees],
        ModelVariableNames.LUNCH: [employee.lunch for employee in horaire.employees],
        ModelVariableNames.BREAK2: [employee.break2 for employee in horaire.employees],
        ModelVariableNames.END: [employee.end for employee in horaire.employees],
        ModelVariableNames.ACTIVITIES: [list(employee.activities) for employee in horaire.employees],
    }


SOME_STATISTICS: SolverStatistics = SolverStatistics(failures=3, propagations=5)


class ScriptedAdapter(SolverAdapter):
    """Adaptateur sans MiniZinc : rend ``run`` à chaque appel et note les contraintes reçues."""

    def __init__(self, run: SolverRun, model: ModelVariant = ModelVariants.RELAXED) -> None:
        # Pas d'appel à super().__init__ : il localiserait MiniZinc.
        self.run = run
        self.model = model
        self.weights = PenaltyWeights()
        self.received_constraints: list[list[str]] = []

    @classmethod
    def solver_id(cls) -> str:
        return "scripted"

    @classmethod
    def supported_limits(cls) -> tuple[type[EffortLimit], ...]:
        return (DeterministicTimeLimit,)

    def solver_arguments(self) -> dict[str, Any]:
        return {}

    def solve(self, instance: ProblemInstance, extra_constraints: Sequence[str] = ()) -> SolverRun:
        self.received_constraints.append(list(extra_constraints))
        return self.run


class FixedNeighborhood(Neighborhood):
    """Voisinage qui libère toujours les mêmes employés et note le générateur reçu."""

    def __init__(self, freed: frozenset[int]) -> None:
        self.freed = freed
        self.received_rngs: list[random.Random] = []

    def select(self, horaire: Horaire, rng: random.Random) -> Release:
        self.received_rngs.append(rng)
        return Release.of_employees(self.freed)


def cp_sat_solver(
        instance: ProblemInstance,
        size: int,
        units: float = GENEROUS_UNITS,
        model: ModelVariant = ModelVariants.RELAXED,
) -> MiniZincLocalSolver:
    return MiniZincLocalSolver(
        instance,
        CpSatAdapter(SolverOptions(limit=DeterministicTimeLimit(units)), model=model),
        RandomEmployeesNeighborhood(instance, size=size),
        CostEvaluator(instance),
    )


# ---------------------------------------------------------------------------------------------------------------------
# Contrat du scaffold
# ---------------------------------------------------------------------------------------------------------------------

class TestScaffoldContract(unittest.TestCase):

    def test_interfaces_are_abstract(self) -> None:
        for interface in (Neighborhood, LocalSolver):
            with self.subTest(interface=interface.__name__):
                with self.assertRaises(TypeError):
                    interface()  # type: ignore[abstract]

    def test_result_is_frozen(self) -> None:
        result = LocalSearchResult(
            horaire=single(REFERENCE_SHIFT),
            outcome=SolveOutcome.OPTIMAL,
            release=Release.of_employees(frozenset({1})),
            statistics=SolverStatistics(),
        )
        with self.assertRaises(dataclasses.FrozenInstanceError):
            result.outcome = SolveOutcome.FEASIBLE  # type: ignore[misc]

    def test_constraint_templates(self) -> None:
        self.assertEqual(
            LocalSearchConstraints.FIX_MILESTONE.format(variable=ModelVariableNames.START, employee=2, value=10),
            "constraint debut[2] = 10;",
        )
        self.assertEqual(
            LocalSearchConstraints.FIX_ACTIVITY.format(variable=ModelVariableNames.ACTIVITIES, employee=2, block=3, value=1),
            "constraint activites[2, 3] = 1;",
        )
        self.assertEqual(
            LocalSearchConstraints.COST_BOUND.format(objective=ModelObjective.TOTAL_COST, bound=94),
            "constraint cout_total <= 94;",
        )


# ---------------------------------------------------------------------------------------------------------------------
# Voisinage
# ---------------------------------------------------------------------------------------------------------------------

class TestRandomEmployeesNeighborhood(unittest.TestCase):
    """Instance synthétique à demande nulle, trois employés ; sans MiniZinc."""

    EMPLOYEE_COUNT: int = 3
    ALL_EMPLOYEES: frozenset[int] = frozenset({1, 2, 3})
    INFEASIBLE_EMPLOYEE: int = 2

    def setUp(self) -> None:
        self.instance = synthetic_instance(self.EMPLOYEE_COUNT)
        self.feasible = Horaire(employees=(REFERENCE_SHIFT,) * self.EMPLOYEE_COUNT)
        self.one_infeasible = with_employee(self.feasible, self.INFEASIBLE_EMPLOYEE, SHORT_SHIFT)

    def select(self, horaire: Horaire, size: int, seed: int = SEED) -> frozenset[int]:
        release = RandomEmployeesNeighborhood(self.instance, size=size).select(horaire, random.Random(seed))
        self.assertEqual((release.milestones, release.activities), (frozenset(), frozenset()))
        return release.employees

    def test_default_size(self) -> None:
        self.assertEqual(RandomEmployeesNeighborhood(self.instance).size, NeighborhoodDefaults.RANDOM_EMPLOYEE_COUNT)

    def test_negative_size_is_rejected(self) -> None:
        with self.assertRaises(InvalidNeighborhoodError) as context:
            RandomEmployeesNeighborhood(self.instance, size=-1)
        self.assertIn("-1", str(context.exception))

    def test_frees_exactly_size_feasible_employees(self) -> None:
        for size in range(self.EMPLOYEE_COUNT + 1):
            with self.subTest(size=size):
                freed = self.select(self.feasible, size)
                self.assertEqual(len(freed), size)
                self.assertLessEqual(freed, self.ALL_EMPLOYEES)

    def test_size_beyond_employee_count_frees_everyone(self) -> None:
        self.assertEqual(self.select(self.feasible, self.EMPLOYEE_COUNT + 5), self.ALL_EMPLOYEES)

    def test_infeasible_employee_is_always_freed(self) -> None:
        self.assertEqual(self.select(self.one_infeasible, 0), frozenset({self.INFEASIBLE_EMPLOYEE}))
        for seed in range(DRAW_COUNT):
            with self.subTest(seed=seed):
                freed = self.select(self.one_infeasible, 1, seed)
                self.assertIn(self.INFEASIBLE_EMPLOYEE, freed)
                # Un employé faisable tiré au hasard, en plus de l'employé infaisable.
                self.assertEqual(len(freed), 2)

    def test_same_seed_same_selection(self) -> None:
        self.assertEqual(self.select(self.feasible, 1, SEED), self.select(self.feasible, 1, SEED))

    def test_every_employee_is_eventually_freed(self) -> None:
        drawn = set()
        for seed in range(DRAW_COUNT):
            drawn |= self.select(self.feasible, 1, seed)
        self.assertEqual(drawn, self.ALL_EMPLOYEES)


# ---------------------------------------------------------------------------------------------------------------------
# Contraintes ajoutées au sous-problème
# ---------------------------------------------------------------------------------------------------------------------

def scripted_solver(instance: ProblemInstance, model: ModelVariant) -> MiniZincLocalSolver:
    """``LocalSolver`` sans MiniZinc, qui résout (en apparence) le modèle ``model``."""
    return MiniZincLocalSolver(
        instance, ScriptedAdapter(SolverRun(SolveOutcome.NO_SOLUTION, None, None, SolverStatistics()), model),
        FixedNeighborhood(frozenset()), CostEvaluator(instance),
    )


def identical_shifts(horaire: Horaire) -> Horaire:
    """Tous les employés reçoivent le quart du premier : structurellement faisable, mais viole « au moins 1 »."""
    return Horaire(employees=(horaire.employees[0],) * horaire.employee_count)


class TestSubproblemConstraints(unittest.TestCase):
    """Contraintes de fixation et borne de coût du modèle de référence, sur l'optimum de bench_1 ; sans MiniZinc."""

    def setUp(self) -> None:
        self.instance = bench("bench_1")
        self.optimum = bench_1_optimum()
        self.solver = scripted_solver(self.instance, ModelVariants.REFERENCE)

    def test_non_freed_employees_are_fixed(self) -> None:
        constraints = self.solver.fixing_constraints(self.optimum, Release.of_employees(frozenset({2})))
        expected = expected_fixing_constraints(self.optimum, 1) | expected_fixing_constraints(self.optimum, 3)
        self.assertEqual(len(constraints), len(expected))
        self.assertEqual(set(constraints), expected)

    def test_nobody_freed_fixes_everyone(self) -> None:
        constraints = self.solver.fixing_constraints(self.optimum, Release.of_employees(frozenset()))
        expected = set().union(*(expected_fixing_constraints(self.optimum, employee) for employee in (1, 2, 3)))
        self.assertEqual(set(constraints), expected)

    def test_everyone_freed_fixes_nothing(self) -> None:
        self.assertEqual(self.solver.fixing_constraints(self.optimum, Release.of_employees(frozenset({1, 2, 3}))), [])

    def test_feasible_input_gets_its_coverage_cost_as_bound(self) -> None:
        expected = LocalSearchConstraints.COST_BOUND.format(objective=ModelObjective.TOTAL_COST, bound=BENCH_1_OPTIMUM)
        self.assertEqual(self.solver.cost_bound_constraints(self.optimum), [expected])

    def test_structurally_infeasible_input_gets_no_bound(self) -> None:
        infeasible = with_employee(self.optimum, 1, DEGENERATE_SHIFT)
        self.assertEqual(self.solver.cost_bound_constraints(infeasible), [])

    def test_coverage_violation_gets_no_bound(self) -> None:
        identical = identical_shifts(self.optimum)
        cost = CostEvaluator(self.instance).evaluate(identical)
        self.assertEqual(cost.structural_violations, 0)
        self.assertGreater(cost.coverage_violations, 0)
        self.assertEqual(self.solver.cost_bound_constraints(identical), [])


class TestRelaxedCostBound(unittest.TestCase):
    """Borne de coût du modèle assoupli (D12) : sur ``cout_penalise``, dès que l'entrée est structurellement
    faisable ; sans MiniZinc."""

    def setUp(self) -> None:
        self.instance = bench("bench_1")
        self.optimum = bench_1_optimum()
        self.evaluator = CostEvaluator(self.instance)
        self.solver = scripted_solver(self.instance, ModelVariants.RELAXED)

    def test_feasible_input_gets_its_total_as_bound(self) -> None:
        expected = LocalSearchConstraints.COST_BOUND.format(objective=ModelObjective.PENALIZED_COST,
                                                            bound=BENCH_1_OPTIMUM)
        self.assertEqual(self.solver.cost_bound_constraints(self.optimum), [expected])

    def test_coverage_violation_gets_its_penalized_total_as_bound(self) -> None:
        identical = identical_shifts(self.optimum)
        cost = self.evaluator.evaluate(identical)
        self.assertEqual(cost.structural_violations, 0)
        self.assertGreater(cost.coverage_violations, 0)
        expected = LocalSearchConstraints.COST_BOUND.format(objective=ModelObjective.PENALIZED_COST, bound=cost.total)
        self.assertEqual(self.solver.cost_bound_constraints(identical), [expected])

    def test_structurally_infeasible_input_gets_no_bound(self) -> None:
        infeasible = with_employee(self.optimum, 1, DEGENERATE_SHIFT)
        self.assertEqual(self.solver.cost_bound_constraints(infeasible), [])


# ---------------------------------------------------------------------------------------------------------------------
# improve, avec un adaptateur scénarisé
# ---------------------------------------------------------------------------------------------------------------------

class TestImproveWithScriptedAdapter(unittest.TestCase):
    """Orchestration de ``improve`` : ce qui est demandé au solveur et ce qui est rendu ; sans MiniZinc."""

    FREED: frozenset[int] = frozenset({2})

    def setUp(self) -> None:
        self.instance = bench("bench_1")
        self.optimum = bench_1_optimum()
        self.neighborhood = FixedNeighborhood(self.FREED)

    def improve(self, run: SolverRun, horaire: Horaire) -> tuple[LocalSearchResult, ScriptedAdapter, MiniZincLocalSolver]:
        adapter = ScriptedAdapter(run)
        solver = MiniZincLocalSolver(self.instance, adapter, self.neighborhood, CostEvaluator(self.instance))
        return solver.improve(horaire, random.Random(SEED)), adapter, solver

    def test_solution_becomes_the_result(self) -> None:
        # Un horaire différent de l'entrée : l'employé 2 reçoit le quart de l'employé 3.
        other = with_employee(self.optimum, 2, self.optimum.employees[2])
        run = SolverRun(SolveOutcome.FEASIBLE, model_variables(other), 100, SOME_STATISTICS)
        result, _, _ = self.improve(run, self.optimum)
        self.assertEqual(result.horaire, other)
        self.assertEqual(result.outcome, SolveOutcome.FEASIBLE)
        self.assertEqual(result.freed_employees, self.FREED)
        self.assertEqual(result.statistics, SOME_STATISTICS)

    def test_no_solution_returns_the_input(self) -> None:
        for outcome in (SolveOutcome.UNSATISFIABLE, SolveOutcome.NO_SOLUTION):
            with self.subTest(outcome=outcome.name):
                result, _, _ = self.improve(SolverRun(outcome, None, None, SOME_STATISTICS), self.optimum)
                self.assertIs(result.horaire, self.optimum)
                self.assertEqual(result.outcome, outcome)
                self.assertEqual(result.freed_employees, self.FREED)
                self.assertEqual(result.statistics, SOME_STATISTICS)

    def test_solver_receives_fixing_constraints_and_bound(self) -> None:
        run = SolverRun(SolveOutcome.OPTIMAL, model_variables(self.optimum), BENCH_1_OPTIMUM, SOME_STATISTICS)
        _, adapter, solver = self.improve(run, self.optimum)
        self.assertEqual(len(adapter.received_constraints), 1)
        expected = solver.fixing_constraints(self.optimum, Release.of_employees(self.FREED)) + solver.cost_bound_constraints(self.optimum)
        self.assertEqual(sorted(adapter.received_constraints[0]), sorted(expected))

    def test_neighborhood_receives_the_generator(self) -> None:
        adapter = ScriptedAdapter(SolverRun(SolveOutcome.NO_SOLUTION, None, None, SOME_STATISTICS))
        solver = MiniZincLocalSolver(self.instance, adapter, self.neighborhood, CostEvaluator(self.instance))
        rng = random.Random(SEED)
        solver.improve(self.optimum, rng)
        self.assertEqual(self.neighborhood.received_rngs, [rng])


class TestHardModelWhenFeasible(unittest.TestCase):
    """Étape 10k : avec un ``feasible_adapter``, une entrée faisable est ré-optimisée par lui (modèle de référence,
    borne sur ``cout_total``) ; une entrée infaisable reste au modèle assoupli. Tests écrits par Claude ; sans
    MiniZinc."""

    FREED: frozenset[int] = frozenset({2})

    def setUp(self) -> None:
        self.instance = bench("bench_1")
        self.optimum = bench_1_optimum()
        run = SolverRun(SolveOutcome.NO_SOLUTION, None, None, SOME_STATISTICS)
        self.relaxed = ScriptedAdapter(run, ModelVariants.RELAXED)
        self.reference = ScriptedAdapter(run, ModelVariants.REFERENCE)
        self.solver = MiniZincLocalSolver(self.instance, self.relaxed, FixedNeighborhood(self.FREED),
                                          CostEvaluator(self.instance), feasible_adapter=self.reference)

    def test_feasible_input_goes_to_the_feasible_adapter_with_the_coverage_bound(self) -> None:
        self.solver.improve(self.optimum, random.Random(SEED))
        self.assertEqual(self.relaxed.received_constraints, [])
        self.assertEqual(len(self.reference.received_constraints), 1)
        bound = LocalSearchConstraints.COST_BOUND.format(objective=ModelObjective.TOTAL_COST, bound=BENCH_1_OPTIMUM)
        expected = self.solver.fixing_constraints(self.optimum, Release.of_employees(self.FREED)) + [bound]
        self.assertEqual(sorted(self.reference.received_constraints[0]), sorted(expected))

    def test_coverage_violation_goes_to_the_relaxed_adapter_with_the_penalized_bound(self) -> None:
        identical = identical_shifts(self.optimum)
        total = CostEvaluator(self.instance).evaluate(identical).total
        self.solver.improve(identical, random.Random(SEED))
        self.assertEqual(self.reference.received_constraints, [])
        bound = LocalSearchConstraints.COST_BOUND.format(objective=ModelObjective.PENALIZED_COST, bound=total)
        self.assertIn(bound, self.relaxed.received_constraints[0])

    def test_structurally_infeasible_input_goes_to_the_relaxed_adapter_without_bound(self) -> None:
        broken = with_employee(self.optimum, 1, DEGENERATE_SHIFT)
        self.solver.improve(broken, random.Random(SEED))
        self.assertEqual(self.reference.received_constraints, [])
        self.assertEqual(len(self.relaxed.received_constraints), 1)
        self.assertFalse(any("<=" in constraint for constraint in self.relaxed.received_constraints[0]))

    def test_adapter_for(self) -> None:
        self.assertIs(self.solver.adapter_for(self.optimum), self.reference)
        self.assertIs(self.solver.adapter_for(identical_shifts(self.optimum)), self.relaxed)

    def test_without_feasible_adapter_feasible_input_stays_relaxed(self) -> None:
        solver = MiniZincLocalSolver(self.instance, self.relaxed, FixedNeighborhood(self.FREED),
                                     CostEvaluator(self.instance))
        solver.improve(self.optimum, random.Random(SEED))
        self.assertEqual(len(self.relaxed.received_constraints), 1)
        self.assertIs(solver.adapter_for(self.optimum), self.relaxed)

    def test_cost_bound_without_adapter_uses_the_main_adapter(self) -> None:
        bound = LocalSearchConstraints.COST_BOUND.format(objective=ModelObjective.PENALIZED_COST, bound=BENCH_1_OPTIMUM)
        self.assertEqual(self.solver.cost_bound_constraints(self.optimum), [bound])


# ---------------------------------------------------------------------------------------------------------------------
# Résolutions réelles avec CP-SAT
# ---------------------------------------------------------------------------------------------------------------------

class TestImproveWithCpSat(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = bench("bench_1")
        cls.optimum = bench_1_optimum()
        cls.evaluator = CostEvaluator(cls.instance)
        cls.checker = FeasibilityChecker(cls.instance)

    def assert_non_freed_unchanged(self, before: Horaire, result: LocalSearchResult) -> None:
        for employee, (old_shift, new_shift) in enumerate(zip(before.employees, result.horaire.employees),
                                                          start=ModelIndexing.FIRST_INDEX):
            if employee not in result.freed_employees:
                with self.subTest(employee=employee):
                    self.assertEqual(new_shift, old_shift)

    def test_feasible_input_is_never_worse(self) -> None:
        result = cp_sat_solver(self.instance, size=1).improve(self.optimum, random.Random(SEED))
        self.assertTrue(result.outcome.has_solution)
        self.assertEqual(len(result.freed_employees), 1)
        self.assert_non_freed_unchanged(self.optimum, result)
        self.assertLessEqual(self.evaluator.evaluate(result.horaire).coverage_cost, BENCH_1_OPTIMUM)

    def test_infeasible_employee_is_repaired(self) -> None:
        broken = with_employee(self.optimum, 1, DEGENERATE_SHIFT)
        result = cp_sat_solver(self.instance, size=0).improve(broken, random.Random(SEED))
        self.assertEqual(result.freed_employees, frozenset({1}))
        self.assertEqual(result.outcome, SolveOutcome.OPTIMAL)
        self.assert_non_freed_unchanged(broken, result)
        self.assertEqual(self.checker.violations(result.horaire), [])
        # Les employés 2 et 3 sont fixés à l'optimum : le meilleur quart pour l'employé 1 redonne l'optimum.
        self.assertEqual(self.evaluator.evaluate(result.horaire).coverage_cost, BENCH_1_OPTIMUM)

    def test_everyone_freed_reaches_the_optimum(self) -> None:
        identical = identical_shifts(self.optimum)
        result = cp_sat_solver(self.instance, size=self.instance.employee_count).improve(identical, random.Random(SEED))
        self.assertEqual(result.freed_employees, frozenset({1, 2, 3}))
        self.assertEqual(result.outcome, SolveOutcome.OPTIMAL)
        cost = self.evaluator.evaluate(result.horaire)
        self.assertTrue(cost.is_feasible)
        self.assertEqual(cost.coverage_cost, BENCH_1_OPTIMUM)

    def test_unsatisfiable_subproblem_returns_the_input(self) -> None:
        # Modèle de référence. Trois quarts identiques, structurellement faisables, mais qui laissent des cellules
        # demandées vides. Avec size = 0, personne n'est libéré : la contrainte « au moins 1 » est alors violée.
        identical = identical_shifts(self.optimum)
        # Toutes les variables étant fixées, MiniZinc détecte l'incohérence dès l'aplatissement et avertit
        # (« model inconsistency detected ») : c'est précisément le cas testé.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", MiniZincWarning)
            solver = cp_sat_solver(self.instance, size=0, model=ModelVariants.REFERENCE)
            result = solver.improve(identical, random.Random(SEED))
        self.assertEqual(result.outcome, SolveOutcome.UNSATISFIABLE)
        self.assertEqual(result.freed_employees, frozenset())
        self.assertIs(result.horaire, identical)

    def test_hard_model_on_feasible_input_is_never_worse_and_repairs_infeasible_ones(self) -> None:
        # Étape 10k : modèle dur sur les faisables (test écrit par Claude). Les deux appels réels.
        relaxed = cp_sat_solver(self.instance, size=1)
        reference = cp_sat_solver(self.instance, size=1, model=ModelVariants.REFERENCE)
        solver = MiniZincLocalSolver(self.instance, relaxed.adapter, relaxed.neighborhood, self.evaluator,
                                     feasible_adapter=reference.adapter)
        result = solver.improve(self.optimum, random.Random(SEED))
        self.assertTrue(result.outcome.has_solution)
        self.assertTrue(self.evaluator.evaluate(result.horaire).is_feasible)
        self.assertLessEqual(self.evaluator.evaluate(result.horaire).total, BENCH_1_OPTIMUM)
        broken = with_employee(self.optimum, 1, DEGENERATE_SHIFT)
        repaired = solver.improve(broken, random.Random(SEED))
        self.assertEqual(self.checker.violations(repaired.horaire), [])

    def test_relaxed_model_accepts_a_coverage_violation_when_nobody_is_freed(self) -> None:
        # Même entrée qu'au test précédent : avec le modèle assoupli, elle est une solution (plus d'UNSAT).
        identical = identical_shifts(self.optimum)
        result = cp_sat_solver(self.instance, size=0).improve(identical, random.Random(SEED))
        self.assertEqual(result.outcome, SolveOutcome.OPTIMAL)
        self.assertEqual(result.horaire, identical)

    def test_relaxed_model_improves_a_coverage_violation_with_two_freed_employees(self) -> None:
        # Le cas des mesures du 2026-11-13 : une entrée qui viole « au moins 1 », deux employés libérés.
        identical = identical_shifts(self.optimum)
        before = self.evaluator.evaluate(identical)
        self.assertGreater(before.coverage_violations, 0)
        result = cp_sat_solver(self.instance, size=2).improve(identical, random.Random(SEED))
        self.assertTrue(result.outcome.has_solution)
        self.assertEqual(len(result.freed_employees), 2)
        self.assert_non_freed_unchanged(identical, result)
        self.assertLessEqual(self.evaluator.evaluate(result.horaire).total, before.total)

    def test_exhausted_budget_returns_the_input(self) -> None:
        instance = bench("bench_5")
        degenerate = Horaire(employees=(DEGENERATE_SHIFT,) * instance.employee_count)
        result = cp_sat_solver(instance, size=0, units=TINY_UNITS).improve(degenerate, random.Random(SEED))
        self.assertEqual(result.outcome, SolveOutcome.NO_SOLUTION)
        self.assertEqual(result.freed_employees, frozenset(range(1, instance.employee_count + 1)))
        self.assertIs(result.horaire, degenerate)

    def test_same_seed_same_result(self) -> None:
        solver = cp_sat_solver(self.instance, size=1)
        first = solver.improve(self.optimum, random.Random(OTHER_SEED))
        second = solver.improve(self.optimum, random.Random(OTHER_SEED))
        self.assertEqual(first.freed_employees, second.freed_employees)
        self.assertEqual(first.horaire, second.horaire)
        self.assertEqual(first.statistics.failures, second.statistics.failures)
        self.assertEqual(first.statistics.propagations, second.statistics.propagations)


# ---------------------------------------------------------------------------------------------------------------------
# Variables libérées (étape 10k)
# ---------------------------------------------------------------------------------------------------------------------

# Libération partielle sur bench_3 : les pauses et le dîner de chaque employé, et les activités des blocs 2 et 3,
# comme le ferait une fenêtre au milieu de la journée.
PARTIAL_MILESTONES: tuple[str, ...] = (ModelVariableNames.BREAK1, ModelVariableNames.LUNCH, ModelVariableNames.BREAK2)
PARTIAL_BLOCKS: tuple[int, ...] = (2, 3)
LUNCH_RELEASE_BLOCK: int = 3
RELEASE_DRAWS: int = 30
VARIABLES_PER_EMPLOYEE: int = len(ModelVariableNames.MILESTONES) + ShiftStructure.ACTIVITIES_PER_SHIFT


def employees_only_constraints(horaire: Horaire, freed: frozenset[int]) -> list[str]:
    """Référence : le texte que produisait ``fixing_constraints`` avant ``Release`` (employés entiers seulement)."""
    constraints = []
    for number, employee_shift in enumerate(horaire.employees, start=ModelIndexing.FIRST_INDEX):
        if number in freed:
            continue
        values = (employee_shift.start, employee_shift.break1, employee_shift.lunch,
                  employee_shift.break2, employee_shift.end)
        for variable, value in zip(MILESTONE_VARIABLES, values):
            constraints.append(LocalSearchConstraints.FIX_MILESTONE.format(variable=variable, employee=number,
                                                                           value=value))
        for block, activity in enumerate(employee_shift.activities, start=ModelIndexing.FIRST_INDEX):
            constraints.append(LocalSearchConstraints.FIX_ACTIVITY.format(
                variable=ModelVariableNames.ACTIVITIES, employee=number, block=block, value=activity
            ))
    return constraints


def partial_release(employee_count: int) -> Release:
    employees = range(ModelIndexing.FIRST_INDEX, employee_count + ModelIndexing.FIRST_INDEX)
    return Release(
        milestones=frozenset((employee, name) for employee in employees for name in PARTIAL_MILESTONES),
        activities=frozenset((employee, block) for employee in employees for block in PARTIAL_BLOCKS),
    )


def lunch_release(employee_count: int) -> Release:
    """Le dîner et l'activité du bloc 3 de chaque employé : 12 variables sur bench_3, un sous-problème que CP-SAT
    résout en quelques centièmes d'unité. ``partial_release`` (30 variables) n'aboutit pas sous 5 unités : mesuré le
    2026-11-29, il faut environ 22 unités pour le résoudre."""
    employees = range(ModelIndexing.FIRST_INDEX, employee_count + ModelIndexing.FIRST_INDEX)
    return Release(
        milestones=frozenset((employee, ModelVariableNames.LUNCH) for employee in employees),
        activities=frozenset((employee, LUNCH_RELEASE_BLOCK) for employee in employees),
    )


class FixedReleaseNeighborhood(Neighborhood):
    """Voisinage qui rend toujours la même ``Release``."""

    def __init__(self, release: Release) -> None:
        self.release = release

    def select(self, horaire: Horaire, rng: random.Random) -> Release:
        return self.release


class TestRelease(unittest.TestCase):
    """La structure ``Release`` seule : domaine, requêtes, taille ; sans MiniZinc."""

    def test_default_frees_nothing(self) -> None:
        release = Release()
        self.assertEqual(release.touched_employees, frozenset())
        self.assertEqual(release.freed_variable_count, 0)
        self.assertFalse(release.is_milestone_free(1, ModelVariableNames.START))
        self.assertFalse(release.is_activity_free(1, 1))

    def test_of_employees_frees_their_nine_variables(self) -> None:
        release = Release.of_employees({2, 3})
        self.assertEqual(release, Release(employees=frozenset({2, 3})))
        for name in ModelVariableNames.MILESTONES:
            self.assertTrue(release.is_milestone_free(2, name))
            self.assertFalse(release.is_milestone_free(1, name))
        for block in range(ModelIndexing.FIRST_INDEX, ShiftStructure.ACTIVITIES_PER_SHIFT + 1):
            self.assertTrue(release.is_activity_free(3, block))
            self.assertFalse(release.is_activity_free(1, block))
        self.assertEqual(release.freed_variable_count, 2 * VARIABLES_PER_EMPLOYEE)

    def test_partial_release_frees_only_the_named_variables(self) -> None:
        release = Release(milestones=frozenset({(1, ModelVariableNames.LUNCH)}), activities=frozenset({(2, 4)}))
        self.assertTrue(release.is_milestone_free(1, ModelVariableNames.LUNCH))
        self.assertFalse(release.is_milestone_free(1, ModelVariableNames.START))
        self.assertFalse(release.is_milestone_free(2, ModelVariableNames.LUNCH))
        self.assertTrue(release.is_activity_free(2, 4))
        self.assertFalse(release.is_activity_free(2, 3))
        self.assertFalse(release.is_activity_free(1, 4))
        self.assertEqual(release.touched_employees, frozenset({1, 2}))
        self.assertEqual(release.employees, frozenset())
        self.assertEqual(release.freed_variable_count, 2)

    def test_pairs_of_a_whole_employee_are_not_counted_twice(self) -> None:
        release = Release(employees=frozenset({1}), milestones=frozenset({(1, ModelVariableNames.END)}),
                          activities=frozenset({(1, 2), (3, 1)}))
        self.assertEqual(release.freed_variable_count, VARIABLES_PER_EMPLOYEE + 1)
        self.assertEqual(release.touched_employees, frozenset({1, 3}))

    def test_invalid_employee_is_rejected_with_its_number(self) -> None:
        invalid = ModelIndexing.FIRST_INDEX - 1
        cases = {
            "employé entier": dict(employees=frozenset({invalid})),
            "jalon": dict(milestones=frozenset({(invalid, ModelVariableNames.START)})),
            "activité": dict(activities=frozenset({(invalid, 1)})),
        }
        for case, arguments in cases.items():
            with self.subTest(case), self.assertRaises(InvalidReleaseError) as raised:
                Release(**arguments)
            self.assertIn(str(invalid), str(raised.exception))

    def test_unknown_milestone_is_rejected_listing_the_known_ones(self) -> None:
        with self.assertRaises(InvalidReleaseError) as raised:
            Release(milestones=frozenset({(1, ModelVariableNames.ACTIVITIES)}))
        self.assertIn(ModelVariableNames.ACTIVITIES, str(raised.exception))
        self.assertIn(ModelVariableNames.LUNCH, str(raised.exception))

    def test_block_outside_the_shift_is_rejected(self) -> None:
        for block in (ModelIndexing.FIRST_INDEX - 1, ShiftStructure.ACTIVITIES_PER_SHIFT + 1):
            with self.subTest(block=block), self.assertRaises(InvalidReleaseError) as raised:
                Release(activities=frozenset({(2, block)}))
            self.assertIn(str(block), str(raised.exception))

    def test_release_is_frozen_and_hashable(self) -> None:
        release = Release.of_employees({1})
        with self.assertRaises(dataclasses.FrozenInstanceError):
            release.employees = frozenset()  # type: ignore[misc]
        self.assertEqual(len({release, Release.of_employees({1})}), 1)

    def test_invalid_release_error_is_a_local_search_error(self) -> None:
        self.assertTrue(issubclass(InvalidReleaseError, LocalSearchError))


class TestPartialFixingConstraints(unittest.TestCase):
    """``fixing_constraints`` avec une ``Release`` ; sans MiniZinc."""

    def setUp(self) -> None:
        self.instance = bench("bench_3")
        self.horaire = Horaire.from_model_variables(FEASIBLE_BENCH_3)
        self.solver = scripted_solver(self.instance, ModelVariants.RELAXED)
        self.everything_fixed = self.solver.fixing_constraints(self.horaire, Release())

    def test_whole_employees_give_exactly_the_text_of_before_in_the_same_order(self) -> None:
        # L'ordre compte : MiniZinc pourrait aplatir autrement un texte permuté, et les trajectoires changeraient.
        rng = random.Random(SEED)
        employees = list(range(ModelIndexing.FIRST_INDEX, self.instance.employee_count + 1))
        for _ in range(RELEASE_DRAWS):
            freed = frozenset(rng.sample(employees, rng.randint(0, len(employees))))
            with self.subTest(freed=sorted(freed)):
                self.assertEqual(self.solver.fixing_constraints(self.horaire, Release.of_employees(freed)),
                                 employees_only_constraints(self.horaire, freed))

    def test_empty_release_fixes_every_variable(self) -> None:
        self.assertEqual(len(self.everything_fixed), self.instance.employee_count * VARIABLES_PER_EMPLOYEE)

    def test_one_free_milestone_removes_only_its_constraint(self) -> None:
        employee, name = 4, ModelVariableNames.LUNCH
        value = self.horaire.employees[employee - ModelIndexing.FIRST_INDEX].lunch
        removed = LocalSearchConstraints.FIX_MILESTONE.format(variable=name, employee=employee, value=value)
        constraints = self.solver.fixing_constraints(self.horaire,
                                                     Release(milestones=frozenset({(employee, name)})))
        self.assertEqual(constraints, [c for c in self.everything_fixed if c != removed])

    def test_one_free_activity_removes_only_its_constraint(self) -> None:
        employee, block = 2, 3
        value = self.horaire.employees[employee - ModelIndexing.FIRST_INDEX].activities[block - 1]
        removed = LocalSearchConstraints.FIX_ACTIVITY.format(variable=ModelVariableNames.ACTIVITIES,
                                                             employee=employee, block=block, value=value)
        constraints = self.solver.fixing_constraints(self.horaire, Release(activities=frozenset({(employee, block)})))
        self.assertEqual(constraints, [c for c in self.everything_fixed if c != removed])

    def test_redundant_pairs_change_nothing(self) -> None:
        whole = Release.of_employees({1})
        redundant = Release(employees=frozenset({1}), milestones=frozenset({(1, ModelVariableNames.START)}),
                            activities=frozenset({(1, 1)}))
        self.assertEqual(self.solver.fixing_constraints(self.horaire, redundant),
                         self.solver.fixing_constraints(self.horaire, whole))

    def test_constraint_count_matches_the_freed_variable_count(self) -> None:
        release = partial_release(self.instance.employee_count)
        constraints = self.solver.fixing_constraints(self.horaire, release)
        self.assertEqual(len(constraints), len(self.everything_fixed) - release.freed_variable_count)

    def test_result_carries_the_release(self) -> None:
        release = partial_release(self.instance.employee_count)
        solver = MiniZincLocalSolver(self.instance, self.solver.adapter, FixedReleaseNeighborhood(release),
                                     CostEvaluator(self.instance))
        result = solver.improve(self.horaire, random.Random(SEED))
        self.assertEqual(result.release, release)
        self.assertEqual(result.freed_employees, frozenset())


class TestPartialReleaseWithCpSat(unittest.TestCase):
    """Libération partielle résolue par CP-SAT sur un horaire faisable de bench_3 (coût 30)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = bench("bench_3")
        cls.horaire = Horaire.from_model_variables(FEASIBLE_BENCH_3)
        cls.evaluator = CostEvaluator(cls.instance)

    def improve(self, release: Release):
        solver = MiniZincLocalSolver(
            self.instance,
            CpSatAdapter(SolverOptions(limit=DeterministicTimeLimit(GENEROUS_UNITS)), model=ModelVariants.RELAXED),
            FixedReleaseNeighborhood(release),
            self.evaluator,
        )
        return solver.improve(self.horaire, random.Random(SEED))

    def test_partial_release_never_worsens_and_keeps_fixed_variables(self) -> None:
        release = lunch_release(self.instance.employee_count)
        result = self.improve(release)
        self.assertTrue(result.outcome.has_solution)
        self.assertLessEqual(self.evaluator.evaluate(result.horaire).total, self.evaluator.evaluate(self.horaire).total)
        for number, (before, after) in enumerate(zip(self.horaire.employees, result.horaire.employees),
                                                 start=ModelIndexing.FIRST_INDEX):
            with self.subTest(employee=number):
                for (name, old), (_, new) in zip(milestone_values(before), milestone_values(after)):
                    if not release.is_milestone_free(number, name):
                        self.assertEqual(new, old, name)
                for block, (old, new) in enumerate(zip(before.activities, after.activities),
                                                   start=ModelIndexing.FIRST_INDEX):
                    if not release.is_activity_free(number, block):
                        self.assertEqual(new, old, block)

    def test_free_search_solves_the_window_release_that_fixed_search_struggles_with(self) -> None:
        # Mesuré le 2026-11-29 : en recherche fixe, ce sous-problème de 30 variables n'a aucune solution sous 5
        # unités ; en recherche libre, CP-SAT en trouve une meilleure que l'entrée (coût 22 contre 30).
        release = partial_release(self.instance.employee_count)
        options = SolverOptions(limit=DeterministicTimeLimit(GENEROUS_UNITS), free_search=True)
        solver = MiniZincLocalSolver(self.instance, CpSatAdapter(options, model=ModelVariants.RELAXED),
                                     FixedReleaseNeighborhood(release), self.evaluator)
        result = solver.improve(self.horaire, random.Random(SEED))
        self.assertTrue(result.outcome.has_solution)
        self.assertLessEqual(self.evaluator.evaluate(result.horaire).total, self.evaluator.evaluate(self.horaire).total)

    def test_empty_release_returns_the_input(self) -> None:
        result = self.improve(Release())
        self.assertTrue(result.outcome.has_solution)
        self.assertEqual(result.horaire, self.horaire)


# ---------------------------------------------------------------------------------------------------------------------
# Fenêtre temporelle (étape 10k ; tests écrits par Claude)
# ---------------------------------------------------------------------------------------------------------------------

WINDOW_TARGET: int = 16
REPAIR_SIZE: int = 2
WINDOW_DRAWS: int = 60
# Cible qu'aucune fenêtre ne peut respecter au milieu de la journée de bench_3, où tous les employés travaillent.
TINY_TARGET: int = 1


def uncovered_bench_3_schedule(instance: ProblemInstance) -> Horaire:
    """Un horaire aléatoire structurellement faisable de bench_3, avec des cellules découvertes."""
    encoding = BlockEncoding()
    initializer = RandomBlockInitializer(instance, encoding)
    rng = random.Random(SEED)
    evaluator = CostEvaluator(instance)
    while True:
        horaire = encoding.decode(initializer.random_genome(rng))
        cost = evaluator.evaluate(horaire)
        if cost.structural_violations == 0 and (cost.coverage_violations > 0 or cost.quasi_hard_cells > 0):
            return horaire


class TestTimeWindowNeighborhood(unittest.TestCase):
    """``TimeWindowNeighborhood`` sans MiniZinc, sur bench_3 : fenêtre à taille contrôlée, replis de réparation."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = bench("bench_3")
        cls.feasible = Horaire.from_model_variables(FEASIBLE_BENCH_3)
        cls.uncovered = uncovered_bench_3_schedule(cls.instance)

    def neighborhood(self, target: int = WINDOW_TARGET) -> TimeWindowNeighborhood:
        return TimeWindowNeighborhood(self.instance, target_variables=target, repair_size=REPAIR_SIZE)

    def test_defaults_come_from_the_calibration(self) -> None:
        neighborhood = TimeWindowNeighborhood(self.instance)
        self.assertEqual(neighborhood.target_variables, NeighborhoodDefaults.WINDOW_TARGET_VARIABLES)
        self.assertEqual(neighborhood.repair.size, NeighborhoodDefaults.RANDOM_EMPLOYEE_COUNT)

    def test_target_below_one_is_rejected_with_the_value_in_the_message(self) -> None:
        with self.assertRaises(InvalidNeighborhoodError) as raised:
            TimeWindowNeighborhood(self.instance, target_variables=0)
        self.assertIn("0", str(raised.exception))

    def test_negative_repair_size_is_rejected(self) -> None:
        with self.assertRaises(InvalidNeighborhoodError):
            TimeWindowNeighborhood(self.instance, repair_size=-1)

    def test_covered_schedule_does_not_need_repair_and_uncovered_one_does(self) -> None:
        neighborhood = self.neighborhood()
        self.assertFalse(neighborhood.needs_repair(self.feasible))
        self.assertTrue(neighborhood.needs_repair(self.uncovered))

    def test_covered_schedule_gets_a_partial_release_within_the_target(self) -> None:
        neighborhood = self.neighborhood()
        rng = random.Random(SEED)
        for _ in range(WINDOW_DRAWS):
            release = neighborhood.select(self.feasible, rng)
            with self.subTest(release=release):
                self.assertEqual(release.employees, frozenset())
                self.assertGreaterEqual(release.freed_variable_count, 1)
                self.assertLessEqual(release.freed_variable_count, WINDOW_TARGET)

    def test_window_is_the_largest_centered_window_within_the_target(self) -> None:
        neighborhood = self.neighborhood()
        useful_width = self.instance.last_useful_period - self.instance.first_useful_period + 1
        for center in range(self.instance.first_useful_period, self.instance.last_useful_period + 1):
            release = neighborhood.window_around(self.feasible, center)
            if release is None:
                continue
            sizes = [window_release(self.feasible, *neighborhood.centered_window(center, width)).freed_variable_count
                     for width in range(1, useful_width + 1)]
            with self.subTest(center=center):
                self.assertEqual(release.freed_variable_count, max(size for size in sizes if size <= WINDOW_TARGET))

    def test_centered_windows_are_clipped_to_the_useful_range(self) -> None:
        neighborhood = self.neighborhood()
        first, last = self.instance.first_useful_period, self.instance.last_useful_period
        self.assertEqual(neighborhood.centered_window(first, 5), (first, first + 2))
        self.assertEqual(neighborhood.centered_window(last, 4), (last - 1, last))
        self.assertEqual(neighborhood.centered_window(20, 5), (18, 22))

    def test_uncovered_schedule_is_repaired_with_whole_employees(self) -> None:
        release = self.neighborhood().select(self.uncovered, random.Random(SEED))
        self.assertEqual(len(release.employees), REPAIR_SIZE)
        self.assertEqual(release.milestones, frozenset())
        self.assertEqual(release.activities, frozenset())

    def test_structurally_infeasible_employee_is_freed_whole(self) -> None:
        horaire = with_employee(self.feasible, 1, DEGENERATE_SHIFT)
        release = self.neighborhood().select(horaire, random.Random(SEED))
        self.assertIn(1, release.employees)
        self.assertEqual(release.milestones, frozenset())

    def test_repair_draws_the_same_employees_as_the_employee_neighborhood(self) -> None:
        expected = RandomEmployeesNeighborhood(self.instance, size=REPAIR_SIZE).select(self.uncovered,
                                                                                      random.Random(OTHER_SEED))
        self.assertEqual(self.neighborhood().select(self.uncovered, random.Random(OTHER_SEED)), expected)

    def test_target_too_small_for_the_middle_of_the_day_falls_back_to_employees(self) -> None:
        neighborhood = self.neighborhood(TINY_TARGET)
        middle = (self.instance.first_useful_period + self.instance.last_useful_period) // 2
        self.assertIsNone(neighborhood.window_around(self.feasible, middle))
        rng = random.Random(SEED)
        releases = [neighborhood.select(self.feasible, rng) for _ in range(WINDOW_DRAWS)]
        for release in releases:
            with self.subTest(release=release):
                whole = len(release.employees) == REPAIR_SIZE and release.freed_variable_count == REPAIR_SIZE * VARIABLES_PER_EMPLOYEE
                self.assertTrue(whole or release.freed_variable_count <= TINY_TARGET)
        self.assertTrue(any(release.employees for release in releases))

    def test_same_rng_state_gives_the_same_release_and_input_is_not_modified(self) -> None:
        before = dataclasses.replace(self.feasible)
        neighborhood = self.neighborhood()
        first = neighborhood.select(self.feasible, random.Random(SEED))
        self.assertEqual(first, neighborhood.select(self.feasible, random.Random(SEED)))
        self.assertEqual(self.feasible, before)


class TestCoverageGuidedWindow(unittest.TestCase):
    """Variantes guidées par la couverture de ``TimeWindowNeighborhood`` (étape 10k, stratégie hybride, étape 1 ;
    tests écrits par Claude), sur bench_3, sans MiniZinc."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = bench("bench_3")
        cls.evaluator = CostEvaluator(cls.instance)
        cls.feasible = Horaire.from_model_variables(FEASIBLE_BENCH_3)
        cls.uncovered = uncovered_bench_3_schedule(cls.instance)

    def neighborhood(self, repair: str = RepairModes.TARGETED_WINDOW,
                     window_choice: str = WindowChoices.UNIFORM) -> TimeWindowNeighborhood:
        return TimeWindowNeighborhood(self.instance, target_variables=WINDOW_TARGET, repair_size=REPAIR_SIZE,
                                      repair=repair, window_choice=window_choice)

    def test_unknown_modes_are_rejected_naming_the_value_and_the_known_ones(self) -> None:
        for arguments, value, known in (({"repair": "magique"}, "magique", RepairModes.TARGETED_WINDOW),
                                        ({"window_choice": "au_pif"}, "au_pif", WindowChoices.COST_WEIGHTED)):
            with self.subTest(arguments=arguments):
                with self.assertRaises(InvalidNeighborhoodError) as raised:
                    TimeWindowNeighborhood(self.instance, **arguments)
                self.assertIn(value, str(raised.exception))
                self.assertIn(known, str(raised.exception))

    def test_defaults_keep_the_original_behaviour(self) -> None:
        default = TimeWindowNeighborhood(self.instance, target_variables=WINDOW_TARGET, repair_size=REPAIR_SIZE)
        explicit = self.neighborhood(RepairModes.EMPLOYEES, WindowChoices.UNIFORM)
        for horaire in (self.feasible, self.uncovered):
            with self.subTest(horaire=horaire is self.feasible):
                self.assertEqual(default.select(horaire, random.Random(SEED)),
                                 explicit.select(horaire, random.Random(SEED)))

    def test_targeted_repair_frees_a_window_around_an_uncovered_cell(self) -> None:
        neighborhood = self.neighborhood()
        uncovered_periods = {int(period) + ModelIndexing.FIRST_INDEX
                             for period in np.nonzero(self.evaluator.uncovered_cells(self.uncovered))[0]}
        rng = random.Random(SEED)
        for _ in range(WINDOW_DRAWS):
            release = neighborhood.select(self.uncovered, rng)
            with self.subTest(release=release):
                self.assertEqual(release.employees, frozenset())
                self.assertLessEqual(release.freed_variable_count, neighborhood.repair_target_variables)
                self.assertTrue(any(release == neighborhood.window_around(self.uncovered, period,
                                                                          neighborhood.repair_target_variables)
                                    for period in uncovered_periods))

    def test_targeted_repair_varies_the_cell(self) -> None:
        neighborhood = self.neighborhood()
        rng = random.Random(SEED)
        self.assertGreater(len({neighborhood.select(self.uncovered, rng) for _ in range(WINDOW_DRAWS)}), 1)

    def test_targeted_repair_keeps_whole_employees_for_structural_violations(self) -> None:
        horaire = with_employee(self.feasible, 1, DEGENERATE_SHIFT)
        release = self.neighborhood().select(horaire, random.Random(SEED))
        self.assertIn(1, release.employees)

    def test_targeted_repair_falls_back_to_employees_when_no_window_fits(self) -> None:
        neighborhood = TimeWindowNeighborhood(self.instance, target_variables=TINY_TARGET, repair_size=REPAIR_SIZE,
                                              repair=RepairModes.TARGETED_WINDOW, repair_target_variables=TINY_TARGET)
        rng = random.Random(SEED)
        releases = [neighborhood.select(self.uncovered, rng) for _ in range(WINDOW_DRAWS)]
        self.assertTrue(any(len(release.employees) == REPAIR_SIZE for release in releases))
        for release in releases:
            self.assertTrue(release.employees or release.freed_variable_count <= TINY_TARGET)

    def test_covered_schedule_is_unaffected_by_the_repair_mode(self) -> None:
        self.assertEqual(self.neighborhood(RepairModes.TARGETED_WINDOW).select(self.feasible, random.Random(SEED)),
                         self.neighborhood(RepairModes.EMPLOYEES).select(self.feasible, random.Random(SEED)))

    def test_repair_target_defaults_to_the_calibrated_value(self) -> None:
        self.assertEqual(self.neighborhood().repair_target_variables, NeighborhoodDefaults.REPAIR_TARGET_VARIABLES)

    def test_repair_target_bounds_the_repair_windows_only(self) -> None:
        small = TINY_TARGET + 5
        neighborhood = TimeWindowNeighborhood(self.instance, target_variables=WINDOW_TARGET, repair_size=REPAIR_SIZE,
                                              repair=RepairModes.TARGETED_WINDOW, repair_target_variables=small)
        rng = random.Random(SEED)
        for _ in range(WINDOW_DRAWS):
            release = neighborhood.select(self.uncovered, rng)
            self.assertTrue(release.employees or release.freed_variable_count <= small)
        covered = [neighborhood.select(self.feasible, rng).freed_variable_count for _ in range(WINDOW_DRAWS)]
        self.assertGreater(max(covered), small)

    def test_repair_target_below_one_is_rejected(self) -> None:
        with self.assertRaises(InvalidNeighborhoodError):
            TimeWindowNeighborhood(self.instance, repair_target_variables=0)

    def test_cost_weighted_centers_follow_the_period_costs(self) -> None:
        neighborhood = self.neighborhood(window_choice=WindowChoices.COST_WEIGHTED)
        costs = self.evaluator.period_costs(self.feasible)
        first, last = self.instance.first_useful_period, self.instance.last_useful_period
        useful = costs[first - ModelIndexing.FIRST_INDEX:last]
        costly = {period for period in range(first, last + 1)
                  if costs[period - ModelIndexing.FIRST_INDEX] > useful.mean()}
        rng = random.Random(SEED)
        centers = [neighborhood.choose_center(self.feasible, rng) for _ in range(DRAW_COUNT * 5)]
        for center in centers:
            self.assertTrue(first <= center <= last)
        share_costly = sum(center in costly for center in centers) / len(centers)
        share_expected_uniform = len(costly) / (last - first + 1)
        self.assertGreater(share_costly, share_expected_uniform)

    def test_cost_weighted_floor_keeps_every_useful_period_possible(self) -> None:
        neighborhood = self.neighborhood(window_choice=WindowChoices.COST_WEIGHTED)
        rng = random.Random(SEED)
        centers = {neighborhood.choose_center(self.feasible, rng) for _ in range(DRAW_COUNT * 25)}
        self.assertEqual(centers, set(range(self.instance.first_useful_period,
                                            self.instance.last_useful_period + 1)))

    def test_cost_weighted_windows_stay_within_the_target(self) -> None:
        neighborhood = self.neighborhood(window_choice=WindowChoices.COST_WEIGHTED)
        rng = random.Random(SEED)
        for _ in range(WINDOW_DRAWS):
            release = neighborhood.select(self.feasible, rng)
            self.assertEqual(release.employees, frozenset())
            self.assertLessEqual(release.freed_variable_count, WINDOW_TARGET)


class TestTimeWindowWithCpSat(unittest.TestCase):
    """La fenêtre résolue par CP-SAT en recherche libre sur l'horaire faisable de bench_3 (coût 30)."""

    def test_targeted_repair_never_worsens_an_uncovered_schedule(self) -> None:
        # Étape 10k, réparation guidée : une fenêtre centrée sur une cellule découverte, résolue en recherche libre.
        instance = bench("bench_3")
        horaire = uncovered_bench_3_schedule(instance)
        evaluator = CostEvaluator(instance)
        options = SolverOptions(limit=DeterministicTimeLimit(GENEROUS_UNITS), free_search=True)
        neighborhood = TimeWindowNeighborhood(instance, repair=RepairModes.TARGETED_WINDOW)
        solver = MiniZincLocalSolver(instance, CpSatAdapter(options, model=ModelVariants.RELAXED), neighborhood,
                                     evaluator)
        result = solver.improve(horaire, random.Random(SEED))
        self.assertEqual(result.release.employees, frozenset())
        self.assertLessEqual(evaluator.evaluate(result.horaire).total, evaluator.evaluate(horaire).total)

    def test_window_search_never_worsens_a_covered_schedule(self) -> None:
        instance = bench("bench_3")
        horaire = Horaire.from_model_variables(FEASIBLE_BENCH_3)
        evaluator = CostEvaluator(instance)
        options = SolverOptions(limit=DeterministicTimeLimit(GENEROUS_UNITS), free_search=True)
        solver = MiniZincLocalSolver(instance, CpSatAdapter(options, model=ModelVariants.RELAXED),
                                     TimeWindowNeighborhood(instance), evaluator)
        result = solver.improve(horaire, random.Random(SEED))
        self.assertTrue(result.outcome.has_solution)
        self.assertEqual(result.release.employees, frozenset())
        self.assertLessEqual(result.release.freed_variable_count, NeighborhoodDefaults.WINDOW_TARGET_VARIABLES)
        self.assertLessEqual(evaluator.evaluate(result.horaire).total, evaluator.evaluate(horaire).total)


if __name__ == "__main__":
    unittest.main()
