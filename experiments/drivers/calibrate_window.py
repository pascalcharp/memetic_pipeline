"""Calibration de la fenêtre temporelle sur bench_3 (étape 10k) : effort et réussite selon la taille du sous-problème.

Usage, depuis la racine du dépôt :

    python -m experiments.drivers.calibrate_window [--output CHEMIN] [--limit 5.0] [--workers 8]

Les horaires de départ sont les meilleurs horaires de la série ``bench3_base_budget`` (21 graines), sous trois formes :
    - ``optimum`` : l'horaire lui-même (un optimum local pour le voisinage d'un employé) ;
    - ``mutant`` : l'horaire après une ``ShiftStartMutation`` ;
    - ``enfant`` : le premier enfant d'un ``UniformGeneCrossover`` avec l'horaire de la graine suivante.

Pour chaque horaire, on libère des **fenêtres** de plusieurs largeurs (``CalibrationDefaults.WIDTHS``), placées au
hasard comme le prévoit le design de ``TimeWindowNeighborhood`` (TASKS.md), et, comme témoins, des **employés
entiers** (k = 1, 2, 3). Une fenêtre ``W = [début, fin]`` libère, chez tous les employés, les jalons qui tombent dans
``W`` et les activités des blocs qui chevauchent ``W``. Chaque sous-problème est résolu une fois par CP-SAT en
recherche libre, avec le modèle assoupli, sous une limite de temps déterministe par appel.

Le fichier de résultats (JSON) contient les paramètres, la provenance et une ligne par appel (``CalibrationKeys``).
L'analyse est ``experiments/analysis/analyze_window_calibration.py``.
"""

import argparse
import json
import random
import warnings
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path
from typing import Any

from minizinc.error import MiniZincWarning

from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding
from src.ga.operators import ShiftStartMutation, UniformGeneCrossover
from src.memetic.local_search import MiniZincLocalSolver, Neighborhood, Release
from src.memetic.solver import CpSatAdapter, DeterministicTimeLimit, ModelVariants, SolverOptions
from src.model.evaluation import CostEvaluator
from src.model.horaire import Horaire, HoraireEmploye
from src.model.shift_rules import ModelIndexing, ModelVariableNames, ShiftStructure
from src.observability.run_directory import current_git_commit
from src.utils.io import ProblemInstance, load_instance


class CalibrationDefaults:
    """Paramètres de la calibration."""

    INSTANCE: str = "bench_3"
    INSTANCE_EXTENSION: str = ".json"
    SOURCE_GLOB: str = "2026-11-29/bench3_base_budget_s*.json"
    WIDTHS: tuple[int, ...] = (2, 3, 4, 6, 8, 10, 12, 16, 20, 24, 30)
    EMPLOYEE_COUNTS: tuple[int, ...] = (1, 2, 3)
    DETERMINISTIC_TIME_UNITS: float = 5.0
    MASTER_SEED: int = 2026
    # Graine du rng passé au LocalSolver ; le voisinage fixe ne s'en sert pas.
    SOLVER_SEED: int = 0
    WORKERS: int = 8
    CHUNK_SIZE: int = 2
    OUTPUT_NAME: str = "bench3_calibration_fenetre.json"
    DATE_FORMAT: str = "%Y-%m-%d"
    SCHEMA_VERSION: int = 1


class ScheduleKinds:
    """Formes des horaires de départ."""

    OPTIMUM: str = "optimum"
    MUTANT: str = "mutant"
    CHILD: str = "enfant"


class ReleaseLabels:
    """Étiquettes des libérations : ``w=<largeur>`` pour une fenêtre, ``k=<nombre>`` pour des employés entiers."""

    WINDOW: str = "w={width}"
    EMPLOYEES: str = "k={count}"
    WINDOW_PREFIX: str = "w="
    EMPLOYEES_PREFIX: str = "k="


class CalibrationKeys:
    """Clés du fichier de résultats et de ses lignes."""

    SCHEMA_VERSION: str = "schema_version"
    INSTANCE: str = "instance"
    SOURCE_GLOB: str = "source_glob"
    WIDTHS: str = "widths"
    EMPLOYEE_COUNTS: str = "employee_counts"
    DETERMINISTIC_TIME_UNITS: str = "deterministic_time_units"
    MASTER_SEED: str = "master_seed"
    FREE_SEARCH: str = "free_search"
    GIT_COMMIT: str = "git_commit"
    STARTED_AT: str = "started_at"
    ROWS: str = "rows"
    # Champs d'une ligne.
    KIND: str = "kind"
    INDEX: str = "index"
    LABEL: str = "label"
    FREED: str = "freed"
    OUTCOME: str = "outcome"
    COST_BEFORE: str = "cost_before"
    COST_AFTER: str = "cost_after"
    FEASIBLE_BEFORE: str = "feasible_before"
    FEASIBLE_AFTER: str = "feasible_after"
    DETERMINISTIC_TIME: str = "deterministic_time"
    PROPAGATIONS: str = "propagations"


class ScheduleFileKeys:
    """Clés lues dans un fichier de résultats de ``run_experiment``."""

    BEST: str = "best"
    SCHEDULE: str = "schedule"
    START: str = "start"
    BREAK1: str = "break1"
    LUNCH: str = "lunch"
    BREAK2: str = "break2"
    END: str = "end"
    ACTIVITIES: str = "activities"


# ---------------------------------------------------------------------------------------------------------------------
# Fenêtres
# ---------------------------------------------------------------------------------------------------------------------

def activity_blocks(shift: HoraireEmploye) -> tuple[tuple[int, int], ...]:
    """Les quatre blocs d'activité du quart, comme intervalles de périodes (bornes incluses)."""
    return (
        (shift.start, shift.break1 - 1),
        (shift.break1 + ShiftStructure.BREAK_DURATION, shift.lunch - 1),
        (shift.lunch + ShiftStructure.LUNCH_DURATION, shift.break2 - 1),
        (shift.break2 + ShiftStructure.BREAK_DURATION, shift.end),
    )


def window_release(horaire: Horaire, first: int, last: int) -> Release:
    """Variables libérées par la fenêtre ``[first, last]`` (bornes incluses), chez tous les employés : les jalons qui
    tombent dans la fenêtre et les activités des blocs qui la chevauchent."""
    milestones: set[tuple[int, str]] = set()
    activities: set[tuple[int, int]] = set()
    for employee, shift in enumerate(horaire.employees, start=ModelIndexing.FIRST_INDEX):
        values = (shift.start, shift.break1, shift.lunch, shift.break2, shift.end)
        for name, value in zip(ModelVariableNames.MILESTONES, values):
            if first <= value <= last:
                milestones.add((employee, name))
        for block, (low, high) in enumerate(activity_blocks(shift), start=ModelIndexing.FIRST_INDEX):
            if low <= last and high >= first:
                activities.add((employee, block))
    return Release(milestones=frozenset(milestones), activities=frozenset(activities))


def random_window(width: int, useful_first: int, useful_last: int, rng: random.Random) -> tuple[int, int]:
    """Fenêtre de largeur ``width`` au début tiré uniformément dans ``[useful_first − width + 1, useful_last]``, puis
    coupée à la plage utile : chaque période utile est couverte par autant de fenêtres."""
    start = rng.randint(useful_first - width + 1, useful_last)
    return max(start, useful_first), min(start + width - 1, useful_last)


# ---------------------------------------------------------------------------------------------------------------------
# Cas
# ---------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class CalibrationCase:
    """Un appel à faire : l'horaire de départ, sa forme, le numéro de son horaire source et la libération."""

    kind: str
    index: int
    label: str
    horaire: Horaire
    release: Release


def schedule_from_results(path: Path) -> Horaire:
    """Le meilleur horaire d'un fichier de résultats de ``run_experiment``."""
    document = json.loads(path.read_text(encoding="utf-8"))
    shifts = document[ScheduleFileKeys.BEST][ScheduleFileKeys.SCHEDULE]
    return Horaire(employees=tuple(
        HoraireEmploye(
            shift[ScheduleFileKeys.START], shift[ScheduleFileKeys.BREAK1], shift[ScheduleFileKeys.LUNCH],
            shift[ScheduleFileKeys.BREAK2], shift[ScheduleFileKeys.END], tuple(shift[ScheduleFileKeys.ACTIVITIES]),
        )
        for shift in shifts
    ))


def starting_schedules(
        instance: ProblemInstance, optima: Sequence[Horaire], rng: random.Random
) -> list[tuple[str, int, Horaire]]:
    """Pour chaque optimum : lui-même, un mutant et un enfant de croisement avec l'optimum suivant."""
    encoding = BlockEncoding()
    mutation = ShiftStartMutation(instance)
    crossover = UniformGeneCrossover()
    schedules: list[tuple[str, int, Horaire]] = []
    for index, optimum in enumerate(optima):
        genome = encoding.encode(optimum)
        partner = encoding.encode(optima[(index + 1) % len(optima)])
        schedules.append((ScheduleKinds.OPTIMUM, index, optimum))
        schedules.append((ScheduleKinds.MUTANT, index, encoding.decode(mutation.mutate(genome, rng))))
        child = crossover.recombine([genome, partner], rng)[0]
        schedules.append((ScheduleKinds.CHILD, index, encoding.decode(child)))
    return schedules


def build_cases(
        instance: ProblemInstance,
        optima: Sequence[Horaire],
        widths: Sequence[int],
        employee_counts: Sequence[int],
        seed: int,
) -> list[CalibrationCase]:
    """Tous les appels de la calibration, dans un ordre fixé par ``seed``."""
    rng = random.Random(seed)
    cases: list[CalibrationCase] = []
    for kind, index, horaire in starting_schedules(instance, optima, rng):
        for width in widths:
            first, last = random_window(width, instance.first_useful_period, instance.last_useful_period, rng)
            cases.append(CalibrationCase(kind, index, ReleaseLabels.WINDOW.format(width=width), horaire,
                                         window_release(horaire, first, last)))
        employees = range(ModelIndexing.FIRST_INDEX, horaire.employee_count + ModelIndexing.FIRST_INDEX)
        for count in employee_counts:
            release = Release.of_employees(frozenset(rng.sample(employees, count)))
            cases.append(CalibrationCase(kind, index, ReleaseLabels.EMPLOYEES.format(count=count), horaire, release))
    return cases


# ---------------------------------------------------------------------------------------------------------------------
# Résolution
# ---------------------------------------------------------------------------------------------------------------------

class FixedReleaseNeighborhood(Neighborhood):
    """Voisinage qui rend toujours la même ``Release``."""

    def __init__(self, release: Release) -> None:
        self.release = release

    def select(self, horaire: Horaire, rng: random.Random) -> Release:
        return self.release


@dataclass(frozen=True)
class CaseRunner:
    """Résout un ``CalibrationCase`` (objet picklable, pour ``multiprocessing``)."""

    instance: ProblemInstance
    deterministic_time_units: float

    def __call__(self, case: CalibrationCase) -> dict[str, Any]:
        warnings.simplefilter("ignore", MiniZincWarning)
        evaluator = CostEvaluator(self.instance)
        options = SolverOptions(limit=DeterministicTimeLimit(self.deterministic_time_units), free_search=True)
        adapter = CpSatAdapter(options, model=ModelVariants.RELAXED)
        solver = MiniZincLocalSolver(self.instance, adapter, FixedReleaseNeighborhood(case.release), evaluator)
        before = evaluator.evaluate(case.horaire)
        result = solver.improve(case.horaire, random.Random(CalibrationDefaults.SOLVER_SEED))
        after = evaluator.evaluate(result.horaire)
        return {
            CalibrationKeys.KIND: case.kind,
            CalibrationKeys.INDEX: case.index,
            CalibrationKeys.LABEL: case.label,
            CalibrationKeys.FREED: case.release.freed_variable_count,
            CalibrationKeys.OUTCOME: result.outcome.value,
            CalibrationKeys.COST_BEFORE: before.total,
            CalibrationKeys.COST_AFTER: after.total,
            CalibrationKeys.FEASIBLE_BEFORE: before.is_feasible,
            CalibrationKeys.FEASIBLE_AFTER: after.is_feasible,
            CalibrationKeys.DETERMINISTIC_TIME: result.statistics.deterministic_time,
            CalibrationKeys.PROPAGATIONS: result.statistics.propagations,
        }


def run_cases(runner: CaseRunner, cases: Sequence[CalibrationCase], workers: int) -> list[dict[str, Any]]:
    """Résout les cas en parallèle ; les lignes gardent l'ordre des cas (chaque appel est déterministe)."""
    if workers == 1:
        return [runner(case) for case in cases]
    with Pool(workers) as pool:
        return pool.map(runner, cases, chunksize=CalibrationDefaults.CHUNK_SIZE)


def main(argv: Sequence[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description="Calibration de la fenêtre temporelle sur bench_3 (étape 10k).")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--limit", type=float, default=CalibrationDefaults.DETERMINISTIC_TIME_UNITS)
    parser.add_argument("--workers", type=int, default=CalibrationDefaults.WORKERS)
    arguments = parser.parse_args(argv)

    started_at = datetime.now().astimezone()
    output = arguments.output or (ProjectPaths.EXPERIMENT_RESULTS_DIR
                                  / started_at.strftime(CalibrationDefaults.DATE_FORMAT)
                                  / CalibrationDefaults.OUTPUT_NAME)
    instance = load_instance(ProjectPaths.DATA_DIR / (CalibrationDefaults.INSTANCE
                                                      + CalibrationDefaults.INSTANCE_EXTENSION))
    sources = sorted(ProjectPaths.EXPERIMENT_RESULTS_DIR.glob(CalibrationDefaults.SOURCE_GLOB))
    optima = [schedule_from_results(path) for path in sources]
    cases = build_cases(instance, optima, CalibrationDefaults.WIDTHS, CalibrationDefaults.EMPLOYEE_COUNTS,
                        CalibrationDefaults.MASTER_SEED)
    git_commit = current_git_commit()
    rows = run_cases(CaseRunner(instance, arguments.limit), cases, arguments.workers)
    document = {
        CalibrationKeys.SCHEMA_VERSION: CalibrationDefaults.SCHEMA_VERSION,
        CalibrationKeys.INSTANCE: CalibrationDefaults.INSTANCE,
        CalibrationKeys.SOURCE_GLOB: CalibrationDefaults.SOURCE_GLOB,
        CalibrationKeys.WIDTHS: list(CalibrationDefaults.WIDTHS),
        CalibrationKeys.EMPLOYEE_COUNTS: list(CalibrationDefaults.EMPLOYEE_COUNTS),
        CalibrationKeys.DETERMINISTIC_TIME_UNITS: arguments.limit,
        CalibrationKeys.MASTER_SEED: CalibrationDefaults.MASTER_SEED,
        CalibrationKeys.FREE_SEARCH: True,
        CalibrationKeys.GIT_COMMIT: git_commit,
        CalibrationKeys.STARTED_AT: started_at.isoformat(),
        CalibrationKeys.ROWS: rows,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(document, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(output)
    return output


if __name__ == "__main__":
    main()
