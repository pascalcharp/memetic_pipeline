"""Taille des sous-problèmes d'une série (étape 10k) : appels, améliorations et effort par taille.

Usage, depuis la racine du dépôt :

    python -m experiments.analysis.analyze_subproblem_sizes SÉRIE [SÉRIE ...]

Lit la clé ``subproblem_sizes`` des fichiers de résultats de chaque série (``SubproblemSizeCollector``) et additionne
les groupes de toutes les graines par nombre de variables libérées (toutes origines confondues). Deux tableaux par
série :
    - par taille : appels, part des appels, appels améliorés, effort total et effort par appel ;
    - par famille : « employés entiers » (tailles multiples de ``SizeFamilies.VARIABLES_PER_EMPLOYEE``) et « autres »
      (libérations partielles, comme les fenêtres), avec, par graine, la médiane de la part des appels et de la part de
      l'effort.

La famille est déduite de la taille : une fenêtre qui libère exactement 9, 18 ou 27 variables est comptée parmi les
employés entiers. Les fenêtres libèrent surtout 19 à 24 variables, donc l'erreur est faible ; elle est signalée dans
les rapports.
"""

import argparse
import json
import statistics
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from experiments.drivers.run_experiment import ResultKeys
from src.config import ProjectPaths
from src.model.shift_rules import ModelVariableNames, ShiftStructure
from src.observability.collectors import SolverEffortFields, SubproblemSizeFields


class SizeFamilies:
    """Familles de libérations, reconnues à leur taille."""

    VARIABLES_PER_EMPLOYEE: int = len(ModelVariableNames.MILESTONES) + ShiftStructure.ACTIVITIES_PER_SHIFT
    WHOLE_EMPLOYEES: str = "employés entiers"
    OTHER: str = "autres (fenêtres)"
    RESULTS_GLOB_TEMPLATE: str = "*/{series}_s[0-9][0-9]_*.json"


class SubproblemAnalysisMessages:
    """Gabarits des messages d'erreur."""

    NO_RESULTS: str = "Aucun fichier de résultats pour la série {series} dans {root}."


class SubproblemAnalysisError(Exception):
    """Erreur de l'analyse des tailles de sous-problèmes."""


@dataclass
class SizeTotals:
    """Totaux d'un groupe d'appels."""

    calls: int = 0
    improved: int = 0
    effort: float = 0.0

    def add(self, record: dict[str, Any]) -> None:
        self.calls += record[SolverEffortFields.CALLS]
        self.improved += record[SubproblemSizeFields.IMPROVED]
        self.effort += record[SolverEffortFields.DETERMINISTIC_TIME] or 0.0


@dataclass
class SeriesSizes:
    """Totaux d'une série, par taille, et parts de la famille « autres » graine par graine."""

    by_size: dict[int, SizeTotals] = field(default_factory=dict)
    other_call_shares: list[float] = field(default_factory=list)
    other_effort_shares: list[float] = field(default_factory=list)


def family_of(freed_variables: int) -> str:
    if freed_variables > 0 and freed_variables % SizeFamilies.VARIABLES_PER_EMPLOYEE == 0:
        return SizeFamilies.WHOLE_EMPLOYEES
    return SizeFamilies.OTHER


def load_runs(series: str, root: Path = ProjectPaths.EXPERIMENT_RESULTS_DIR) -> list[dict[str, Any]]:
    """Les fichiers de résultats de ``series``, dans tous les répertoires du jour.

    Raises:
        SubproblemAnalysisError: s'il n'y en a aucun.
    """
    paths = sorted(root.glob(SizeFamilies.RESULTS_GLOB_TEMPLATE.format(series=series)))
    if not paths:
        raise SubproblemAnalysisError(SubproblemAnalysisMessages.NO_RESULTS.format(series=series, root=root))
    return [json.loads(path.read_text(encoding="utf-8")) for path in paths]


def series_sizes(runs: Sequence[dict[str, Any]]) -> SeriesSizes:
    """Additionne les groupes ``subproblem_sizes`` de toutes les exécutions."""
    result = SeriesSizes()
    for run in runs:
        run_calls = {SizeFamilies.WHOLE_EMPLOYEES: 0, SizeFamilies.OTHER: 0}
        run_effort = {SizeFamilies.WHOLE_EMPLOYEES: 0.0, SizeFamilies.OTHER: 0.0}
        for record in run[ResultKeys.SUBPROBLEM_SIZES]:
            size = record[SubproblemSizeFields.FREED_VARIABLES]
            result.by_size.setdefault(size, SizeTotals()).add(record)
            run_calls[family_of(size)] += record[SolverEffortFields.CALLS]
            run_effort[family_of(size)] += record[SolverEffortFields.DETERMINISTIC_TIME] or 0.0
        total_calls = sum(run_calls.values())
        total_effort = sum(run_effort.values())
        if total_calls:
            result.other_call_shares.append(run_calls[SizeFamilies.OTHER] / total_calls)
        if total_effort:
            result.other_effort_shares.append(run_effort[SizeFamilies.OTHER] / total_effort)
    return result


def family_totals(sizes: SeriesSizes) -> dict[str, SizeTotals]:
    totals = {SizeFamilies.WHOLE_EMPLOYEES: SizeTotals(), SizeFamilies.OTHER: SizeTotals()}
    for size, size_totals in sizes.by_size.items():
        family = totals[family_of(size)]
        family.calls += size_totals.calls
        family.improved += size_totals.improved
        family.effort += size_totals.effort
    return totals


def report(series: str, sizes: SeriesSizes) -> str:
    all_calls = sum(totals.calls for totals in sizes.by_size.values())
    lines = ["## {series}".format(series=series), "",
             "| Variables libérées | Appels | Part des appels | Améliorés | Effort total | Effort par appel |",
             "|---:|---:|---:|---:|---:|---:|"]
    for size in sorted(sizes.by_size):
        totals = sizes.by_size[size]
        lines.append("| {size} | {calls} | {share:.1%} | {improved:.1%} | {effort:.1f} | {per_call:.3f} |".format(
            size=size, calls=totals.calls, share=totals.calls / all_calls, improved=totals.improved / totals.calls,
            effort=totals.effort, per_call=totals.effort / totals.calls))
    lines += ["", "| Famille | Appels | Améliorés | Effort par appel |", "|---|---:|---:|---:|"]
    for family, totals in family_totals(sizes).items():
        if totals.calls:
            lines.append("| {family} | {calls} | {improved:.1%} | {per_call:.3f} |".format(
                family=family, calls=totals.calls, improved=totals.improved / totals.calls,
                per_call=totals.effort / totals.calls))
    if sizes.other_call_shares:
        lines += ["", "Famille « autres », médiane par graine : {calls:.1%} des appels, {effort:.1%} de l'effort.".format(
            calls=statistics.median(sizes.other_call_shares), effort=statistics.median(sizes.other_effort_shares))]
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Taille des sous-problèmes d'une série (étape 10k).")
    parser.add_argument("series", nargs="+")
    arguments = parser.parse_args(argv)
    for series in arguments.series:
        print(report(series, series_sizes(load_runs(series))))


if __name__ == "__main__":
    main()
