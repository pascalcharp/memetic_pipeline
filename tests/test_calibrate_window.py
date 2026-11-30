"""Tests de la calibration de la fenêtre temporelle (étape 10k) : ``experiments/drivers/calibrate_window.py`` et
``experiments/analysis/analyze_window_calibration.py``.

Tests écrits par Claude. Sans MiniZinc : variables libérées par une fenêtre, placement des fenêtres, construction
des cas, tableaux de l'analyse. ``window_release`` et ``activity_blocks`` sont dans ``src/memetic/local_search.py``
depuis l'étape de la fenêtre ; leurs tests restent ici. Avec MiniZinc et CP-SAT (``TestCaseRunner``, moins d'une seconde) : un appel sur un
optimum local de bench_3.
"""

import random
import unittest

from experiments.analysis.analyze_window_calibration import (
    bin_label,
    improvement_table,
    repair_table,
    report,
    selector,
    summarize,
    uncovered_cells,
)
from experiments.drivers.calibrate_window import (
    CalibrationDefaults,
    CalibrationKeys,
    CaseRunner,
    ReleaseLabels,
    ScheduleKinds,
    build_cases,
    random_window,
    run_cases,
    schedule_from_results,
)
from src.config import ProjectPaths
from src.memetic.local_search import Release, activity_blocks, window_release
from src.memetic.solver import SolveOutcome
from src.model.evaluation import EvaluationDefaults
from src.model.horaire import Horaire, HoraireEmploye
from src.model.shift_rules import ModelVariableNames, ShiftStructure
from tests.test_local_search import bench

# Un quart écrit à la main : blocs (5, 11), (13, 19), (24, 29), (31, 38).
SHIFT: HoraireEmploye = HoraireEmploye(start=5, break1=12, lunch=20, break2=30, end=38, activities=(1, 1, 1, 1))
LATE_SHIFT: HoraireEmploye = HoraireEmploye(start=15, break1=22, lunch=30, break2=40, end=48, activities=(1, 1, 1, 1))
VARIABLES_PER_EMPLOYEE: int = len(ModelVariableNames.MILESTONES) + ShiftStructure.ACTIVITIES_PER_SHIFT
SEED: int = 7
LIMIT: float = 5.0
PENALTY: int = EvaluationDefaults.COVERAGE_VIOLATION_PENALTY
SOURCE_FILES = sorted(ProjectPaths.EXPERIMENT_RESULTS_DIR.glob(CalibrationDefaults.SOURCE_GLOB))
BENCH_3_EMPLOYEES: int = 6


def row(label: str = "w=4", kind: str = ScheduleKinds.OPTIMUM, freed: int = 10, outcome: str = "optimal",
        before: int = 30, after: int = 30, time: float | None = 0.5) -> dict:
    """Une ligne de résultats écrite à la main."""
    return {
        CalibrationKeys.KIND: kind, CalibrationKeys.INDEX: 0, CalibrationKeys.LABEL: label,
        CalibrationKeys.FREED: freed, CalibrationKeys.OUTCOME: outcome,
        CalibrationKeys.COST_BEFORE: before, CalibrationKeys.COST_AFTER: after,
        CalibrationKeys.FEASIBLE_BEFORE: True, CalibrationKeys.FEASIBLE_AFTER: True,
        CalibrationKeys.DETERMINISTIC_TIME: time, CalibrationKeys.PROPAGATIONS: None,
    }


class TestWindowRelease(unittest.TestCase):
    """Une fenêtre libère les jalons qui tombent dedans et les activités des blocs qui la chevauchent."""

    def test_blocks_are_the_intervals_between_milestones(self) -> None:
        self.assertEqual(activity_blocks(SHIFT), ((5, 11), (13, 19), (24, 29), (31, 38)))

    def test_window_on_a_break_frees_only_that_milestone(self) -> None:
        release = window_release(Horaire(employees=(SHIFT,)), 12, 12)
        self.assertEqual(release.milestones, frozenset({(1, ModelVariableNames.BREAK1)}))
        self.assertEqual(release.activities, frozenset())
        self.assertEqual(release.employees, frozenset())

    def test_window_across_a_break_frees_both_neighbouring_blocks(self) -> None:
        release = window_release(Horaire(employees=(SHIFT,)), 10, 14)
        self.assertEqual(release.milestones, frozenset({(1, ModelVariableNames.BREAK1)}))
        self.assertEqual(release.activities, frozenset({(1, 1), (1, 2)}))
        self.assertEqual(release.freed_variable_count, 3)

    def test_window_inside_the_lunch_frees_the_lunch_milestone_only_at_its_start(self) -> None:
        # Le dîner occupe 20 à 23 : la fenêtre (21, 23) ne contient ni jalon ni activité.
        self.assertEqual(window_release(Horaire(employees=(SHIFT,)), 21, 23).freed_variable_count, 0)

    def test_window_covering_the_shift_frees_all_its_variables(self) -> None:
        release = window_release(Horaire(employees=(SHIFT,)), 1, 48)
        self.assertEqual(release.freed_variable_count, VARIABLES_PER_EMPLOYEE)

    def test_window_outside_the_shift_frees_nothing(self) -> None:
        self.assertEqual(window_release(Horaire(employees=(SHIFT,)), 40, 48), Release())

    def test_each_employee_is_handled_separately(self) -> None:
        # Second quart : bloc 3 = (34, 39), pause en 40, bloc 4 = (41, 48), hors de la fenêtre.
        release = window_release(Horaire(employees=(SHIFT, LATE_SHIFT)), 36, 40)
        self.assertEqual(release.milestones, frozenset({(1, ModelVariableNames.END), (2, ModelVariableNames.BREAK2)}))
        self.assertEqual(release.activities, frozenset({(1, 4), (2, 3)}))


class TestRandomWindow(unittest.TestCase):
    """Placement : début uniforme dans [premier − largeur + 1, dernier], puis coupe à la plage utile."""

    def test_windows_stay_in_the_useful_range_and_are_never_wider_than_asked(self) -> None:
        rng = random.Random(SEED)
        for width in (1, 4, 30, 60):
            for _ in range(200):
                first, last = random_window(width, 3, 40, rng)
                with self.subTest(width=width, window=(first, last)):
                    self.assertGreaterEqual(first, 3)
                    self.assertLessEqual(last, 40)
                    self.assertLessEqual(first, last)
                    self.assertLessEqual(last - first + 1, width)

    def test_border_periods_are_reached(self) -> None:
        rng = random.Random(SEED)
        windows = [random_window(4, 3, 40, rng) for _ in range(500)]
        self.assertIn(3, [first for first, _ in windows])
        self.assertIn(40, [last for _, last in windows])


@unittest.skipUnless(SOURCE_FILES, "résultats de bench3_base_budget absents")
class TestBuildCases(unittest.TestCase):
    """Les cas de la calibration, construits à partir des meilleurs horaires de bench3_base_budget."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = bench(CalibrationDefaults.INSTANCE)
        cls.optima = [schedule_from_results(path) for path in SOURCE_FILES[:2]]

    def cases(self, seed: int = SEED) -> list:
        return build_cases(self.instance, self.optima, (2, 10), (1, 3), seed)

    def test_best_schedule_is_read_from_a_results_file(self) -> None:
        self.assertEqual(self.optima[0].employee_count, BENCH_3_EMPLOYEES)

    def test_every_schedule_kind_gets_every_window_and_employee_count(self) -> None:
        cases = self.cases()
        self.assertEqual(len(cases), len(self.optima) * 3 * 4)
        labels = {(case.kind, case.label) for case in cases}
        for kind in (ScheduleKinds.OPTIMUM, ScheduleKinds.MUTANT, ScheduleKinds.CHILD):
            for label in ("w=2", "w=10", "k=1", "k=3"):
                self.assertIn((kind, label), labels)

    def test_optimum_cases_start_from_the_optimum_itself(self) -> None:
        for case in self.cases():
            if case.kind == ScheduleKinds.OPTIMUM:
                self.assertEqual(case.horaire, self.optima[case.index])

    def test_employee_releases_free_whole_employees(self) -> None:
        for case in self.cases():
            if case.label.startswith(ReleaseLabels.EMPLOYEES_PREFIX):
                count = int(case.label.removeprefix(ReleaseLabels.EMPLOYEES_PREFIX))
                self.assertEqual(case.release.freed_variable_count, count * VARIABLES_PER_EMPLOYEE)

    def test_same_seed_gives_the_same_cases(self) -> None:
        self.assertEqual(self.cases(), self.cases())
        self.assertNotEqual(self.cases(SEED), self.cases(SEED + 1))


class TestAnalysis(unittest.TestCase):
    """Tableaux de l'analyse, sur des lignes écrites à la main."""

    def test_uncovered_cells_are_read_from_the_total_cost(self) -> None:
        self.assertEqual(uncovered_cells(30), 0)
        self.assertEqual(uncovered_cells(3 * PENALTY + 42), 3)

    def test_bin_labels(self) -> None:
        self.assertEqual(bin_label(9, 9), "9")
        self.assertEqual(bin_label(10, 12), "10-12")

    def test_summary_rates_and_times(self) -> None:
        rows = [row(outcome="optimal", before=30, after=25, time=1.0),
                row(outcome="feasible", before=30, after=30, time=LIMIT),
                row(outcome="optimal", before=30, after=30, time=None)]
        summary = summarize(rows, LIMIT)
        self.assertEqual(summary.calls, 3)
        self.assertAlmostEqual(summary.optimal_rate, 2 / 3)
        self.assertAlmostEqual(summary.improved_rate, 1 / 3)
        self.assertAlmostEqual(summary.capped_rate, 1 / 3)
        self.assertEqual(summary.median_time, 1.0)
        self.assertAlmostEqual(summary.mean_time, 2.0)

    def test_selector_filters_family_and_kind(self) -> None:
        select = selector(ReleaseLabels.WINDOW_PREFIX, ScheduleKinds.MUTANT)
        self.assertTrue(select(row(label="w=4", kind=ScheduleKinds.MUTANT)))
        self.assertFalse(select(row(label="k=1", kind=ScheduleKinds.MUTANT)))
        self.assertFalse(select(row(label="w=4", kind=ScheduleKinds.OPTIMUM)))

    def test_improvement_table_ignores_schedules_with_uncovered_cells(self) -> None:
        rows = [row(freed=10, before=30, after=20), row(freed=11, before=30, after=30),
                row(freed=10, before=2 * PENALTY, after=30)]
        table = improvement_table(rows, selector(ReleaseLabels.WINDOW_PREFIX))
        self.assertEqual(table[2:], ["| 10-12 | 2 | 5.00 | 10 | 0.500 |"])

    def test_repair_table_counts_cells_and_repaired_schedules(self) -> None:
        rows = [row(freed=20, before=4 * PENALTY + 10, after=40), row(freed=18, before=2 * PENALTY, after=PENALTY),
                row(freed=19, before=30, after=30)]
        table = repair_table(rows, selector(ReleaseLabels.WINDOW_PREFIX))
        self.assertEqual(table[2:], ["| 17-20 | 2 | 3.0 | 1 | 2.50 |"])

    def test_report_has_every_section(self) -> None:
        document = {CalibrationKeys.DETERMINISTIC_TIME_UNITS: LIMIT,
                    CalibrationKeys.ROWS: [row(), row(label="k=1", freed=9, before=PENALTY)]}
        text = report(document)
        self.assertEqual(text.count("### Effort et issue"), 6)
        self.assertIn("### Amélioration", text)
        self.assertIn("### Réparation", text)


@unittest.skipUnless(SOURCE_FILES, "résultats de bench3_base_budget absents")
class TestCaseRunner(unittest.TestCase):
    """Un vrai appel à CP-SAT en recherche libre sur un optimum local de bench_3."""

    def test_small_window_is_solved_to_optimality_without_loss(self) -> None:
        instance = bench(CalibrationDefaults.INSTANCE)
        optima = [schedule_from_results(SOURCE_FILES[0])]
        cases = [case for case in build_cases(instance, optima, (6,), (), SEED) if case.kind == ScheduleKinds.OPTIMUM]
        rows = run_cases(CaseRunner(instance, LIMIT), cases, workers=1)
        (result,) = rows
        self.assertEqual(result[CalibrationKeys.OUTCOME], SolveOutcome.OPTIMAL.value)
        self.assertLessEqual(result[CalibrationKeys.COST_AFTER], result[CalibrationKeys.COST_BEFORE])
        self.assertEqual(result[CalibrationKeys.FREED], cases[0].release.freed_variable_count)
        self.assertGreater(result[CalibrationKeys.DETERMINISTIC_TIME], 0.0)


if __name__ == "__main__":
    unittest.main()
