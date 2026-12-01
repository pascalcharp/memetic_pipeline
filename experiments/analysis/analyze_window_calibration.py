"""Analyse de la calibration de la fenêtre temporelle (étape 10k).

Usage, depuis la racine du dépôt :

    python -m experiments.analysis.analyze_window_calibration RÉSULTATS

``RÉSULTATS`` est le fichier écrit par ``experiments/drivers/calibrate_window.py``. En mode ``repair`` (champ
``mode`` du fichier), un seul tableau : la réparation par libération (``repair_by_label_table``). Sinon, les appels
sont regroupés par tranche de variables libérées (``CalibrationBins.BINS``), séparément pour les fenêtres et les employés entiers, et
par forme de l'horaire de départ (optimum, mutant, enfant). Trois tableaux :
    - effort et issue : sous-problème prouvé optimal, appels améliorés, appels arrêtés au plafond, temps
      déterministe médian et moyen ;
    - amélioration des horaires sans cellule découverte : gain moyen et maximal par appel, en coût ;
    - réparation des horaires avec des cellules découvertes : horaires rendus sans cellule découverte, et nombre
      moyen de cellules couvertes par appel.

« Cellule découverte » : une cellule qui vaut 10⁶ dans le coût total, soit parce que personne n'y travaille alors que
la demande est non nulle (``EvaluationDefaults.COVERAGE_VIOLATION_PENALTY``), soit parce qu'elle est sous-couverte
avec un sous-coût quasi dur (``EvaluationDefaults.QUASI_HARD_UNDER_COST``). Les coûts ordinaires d'un horaire restent
loin de 10⁶ ; on compte donc ces cellules par division entière du coût total. ``is_feasible`` ne suffit pas : il
compte les violations de couverture, mais pas les cellules quasi dures.
"""

import argparse
import json
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from experiments.drivers.calibrate_window import CalibrationKeys, CalibrationModes, ReleaseLabels, ScheduleKinds
from src.memetic.solver import SolveOutcome
from src.model.evaluation import EvaluationDefaults

type Row = dict[str, Any]


class CalibrationBins:
    """Tranches de variables libérées (bornes incluses)."""

    BINS: tuple[tuple[int, int], ...] = (
        (0, 0), (1, 4), (5, 8), (9, 9), (10, 12), (13, 16), (17, 20), (21, 24), (25, 28), (29, 40),
    )


class AnalysisSettings:
    """Réglages de l'analyse."""

    # Un appel est « au plafond » s'il a consommé au moins cette part de la limite par appel.
    CAPPED_FRACTION: float = 0.98
    # Effort minimal au dénominateur des taux par unité d'effort (évite la division par zéro).
    MIN_EFFORT: float = 1e-9
    KINDS: tuple[str, ...] = (ScheduleKinds.OPTIMUM, ScheduleKinds.MUTANT, ScheduleKinds.CHILD)
    FAMILIES: tuple[tuple[str, str], ...] = (
        (ReleaseLabels.WINDOW_PREFIX, "fenêtres"), (ReleaseLabels.EMPLOYEES_PREFIX, "employés entiers"),
    )


@dataclass(frozen=True)
class BinSummary:
    """Résumé des appels d'une tranche."""

    calls: int
    optimal_rate: float
    improved_rate: float
    capped_rate: float
    median_time: float
    mean_time: float


def uncovered_cells(cost: int) -> int:
    """Nombre de cellules découvertes, lu dans le coût total (chacune vaut 10⁶)."""
    return cost // EvaluationDefaults.COVERAGE_VIOLATION_PENALTY


def bin_label(low: int, high: int) -> str:
    return str(low) if low == high else "{low}-{high}".format(low=low, high=high)


def in_bin(row: Row, low: int, high: int) -> bool:
    return low <= row[CalibrationKeys.FREED] <= high


def time_of(row: Row) -> float:
    """Temps déterministe d'un appel ; 0 si CP-SAT ne l'a pas rapporté."""
    return row[CalibrationKeys.DETERMINISTIC_TIME] or 0.0


def gain_of(row: Row) -> int:
    return row[CalibrationKeys.COST_BEFORE] - row[CalibrationKeys.COST_AFTER]


def summarize(rows: Sequence[Row], limit: float) -> BinSummary:
    """Résumé d'un groupe d'appels non vide."""
    times = [time_of(row) for row in rows]
    count = len(rows)
    return BinSummary(
        calls=count,
        optimal_rate=sum(row[CalibrationKeys.OUTCOME] == SolveOutcome.OPTIMAL.value for row in rows) / count,
        improved_rate=sum(gain_of(row) > 0 for row in rows) / count,
        capped_rate=sum(time >= AnalysisSettings.CAPPED_FRACTION * limit for time in times) / count,
        median_time=statistics.median(times),
        mean_time=statistics.mean(times),
    )


def grouped(rows: Sequence[Row], select: Callable[[Row], bool]) -> list[tuple[str, list[Row]]]:
    """Les appels retenus par ``select``, par tranche non vide."""
    groups = []
    for low, high in CalibrationBins.BINS:
        members = [row for row in rows if select(row) and in_bin(row, low, high)]
        if members:
            groups.append((bin_label(low, high), members))
    return groups


def effort_table(rows: Sequence[Row], limit: float, select: Callable[[Row], bool]) -> list[str]:
    lines = ["| Variables | Appels | Prouvés optimaux | Améliorés | Au plafond | Temps médian | Temps moyen |",
             "|---|---|---|---|---|---|---|"]
    for label, members in grouped(rows, select):
        summary = summarize(members, limit)
        lines.append("| {label} | {calls} | {optimal:.0%} | {improved:.0%} | {capped:.0%} | {median:.3f} | {mean:.3f} |"
                     .format(label=label, calls=summary.calls, optimal=summary.optimal_rate,
                             improved=summary.improved_rate, capped=summary.capped_rate,
                             median=summary.median_time, mean=summary.mean_time))
    return lines


def improvement_table(rows: Sequence[Row], select: Callable[[Row], bool]) -> list[str]:
    """Horaires de départ sans cellule découverte : le gain se lit en coût."""
    lines = ["| Variables | Appels | Gain moyen | Gain maximal | Temps moyen |", "|---|---|---|---|---|"]
    covered = [row for row in rows if uncovered_cells(row[CalibrationKeys.COST_BEFORE]) == 0]
    for label, members in grouped(covered, select):
        gains = [gain_of(row) for row in members]
        lines.append("| {label} | {calls} | {mean:.2f} | {max} | {time:.3f} |".format(
            label=label, calls=len(members), mean=statistics.mean(gains), max=max(gains),
            time=statistics.mean(time_of(row) for row in members)))
    return lines


def repair_table(rows: Sequence[Row], select: Callable[[Row], bool]) -> list[str]:
    """Horaires de départ avec des cellules découvertes : la réparation se lit en cellules."""
    lines = ["| Variables | Appels | Cellules au départ | Réparés | Cellules couvertes par appel |",
             "|---|---|---|---|---|"]
    uncovered = [row for row in rows if uncovered_cells(row[CalibrationKeys.COST_BEFORE]) > 0]
    for label, members in grouped(uncovered, select):
        before = [uncovered_cells(row[CalibrationKeys.COST_BEFORE]) for row in members]
        after = [uncovered_cells(row[CalibrationKeys.COST_AFTER]) for row in members]
        lines.append("| {label} | {calls} | {before:.1f} | {repaired} | {covered:.2f} |".format(
            label=label, calls=len(members), before=statistics.mean(before),
            repaired=sum(cells == 0 for cells in after),
            covered=statistics.mean(b - a for b, a in zip(before, after))))
    return lines


def label_order(label: str) -> tuple[str, int]:
    """Clé de tri d'une étiquette ``<préfixe><nombre>`` : par préfixe, puis par nombre croissant."""
    prefix, _, number = label.partition("=")
    return prefix, int(number)


def repair_by_label_table(rows: Sequence[Row], limit: float) -> list[str]:
    """Mode ``repair`` : pour chaque étiquette (fenêtre ciblée ``r=<cible>`` ou employés ``k=<nombre>``), sur les
    horaires de départ avec des cellules découvertes : taille moyenne, horaires réparés, cellules couvertes par appel,
    temps moyen, part des appels au plafond, et cellules couvertes par unité d'effort."""
    lines = ["| Libération | Appels | Variables (moyenne) | Réparés | Cellules couvertes par appel | Temps moyen "
             "| Au plafond | Cellules couvertes par unité |", "|---|---|---|---|---|---|---|---|"]
    uncovered = [row for row in rows if uncovered_cells(row[CalibrationKeys.COST_BEFORE]) > 0]
    for label in sorted({row[CalibrationKeys.LABEL] for row in uncovered}, key=label_order):
        members = [row for row in uncovered if row[CalibrationKeys.LABEL] == label]
        covered = [uncovered_cells(row[CalibrationKeys.COST_BEFORE]) - uncovered_cells(row[CalibrationKeys.COST_AFTER])
                   for row in members]
        summary = summarize(members, limit)
        total_time = sum(time_of(row) for row in members)
        lines.append("| {label} | {calls} | {freed:.1f} | {repaired} | {covered:.2f} | {time:.3f} | {capped:.0%} "
                     "| {per_unit:.2f} |".format(
                         label=label, calls=summary.calls,
                         freed=statistics.mean(row[CalibrationKeys.FREED] for row in members),
                         repaired=sum(uncovered_cells(row[CalibrationKeys.COST_AFTER]) == 0 for row in members),
                         covered=statistics.mean(covered), time=summary.mean_time, capped=summary.capped_rate,
                         per_unit=sum(covered) / max(total_time, AnalysisSettings.MIN_EFFORT)))
    return lines


def selector(prefix: str, kind: str | None = None) -> Callable[[Row], bool]:
    """Les appels d'une famille de libérations (``prefix``), et d'une forme d'horaire si ``kind`` est donné."""
    def select(row: Row) -> bool:
        return row[CalibrationKeys.LABEL].startswith(prefix) and (kind is None or row[CalibrationKeys.KIND] == kind)
    return select


def report(document: dict[str, Any]) -> str:
    rows = document[CalibrationKeys.ROWS]
    limit = document[CalibrationKeys.DETERMINISTIC_TIME_UNITS]
    if document.get(CalibrationKeys.MODE) == CalibrationModes.REPAIR:
        return "\n".join(["### Réparation par libération (départ avec cellules découvertes)", ""]
                         + repair_by_label_table(rows, limit)) + "\n"
    lines: list[str] = []
    for kind in AnalysisSettings.KINDS:
        for prefix, family in AnalysisSettings.FAMILIES:
            lines += ["", "### Effort et issue : {family}, {kind}".format(family=family, kind=kind), ""]
            lines += effort_table(rows, limit, selector(prefix, kind))
    for prefix, family in AnalysisSettings.FAMILIES:
        lines += ["", "### Amélioration (départ sans cellule découverte) : {family}".format(family=family), ""]
        lines += improvement_table(rows, selector(prefix))
    for prefix, family in AnalysisSettings.FAMILIES:
        lines += ["", "### Réparation (départ avec cellules découvertes) : {family}".format(family=family), ""]
        lines += repair_table(rows, selector(prefix))
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Analyse de la calibration de la fenêtre temporelle (10k).")
    parser.add_argument("results", type=Path)
    arguments = parser.parse_args(argv)
    print(report(json.loads(arguments.results.read_text(encoding="utf-8"))), end="")


if __name__ == "__main__":
    main()
