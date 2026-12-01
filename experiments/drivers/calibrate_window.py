"""Calibration de la fenêtre temporelle (étape 10k) : effort et réussite selon la taille du sous-problème.

Usage, depuis la racine du dépôt :

    python -m experiments.drivers.calibrate_window [--mode window|repair] [--instance bench_3]
        [--source-glob MOTIF] [--output CHEMIN] [--limit 5.0] [--workers 8]

Sans option, c'est la calibration de la fenêtre d'amélioration sur bench_3 (mode ``window``), décrite ci-dessous.

Mode ``repair`` (stratégie hybride) : calibration de la cible des fenêtres de réparation. Les horaires de départ sont
les mutants et les enfants (``CalibrationDefaults.REPAIR_DRAWS`` de chaque forme par horaire source) qui ont des
cellules découvertes, sans violation structurelle. Pour chacun, on tire une cellule découverte, puis on libère la
plus grande fenêtre centrée sur elle pour chaque cible (``CalibrationDefaults.REPAIR_TARGETS``, étiquettes
``r=<cible>``), comme ``TimeWindowNeighborhood`` avec ``repair = "targeted_window"`` ; témoins : des employés entiers
(``k=<nombre>``). La même cellule sert à toutes les cibles d'un horaire, pour une comparaison appariée.

Mode ``window`` :

Les horaires de départ sont les meilleurs horaires de la série ``bench3_base_budget`` (21 graines), sous trois formes :
    - ``optimum`` : l'horaire lui-même (un optimum local pour le voisinage d'un employé) ;
    - ``mutant`` : l'horaire après une ``ShiftStartMutation`` ;
    - ``enfant`` : le premier enfant d'un ``UniformGeneCrossover`` avec l'horaire de la graine suivante.

Pour chaque horaire, on libère des **fenêtres** de plusieurs largeurs (``CalibrationDefaults.WIDTHS``), placées au
hasard comme le prévoit le design de ``TimeWindowNeighborhood`` (TASKS.md), et, comme témoins, des **employés
entiers** (k = 1, 2, 3). Une fenêtre ``W = [début, fin]`` libère, chez tous les employés, les jalons qui tombent dans
``W`` et les activités des blocs qui chevauchent ``W`` (``window_release``, ``src/memetic/local_search.py``). Chaque
sous-problème est résolu une fois par CP-SAT en recherche libre, avec le modèle assoupli, sous une limite de temps
déterministe par appel.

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

import numpy as np
from minizinc.error import MiniZincWarning

from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding
from src.ga.operators import ShiftStartMutation, UniformGeneCrossover
from src.memetic.local_search import (
    MiniZincLocalSolver,
    Neighborhood,
    Release,
    TimeWindowNeighborhood,
    window_release,
)
from src.memetic.solver import CpSatAdapter, DeterministicTimeLimit, ModelVariants, SolverOptions
from src.model.evaluation import CostEvaluator
from src.model.horaire import Horaire, HoraireEmploye
from src.model.shift_rules import ModelIndexing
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
    # Mode repair (stratégie hybride).
    REPAIR_TARGETS: tuple[int, ...] = (6, 8, 12, 16, 20, 24)
    REPAIR_DRAWS: int = 3
    REPAIR_OUTPUT_TEMPLATE: str = "{instance}_calibration_reparation.json"
    DATE_FORMAT: str = "%Y-%m-%d"
    SCHEMA_VERSION: int = 1


class CalibrationModes:
    """Modes du banc."""

    WINDOW: str = "window"
    REPAIR: str = "repair"
    ALL: tuple[str, ...] = (WINDOW, REPAIR)


class ScheduleKinds:
    """Formes des horaires de départ."""

    OPTIMUM: str = "optimum"
    MUTANT: str = "mutant"
    CHILD: str = "enfant"


class ReleaseLabels:
    """Étiquettes des libérations : ``w=<largeur>`` pour une fenêtre, ``k=<nombre>`` pour des employés entiers."""

    WINDOW: str = "w={width}"
    EMPLOYEES: str = "k={count}"
    TARGETED: str = "r={target}"
    WINDOW_PREFIX: str = "w="
    TARGETED_PREFIX: str = "r="
    EMPLOYEES_PREFIX: str = "k="


class CalibrationKeys:
    """Clés du fichier de résultats et de ses lignes."""

    SCHEMA_VERSION: str = "schema_version"
    MODE: str = "mode"
    INSTANCE: str = "instance"
    SOURCE_GLOB: str = "source_glob"
    WIDTHS: str = "widths"
    REPAIR_TARGETS: str = "repair_targets"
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


def repair_starting_schedules(
        instance: ProblemInstance, optima: Sequence[Horaire], draws: int, rng: random.Random
) -> list[tuple[str, int, Horaire]]:
    """Pour chaque optimum, ``draws`` mutants et ``draws`` enfants (avec des partenaires tirés au hasard), gardés
    seulement s'ils ont des cellules découvertes et aucune violation structurelle."""
    encoding = BlockEncoding()
    mutation = ShiftStartMutation(instance)
    crossover = UniformGeneCrossover()
    evaluator = CostEvaluator(instance)
    schedules: list[tuple[str, int, Horaire]] = []
    for index, optimum in enumerate(optima):
        genome = encoding.encode(optimum)
        candidates = []
        for _ in range(draws):
            candidates.append((ScheduleKinds.MUTANT, encoding.decode(mutation.mutate(genome, rng))))
            partner = encoding.encode(optima[rng.randrange(len(optima))])
            candidates.append((ScheduleKinds.CHILD, encoding.decode(crossover.recombine([genome, partner], rng)[0])))
        for kind, horaire in candidates:
            if evaluator.evaluate(horaire).structural_violations == 0 and evaluator.uncovered_cells(horaire).any():
                schedules.append((kind, index, horaire))
    return schedules


def build_repair_cases(
        instance: ProblemInstance,
        optima: Sequence[Horaire],
        targets: Sequence[int],
        employee_counts: Sequence[int],
        draws: int,
        seed: int,
) -> list[CalibrationCase]:
    """Les appels du mode ``repair``, dans un ordre fixé par ``seed``. Une cible dont aucune fenêtre ne convient
    autour de la cellule tirée ne donne pas de cas."""
    rng = random.Random(seed)
    evaluator = CostEvaluator(instance)
    cases: list[CalibrationCase] = []
    for kind, index, horaire in repair_starting_schedules(instance, optima, draws, rng):
        periods, _ = np.nonzero(evaluator.uncovered_cells(horaire))
        center = int(periods[rng.randrange(len(periods))]) + ModelIndexing.FIRST_INDEX
        for target in targets:
            release = TimeWindowNeighborhood(instance, target_variables=target).window_around(horaire, center)
            if release is not None:
                cases.append(CalibrationCase(kind, index, ReleaseLabels.TARGETED.format(target=target), horaire,
                                             release))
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
    parser = argparse.ArgumentParser(description="Calibration de la fenêtre temporelle (étape 10k).")
    parser.add_argument("--mode", choices=CalibrationModes.ALL, default=CalibrationModes.WINDOW)
    parser.add_argument("--instance", default=CalibrationDefaults.INSTANCE)
    parser.add_argument("--source-glob", default=CalibrationDefaults.SOURCE_GLOB)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--limit", type=float, default=CalibrationDefaults.DETERMINISTIC_TIME_UNITS)
    parser.add_argument("--workers", type=int, default=CalibrationDefaults.WORKERS)
    arguments = parser.parse_args(argv)

    started_at = datetime.now().astimezone()
    if arguments.mode == CalibrationModes.REPAIR:
        output_name = CalibrationDefaults.REPAIR_OUTPUT_TEMPLATE.format(instance=arguments.instance.replace("_", ""))
    else:
        output_name = CalibrationDefaults.OUTPUT_NAME
    output = arguments.output or (ProjectPaths.EXPERIMENT_RESULTS_DIR
                                  / started_at.strftime(CalibrationDefaults.DATE_FORMAT) / output_name)
    instance = load_instance(ProjectPaths.DATA_DIR / (arguments.instance + CalibrationDefaults.INSTANCE_EXTENSION))
    sources = sorted(ProjectPaths.EXPERIMENT_RESULTS_DIR.glob(arguments.source_glob))
    optima = [schedule_from_results(path) for path in sources]
    if arguments.mode == CalibrationModes.REPAIR:
        cases = build_repair_cases(instance, optima, CalibrationDefaults.REPAIR_TARGETS,
                                   CalibrationDefaults.EMPLOYEE_COUNTS, CalibrationDefaults.REPAIR_DRAWS,
                                   CalibrationDefaults.MASTER_SEED)
    else:
        cases = build_cases(instance, optima, CalibrationDefaults.WIDTHS, CalibrationDefaults.EMPLOYEE_COUNTS,
                            CalibrationDefaults.MASTER_SEED)
    git_commit = current_git_commit()
    rows = run_cases(CaseRunner(instance, arguments.limit), cases, arguments.workers)
    document = {
        CalibrationKeys.SCHEMA_VERSION: CalibrationDefaults.SCHEMA_VERSION,
        CalibrationKeys.MODE: arguments.mode,
        CalibrationKeys.INSTANCE: arguments.instance,
        CalibrationKeys.SOURCE_GLOB: arguments.source_glob,
        CalibrationKeys.WIDTHS: list(CalibrationDefaults.WIDTHS),
        CalibrationKeys.REPAIR_TARGETS: list(CalibrationDefaults.REPAIR_TARGETS),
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
