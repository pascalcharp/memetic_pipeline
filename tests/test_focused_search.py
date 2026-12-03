"""Tests de la recherche locale dans un voisinage imposé (``LocalSolver.improve_focused``) et de son branchement dans
le moteur (``FocusedChild``, étape 10i).

Tests écrits par Claude. Les tests de la classe ``TestImproveFocusedWithCpSat`` appellent MiniZinc (CP-SAT) sur
bench_1 ; les autres n'en ont pas besoin.
"""

import random
import unittest
from collections.abc import Sequence
from unittest import mock

from src.ga.chromosome import BlockEncoding, BlockGenome, Encoding
from src.ga.initialization import RandomBlockInitializer
from src.ga.operators import Crossover, FocusedChild
from src.memetic.config import MemeticConfig
from src.memetic.engine import Memetic
from src.memetic.local_search import (
    FocusNotSupportedError,
    LocalSearchConstraints,
    LocalSearchResult,
    MiniZincLocalSolver,
    Release,
    milestone_values,
)
from src.memetic.solver import ModelVariants, SolveOutcome, SolverRun, SolverStatistics
from src.memetic.termination import GenerationLimit
from src.ga.selection import TournamentSelector, UniformMutableSelector
from src.model.evaluation import CostEvaluator
from src.model.feasibility import FeasibilityChecker
from src.model.horaire import Horaire
from src.model.shift_rules import ModelIndexing, ModelVariableNames
from src.observability.events import IndividualCreated, LocalSearchDone, OffspringCreated, Origins
from src.observability.hub import ObservationHub
from tests.fixtures import (
    FakeConvergenceCriterion,
    FakeLocalSolver,
    FakeMutation,
    FakeRestartPolicy,
    FakeSurvivorSelector,
    synthetic_instance,
)
from tests.test_local_search import (
    DEGENERATE_SHIFT,
    GENEROUS_UNITS,
    SEED,
    SOME_STATISTICS,
    FixedNeighborhood,
    ScriptedAdapter,
    bench,
    bench_1_optimum,
    cp_sat_solver,
    model_variables,
    with_employee,
)

# Le dîner et les activités des blocs 2 et 3 de l'employé 2 : un petit voisinage imposé, sans employé entier.
FOCUS: Release = Release(
    milestones=frozenset({(2, ModelVariableNames.LUNCH)}),
    activities=frozenset({(2, 2), (2, 3)}),
)
FOCUS_VARIABLE_COUNT: int = 3
NEIGHBORHOOD_EMPLOYEES: frozenset[int] = frozenset({3})
BROKEN_EMPLOYEE: int = 1
# Moteur
POPULATION_SIZE: int = 4
CROSSOVER_COUNT: int = 2
MUTATION_COUNT: int = 1
ONE_GENERATION: int = 1
MASTER_SEED: int = 42
FIRST_OPERATOR: str = "Premier"
SECOND_OPERATOR: str = "Second"
ENGINE_FOCUS: Release = Release(milestones=frozenset({(1, ModelVariableNames.START)}))


def focus_values(horaire: Horaire, focus: Release) -> list[int]:
    """Les valeurs des variables de ``focus`` dans ``horaire``, dans un ordre fixe."""
    values: list[int] = []
    for employee, schedule in enumerate(horaire.employees, start=ModelIndexing.FIRST_INDEX):
        for name, value in milestone_values(schedule):
            if focus.is_milestone_free(employee, name):
                values.append(value)
        for block, activity in enumerate(schedule.activities, start=ModelIndexing.FIRST_INDEX):
            if focus.is_activity_free(employee, block):
                values.append(activity)
    return values


class TestChangeConstraints(unittest.TestCase):

    def setUp(self) -> None:
        self.optimum = bench_1_optimum()

    def test_one_disjunction_over_the_focus_variables(self) -> None:
        constraints = MiniZincLocalSolver.change_constraints(self.optimum, FOCUS)
        employee = self.optimum.employees[1]
        changes = [
            LocalSearchConstraints.CHANGE_MILESTONE.format(variable=ModelVariableNames.LUNCH, employee=2,
                                                           value=employee.lunch),
            LocalSearchConstraints.CHANGE_ACTIVITY.format(variable=ModelVariableNames.ACTIVITIES, employee=2, block=2,
                                                          value=employee.activities[1]),
            LocalSearchConstraints.CHANGE_ACTIVITY.format(variable=ModelVariableNames.ACTIVITIES, employee=2, block=3,
                                                          value=employee.activities[2]),
        ]
        expected = LocalSearchConstraints.AT_LEAST_ONE_CHANGE.format(
            changes=LocalSearchConstraints.CHANGE_SEPARATOR.join(changes)
        )
        self.assertEqual(constraints, [expected])

    def test_a_whole_employee_contributes_its_nine_variables(self) -> None:
        constraints = MiniZincLocalSolver.change_constraints(self.optimum, Release.of_employees({1}))
        self.assertEqual(len(constraints), 1)
        self.assertEqual(constraints[0].count("!="), len(milestone_values(self.optimum.employees[0]))
                         + len(self.optimum.employees[0].activities))

    def test_an_empty_focus_gives_no_constraint(self) -> None:
        self.assertEqual(MiniZincLocalSolver.change_constraints(self.optimum, Release()), [])


class TestImproveFocusedWithScriptedAdapter(unittest.TestCase):
    """Ce qui est demandé au solveur ; sans MiniZinc."""

    def setUp(self) -> None:
        self.instance = bench("bench_1")
        self.optimum = bench_1_optimum()
        self.neighborhood = FixedNeighborhood(NEIGHBORHOOD_EMPLOYEES)
        run = SolverRun(SolveOutcome.FEASIBLE, model_variables(self.optimum), None, SOME_STATISTICS)
        self.relaxed = ScriptedAdapter(run, ModelVariants.RELAXED)
        self.reference = ScriptedAdapter(run, ModelVariants.REFERENCE)
        self.solver = MiniZincLocalSolver(self.instance, self.relaxed, self.neighborhood,
                                          CostEvaluator(self.instance), feasible_adapter=self.reference)

    def test_focus_replaces_the_neighborhood_with_the_change_and_no_cost_bound(self) -> None:
        result = self.solver.improve_focused(self.optimum, random.Random(SEED), FOCUS)
        self.assertEqual(self.neighborhood.received_rngs, [])
        self.assertEqual(self.reference.received_constraints, [])
        self.assertEqual(len(self.relaxed.received_constraints), 1)
        expected = (self.solver.fixing_constraints(self.optimum, FOCUS)
                    + MiniZincLocalSolver.change_constraints(self.optimum, FOCUS))
        self.assertEqual(self.relaxed.received_constraints[0], expected)
        self.assertEqual(result.release, FOCUS)
        self.assertEqual(result.statistics, SOME_STATISTICS)

    def test_infeasible_employees_are_freed_but_not_required_to_change(self) -> None:
        broken = with_employee(self.optimum, BROKEN_EMPLOYEE, DEGENERATE_SHIFT)
        result = self.solver.improve_focused(broken, random.Random(SEED), FOCUS)
        self.assertEqual(result.release.employees, frozenset({BROKEN_EMPLOYEE}))
        self.assertEqual(result.release.milestones, FOCUS.milestones)
        self.assertEqual(result.release.activities, FOCUS.activities)
        constraints = self.relaxed.received_constraints[0]
        self.assertIn(MiniZincLocalSolver.change_constraints(broken, FOCUS)[0], constraints)
        self.assertFalse(any(
            constraint.startswith(LocalSearchConstraints.FIX_MILESTONE.split("{")[0])
            and "[" + str(BROKEN_EMPLOYEE) + "]" in constraint
            for constraint in constraints
        ))

    def test_no_solution_returns_the_input(self) -> None:
        self.relaxed.run = SolverRun(SolveOutcome.UNSATISFIABLE, None, None, SOME_STATISTICS)
        result = self.solver.improve_focused(self.optimum, random.Random(SEED), FOCUS)
        self.assertIs(result.horaire, self.optimum)
        self.assertEqual(result.outcome, SolveOutcome.UNSATISFIABLE)

    def test_a_solver_without_focus_support_says_so(self) -> None:
        with self.assertRaises(FocusNotSupportedError) as context:
            FakeLocalSolver().improve_focused(self.optimum, random.Random(SEED), FOCUS)
        self.assertIn(FakeLocalSolver.__name__, str(context.exception))


class TestImproveFocusedWithCpSat(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = bench("bench_1")
        cls.optimum = bench_1_optimum()
        cls.checker = FeasibilityChecker(cls.instance)

    def test_the_optimum_must_leave_its_focus_values(self) -> None:
        solver = cp_sat_solver(self.instance, size=0, units=GENEROUS_UNITS)
        result = solver.improve_focused(self.optimum, random.Random(SEED), FOCUS)
        self.assertTrue(result.outcome.has_solution)
        self.assertNotEqual(focus_values(result.horaire, FOCUS), focus_values(self.optimum, FOCUS))
        for employee, (before, after) in enumerate(zip(self.optimum.employees, result.horaire.employees),
                                                   start=ModelIndexing.FIRST_INDEX):
            if employee not in FOCUS.touched_employees:
                with self.subTest(employee=employee):
                    self.assertEqual(after, before)

    def test_an_infeasible_employee_is_repaired_alongside_the_focus(self) -> None:
        broken = with_employee(self.optimum, BROKEN_EMPLOYEE, DEGENERATE_SHIFT)
        solver = cp_sat_solver(self.instance, size=0, units=GENEROUS_UNITS)
        result = solver.improve_focused(broken, random.Random(SEED), FOCUS)
        self.assertTrue(result.outcome.has_solution)
        self.assertEqual(self.checker.violations(result.horaire), [])
        self.assertNotEqual(focus_values(result.horaire, FOCUS), focus_values(broken, FOCUS))


# ---------------------------------------------------------------------------------------------------------------------
# Moteur
# ---------------------------------------------------------------------------------------------------------------------

class FocusingCrossover(Crossover[BlockGenome]):
    """Faux croisement : rend les parents, le premier avec un voisinage imposé, sous deux noms d'opérateur."""

    @classmethod
    def encoding_type(cls) -> type[Encoding[BlockGenome]]:
        return BlockEncoding

    def parent_count(self) -> int:
        return CROSSOVER_COUNT

    def recombine(self, parents: Sequence[BlockGenome], rng: random.Random) -> tuple[BlockGenome, ...]:
        return tuple(child.genome for child in self.recombine_focused(parents, rng))

    def recombine_focused(
            self, parents: Sequence[BlockGenome], rng: random.Random
    ) -> tuple[FocusedChild[BlockGenome], ...]:
        return (FocusedChild(genome=parents[0], operator=FIRST_OPERATOR, focus=ENGINE_FOCUS),
                FocusedChild(genome=parents[1], operator=SECOND_OPERATOR))


class FocusRecordingSolver(FakeLocalSolver):
    """Faux solveur local qui accepte un voisinage imposé et note chaque appel par voie."""

    def __init__(self) -> None:
        super().__init__()
        self.focused: list[Release] = []
        self.plain_calls: int = 0

    def improve(self, horaire: Horaire, rng: random.Random) -> LocalSearchResult:
        self.plain_calls += 1
        return super().improve(horaire, rng)

    def improve_focused(self, horaire: Horaire, rng: random.Random, focus: Release) -> LocalSearchResult:
        self.focused.append(focus)
        return LocalSearchResult(horaire=horaire, outcome=SolveOutcome.FEASIBLE, release=focus,
                                 statistics=SolverStatistics())


class TestEngineWithFocusedChildren(unittest.TestCase):

    def run_engine(self) -> tuple[FocusRecordingSolver, list]:
        instance = synthetic_instance()
        encoding = BlockEncoding()
        solver = FocusRecordingSolver()
        hub = mock.MagicMock(ObservationHub)
        config = MemeticConfig(
            encoding=encoding,
            initializer=RandomBlockInitializer(instance, encoding),
            parent_selector=TournamentSelector(),
            crossover=FocusingCrossover(),
            mutable_selector=UniformMutableSelector(),
            mutation=FakeMutation(),
            local_solver=solver,
            evaluator=CostEvaluator(instance),
            survivor_selector=FakeSurvivorSelector(),
            convergence=FakeConvergenceCriterion(),
            restart=FakeRestartPolicy(),
            termination=GenerationLimit(ONE_GENERATION),
            population_size=POPULATION_SIZE,
            crossover_count=CROSSOVER_COUNT,
            mutation_count=MUTATION_COUNT,
            master_seed=MASTER_SEED,
            dispatcher=hub,
        )
        Memetic(config).run()
        return solver, [call.args[0] for call in hub.emit.call_args_list]

    def test_focused_children_go_to_improve_focused_and_the_others_to_improve(self) -> None:
        solver, _ = self.run_engine()
        self.assertEqual(solver.focused, [ENGINE_FOCUS] * CROSSOVER_COUNT)
        self.assertEqual(solver.plain_calls, CROSSOVER_COUNT + MUTATION_COUNT)

    def test_events_carry_the_operator_of_each_child(self) -> None:
        _, events = self.run_engine()
        for event_type in (OffspringCreated, LocalSearchDone, IndividualCreated):
            with self.subTest(event=event_type.__name__):
                operators = [event.operator for event in events
                             if isinstance(event, event_type) and event.origin == Origins.CROSSOVER.value]
                self.assertEqual(operators, [FIRST_OPERATOR, SECOND_OPERATOR] * CROSSOVER_COUNT)
                mutation_operators = {event.operator for event in events
                                      if isinstance(event, event_type) and event.origin == Origins.MUTATION.value}
                self.assertEqual(mutation_operators, {FakeMutation.__name__})


if __name__ == "__main__":
    unittest.main()
