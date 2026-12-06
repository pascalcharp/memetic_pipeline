"""Convergence du témoin « GA seul » : courbes du coût minimum et du coût moyen de la population (étape 10i).

Usage, depuis la racine du dépôt :

    python -m experiments.analysis.export_ga_seul_convergence

Les 91 fichiers de résultats du témoin (``bench{1..5}_ga_seul_{uniforme,temporel}`` et
``bench{3..5}_ga_seul_raccord_propre``, environ 2,7 Mo chacun) restent
hors du dépôt, sur le serveur et sur le Mac de Pascal. Ce script en tire une synthèse légère, versionnée, que la
figure du rapport lit (pgfplots) : un fichier CSV par instance, dans ``rapport/data/``.

Pour chaque génération ``g`` (une sur ``GENERATION_STEP``, et la dernière) et chaque croisement (le croisement temporel
avec raccord propre, ``raccord_propre``, n'a été lancé que sur bench_3 à bench_5) :

    - ``min`` : médiane, sur les graines, du coût minimum de la population à la génération ``g``
      (``cost_statistics.total_min``) ;
    - ``mean`` : médiane, sur les graines, du coût moyen de la population (``cost_statistics.total_mean``) ;
    - ``median`` : médiane, sur les graines, du coût médian de la population (``cost_statistics.total_median``),
      moins sensible que la moyenne aux quelques individus infaisables (10⁶ par violation).

Les coûts comptent 10⁶ par violation. Le coût moyen remonte à chaque restart, qui remplace la population par des
individus aléatoires ; la médiane sur les graines atténue ces pics, les graines ne redémarrant pas aux mêmes
générations.
"""

import csv
import json
import statistics
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from experiments.analysis.analyze_bench3_base_prolongee import seed_of
from src.config import ProjectPaths


class ConvergenceConstants:
    """Constantes de l'export de la convergence du témoin « GA seul »."""

    INSTANCES: tuple[int, ...] = (1, 2, 3, 4, 5)
    CROSSOVERS: tuple[str, ...] = ("temporel", "uniforme")
    CLEAN_JUNCTION: str = "raccord_propre"
    CLEAN_JUNCTION_INSTANCES: tuple[int, ...] = (3, 4, 5)
    SERIES_TEMPLATE: str = "bench{instance}_ga_seul_{crossover}"
    RESULTS_GLOB_TEMPLATE: str = "**/{series}_s*.json"
    SEEDS: tuple[int, ...] = tuple(range(7))
    GENERATION_STEP: int = 5
    OUTPUT_DIR: Path = ProjectPaths.ROOT / "rapport" / "data"
    OUTPUT_TEMPLATE: str = "ga_seul_convergence_bench{instance}.csv"
    GENERATION_COLUMN: str = "generation"
    COLUMN_TEMPLATE: str = "{statistic}_{crossover}"
    MIN_FIELD: str = "total_min"
    MEAN_FIELD: str = "total_mean"
    MEDIAN_FIELD: str = "total_median"
    GENERATION_FIELD: str = "generation"
    COST_STATISTICS: str = "cost_statistics"
    STATISTICS: tuple[tuple[str, str], ...] = (("min", MIN_FIELD), ("mean", MEAN_FIELD), ("median", MEDIAN_FIELD))
    ENCODING: str = "utf-8"
    MEAN_DECIMALS: int = 1
    LINE_END: str = "\n"


class ConvergenceMessages:
    """Gabarits des messages d'erreur de l'export."""

    WRONG_SEEDS: str = "Série {series} : graines {found} trouvées, {expected} attendues."
    UNEQUAL_LENGTHS: str = "Série {series} : les exécutions n'ont pas le même nombre de générations ({lengths})."


class ConvergenceError(Exception):
    """Les résultats du témoin ne permettent pas l'export."""


def load_runs(series: str, root: Path = ProjectPaths.EXPERIMENT_RESULTS_DIR,
              seeds: Sequence[int] = ConvergenceConstants.SEEDS) -> list[dict[str, Any]]:
    """Les exécutions de ``series``, une par graine, rangées par graine.

    Raises:
        ConvergenceError: si les graines trouvées ne sont pas exactement ``seeds``.
    """
    pattern = ConvergenceConstants.RESULTS_GLOB_TEMPLATE.format(series=series)
    paths = sorted(root.glob(pattern))
    runs = [json.loads(path.read_text(encoding=ConvergenceConstants.ENCODING)) for path in paths]
    runs.sort(key=seed_of)
    found = [seed_of(run) for run in runs]
    if found != list(seeds):
        raise ConvergenceError(ConvergenceMessages.WRONG_SEEDS.format(
            series=series, found=found, expected=list(seeds)
        ))
    return runs


def median_curve(runs: Sequence[dict[str, Any]], field: str, series: str) -> list[float]:
    """Pour chaque génération, la médiane sur les exécutions du champ ``field`` de ``cost_statistics``.

    Raises:
        ConvergenceError: si les exécutions n'ont pas le même nombre de générations.
    """
    curves = [[record[field] for record in run[ConvergenceConstants.COST_STATISTICS]] for run in runs]
    lengths = sorted({len(curve) for curve in curves})
    if len(lengths) != 1:
        raise ConvergenceError(ConvergenceMessages.UNEQUAL_LENGTHS.format(series=series, lengths=lengths))
    return [statistics.median(values) for values in zip(*curves)]


def sampled_generations(generation_count: int, step: int = ConvergenceConstants.GENERATION_STEP) -> list[int]:
    """Les générations exportées : une sur ``step`` à partir de 0, plus la dernière."""
    generations = list(range(0, generation_count, step))
    last = generation_count - 1
    if generations[-1] != last:
        generations.append(last)
    return generations


def instance_table(curves: dict[str, list[float]]) -> list[dict[str, float]]:
    """Les lignes du CSV d'une instance : ``curves`` associe chaque colonne à sa courbe complète."""
    generation_count = len(next(iter(curves.values())))
    rows: list[dict[str, float]] = []
    for generation in sampled_generations(generation_count):
        row: dict[str, float] = {ConvergenceConstants.GENERATION_COLUMN: generation}
        for column, curve in curves.items():
            row[column] = round(curve[generation], ConvergenceConstants.MEAN_DECIMALS)
        rows.append(row)
    return rows


def crossovers_for(instance: int) -> tuple[str, ...]:
    """Les croisements exportés pour ``instance`` : le raccord propre s'ajoute là où sa série existe."""
    if instance in ConvergenceConstants.CLEAN_JUNCTION_INSTANCES:
        return ConvergenceConstants.CROSSOVERS + (ConvergenceConstants.CLEAN_JUNCTION,)
    return ConvergenceConstants.CROSSOVERS


def instance_curves(instance: int, root: Path = ProjectPaths.EXPERIMENT_RESULTS_DIR) -> dict[str, list[float]]:
    """Les courbes médianes (coût minimum, moyen et médian) des croisements de ``instance``."""
    curves: dict[str, list[float]] = {}
    for crossover in crossovers_for(instance):
        series = ConvergenceConstants.SERIES_TEMPLATE.format(instance=instance, crossover=crossover)
        runs = load_runs(series, root)
        for statistic, field in ConvergenceConstants.STATISTICS:
            column = ConvergenceConstants.COLUMN_TEMPLATE.format(statistic=statistic, crossover=crossover)
            curves[column] = median_curve(runs, field, series)
    return curves


def write_table(rows: Sequence[dict[str, float]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding=ConvergenceConstants.ENCODING, newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator=ConvergenceConstants.LINE_END)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    for instance in ConvergenceConstants.INSTANCES:
        rows = instance_table(instance_curves(instance))
        path = ConvergenceConstants.OUTPUT_DIR / ConvergenceConstants.OUTPUT_TEMPLATE.format(instance=instance)
        write_table(rows, path)
        print(f"{path} : {len(rows)} lignes")


if __name__ == "__main__":
    main()
