"""Base prolongée : la configuration économique de Mély sur bench_3, de 26 à 80 générations (étape 10k).

Usage, depuis la racine du dépôt :

    python -m experiments.analysis.analyze_bench3_base_prolongee

Rapport : ``experiments/analysis/bench3_base_prolongee.md``.

La série ``bench3_base_prolongee`` (21 graines) reprend la configuration économique validée par Mély
(``bench3_validation``) avec 80 générations au lieu de 26. Le moteur est déterministe à graine égale (limites
d'effort en temps déterministe) et le nombre de générations ne change pas les 26 premières : la génération 26 d'une
exécution prolongée **est** l'exécution de base. On le vérifie contre ``bench3_validation``, puis on compare, graine
par graine :

    - le meilleur coût aux générations 26 et 80 (test de Wilcoxon apparié, loi exacte) ;
    - la génération de la dernière amélioration (la troncature à 26 générations est-elle réelle ?) ;
    - l'effort cumulé par génération (propagations, temps déterministe, temps de résolution) : la courbe coût /
      effort, et le rendement de l'effort supplémentaire ;
    - l'effort pour atteindre un coût donné.

Les deux métriques de comparaison sont les **propagations** et le **temps déterministe** cumulés : elles ne dépendent
pas de la machine ni de sa charge. Le temps de résolution n'est donné qu'à titre indicatif.

On situe enfin le résultat par rapport au témoin CP-SAT seul à 1 thread (10g), à propagations égales : son temps
déterministe n'est pas enregistré solution par solution. Le témoin portefeuille (10j) n'est pas encore mesuré.
"""

import json
import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from experiments.analysis.analyze_bench3_cpsat_alone import best_at_effort, load_cpsat_runs
from experiments.analysis.analyze_random_witness import wilcoxon_signed_rank
from experiments.drivers.run_cpsat_alone import CpSatAloneResultKeys
from experiments.drivers.run_experiment import ResultKeys
from src.config import ProjectPaths
from src.observability.collectors import SolverEffortFields


class ProlongedConstants:
    """Constantes de l'analyse de la base prolongée."""

    SERIES: str = "bench3_base_prolongee"
    BASE_SERIES: str = "bench3_validation"
    OPTIMUM: int = 16
    SEEDS: tuple[int, ...] = tuple(range(21))
    BASE_GENERATIONS: int = 26
    PROLONGED_GENERATIONS: int = 80
    # Générations où l'on relève le coût et l'effort médians.
    CHECKPOINTS: tuple[int, ...] = (0, 5, 10, 15, 20, 26, 35, 45, 55, 65, 80)
    # Tranches de générations pour le rendement de l'effort (bornes : fin de la génération de début, exclue). La
    # première part de la génération 10, où la population médiane est déjà faisable : avant, la baisse du coût mesure
    # la réparation des violations de couverture, pas l'optimisation.
    WINDOWS: tuple[tuple[int, int], ...] = ((10, 26), (26, 53), (53, 80))
    # Un coût à partir de ce seuil signale une violation de la couverture « au moins 1 » (pénalité du modèle
    # assoupli, PenaltyWeights) : on l'affiche comme « infaisable ».
    INFEASIBLE_THRESHOLD: int = 1_000_000
    INFEASIBLE_TEXT: str = "infaisable"
    # Coûts cibles pour l'effort à atteindre.
    TARGETS: tuple[int, ...] = (60, 40, 30, 25, 20)
    RESULTS_GLOB_TEMPLATE: str = "**/{series}_s*.json"
    SERIES_SEPARATOR: str = "_s"
    ENCODING: str = "utf-8"
    MILLION: float = 1e6
    # Champs des statistiques de coût par génération (CostStatisticsCollector).
    COST_STATISTICS_GENERATION: str = "generation"
    COST_STATISTICS_MIN: str = "total_min"
    SEED: str = "master_seed"
    EFFORT_FIELDS: tuple[str, ...] = (
        SolverEffortFields.CALLS,
        SolverEffortFields.PROPAGATIONS,
        SolverEffortFields.DETERMINISTIC_TIME,
        SolverEffortFields.SOLVE_TIME_SECONDS,
    )


class ProlongedMessages:
    """Gabarits des messages d'erreur de l'analyse."""

    WRONG_SEEDS: str = "Série {series} : graines {found} trouvées, {expected} attendues."
    MISSING_PER_GENERATION: str = (
        "Exécution {series} graine {seed} : effort ou coût par génération absent ou incomplet "
        "({effort} enregistrements d'effort, {costs} de coût)."
    )
    GENERATION_OUT_OF_RANGE: str = "Génération {generation} hors de la trajectoire (0 à {last})."


class ProlongedAnalysisError(Exception):
    """Les résultats de la série ne permettent pas l'analyse (graines manquantes, données par génération absentes)."""


@dataclass(frozen=True)
class GenerationPoint:
    """L'état d'une exécution à la fin d'une génération : l'effort cumulé depuis le début (génération 0 comprise) et
    le meilleur coût trouvé jusque-là."""

    generation: int
    effort: dict[str, float]
    best_cost: int


@dataclass(frozen=True)
class SeedSummary:
    """Ce qu'on retient d'une graine pour la comparaison 26 / 80 générations."""

    seed: int
    cost_at_base: int
    cost_at_end: int
    last_improvement: int
    effort_at_base: dict[str, float]
    effort_at_end: dict[str, float]


# ---------------------------------------------------------------------------------------------------------------------
# Lecture
# ---------------------------------------------------------------------------------------------------------------------

def load_series(series: str, root: Path = ProjectPaths.EXPERIMENT_RESULTS_DIR,
                seeds: Sequence[int] = ProlongedConstants.SEEDS) -> list[dict[str, Any]]:
    """Les exécutions de ``series``, une par graine, rangées par graine.

    Raises:
        ProlongedAnalysisError: si les graines trouvées ne sont pas exactement ``seeds``.
    """
    pattern = ProlongedConstants.RESULTS_GLOB_TEMPLATE.format(series=series)
    runs = [json.loads(path.read_text(encoding=ProlongedConstants.ENCODING)) for path in sorted(root.glob(pattern))]
    runs.sort(key=seed_of)
    found = [seed_of(run) for run in runs]
    if found != list(seeds):
        raise ProlongedAnalysisError(ProlongedMessages.WRONG_SEEDS.format(
            series=series, found=found, expected=list(seeds)
        ))
    return runs


def seed_of(run: dict[str, Any]) -> int:
    return run[ResultKeys.SETTINGS][ProlongedConstants.SEED]


# ---------------------------------------------------------------------------------------------------------------------
# Trajectoires
# ---------------------------------------------------------------------------------------------------------------------

def trajectory(run: dict[str, Any]) -> list[GenerationPoint]:
    """Par génération : l'effort cumulé et le meilleur coût trouvé jusque-là.

    Le meilleur coût est le minimum courant des meilleurs coûts de la population : un restart garde l'élite, mais le
    minimum courant rend la trajectoire monotone même sans cette garantie. Un champ d'effort que le solveur ne
    rapporte pas (``None``) compte pour zéro.

    Raises:
        ProlongedAnalysisError: si l'effort ou le coût par génération manque, ou si leurs longueurs diffèrent.
    """
    efforts = run.get(ResultKeys.SOLVER_EFFORT_BY_GENERATION, [])
    costs = sorted(run.get(ResultKeys.COST_STATISTICS, []),
                   key=lambda record: record[ProlongedConstants.COST_STATISTICS_GENERATION])
    if not efforts or len(efforts) != len(costs):
        raise ProlongedAnalysisError(ProlongedMessages.MISSING_PER_GENERATION.format(
            series=run.get(ResultKeys.EXPERIMENT), seed=seed_of(run), effort=len(efforts), costs=len(costs)
        ))
    cumulative = {field: 0.0 for field in ProlongedConstants.EFFORT_FIELDS}
    best: int | None = None
    points = []
    for effort, cost in zip(efforts, costs):
        for field in ProlongedConstants.EFFORT_FIELDS:
            cumulative[field] += effort[field] or 0
        population_best = cost[ProlongedConstants.COST_STATISTICS_MIN]
        best = population_best if best is None else min(best, population_best)
        points.append(GenerationPoint(cost[ProlongedConstants.COST_STATISTICS_GENERATION], dict(cumulative), best))
    return points


def point_at(points: Sequence[GenerationPoint], generation: int) -> GenerationPoint:
    """Le point de la génération ``generation``.

    Raises:
        ProlongedAnalysisError: si la génération est hors de la trajectoire.
    """
    for point in points:
        if point.generation == generation:
            return point
    raise ProlongedAnalysisError(ProlongedMessages.GENERATION_OUT_OF_RANGE.format(
        generation=generation, last=points[-1].generation if points else None
    ))


def last_improvement(points: Sequence[GenerationPoint]) -> int:
    """La génération où le meilleur coût a baissé pour la dernière fois (0 s'il n'a jamais baissé)."""
    last = points[0].generation
    for previous, current in zip(points, points[1:]):
        if current.best_cost < previous.best_cost:
            last = current.generation
    return last


def effort_to_reach(points: Sequence[GenerationPoint], field: str, cost: int) -> float | None:
    """L'effort cumulé à la fin de la première génération où le meilleur coût est ≤ ``cost`` ; ``None`` sinon."""
    for point in points:
        if point.best_cost <= cost:
            return point.effort[field]
    return None


def summarize(run: dict[str, Any], base_generation: int = ProlongedConstants.BASE_GENERATIONS) -> SeedSummary:
    points = trajectory(run)
    base = point_at(points, base_generation)
    end = points[-1]
    return SeedSummary(
        seed=seed_of(run),
        cost_at_base=base.best_cost,
        cost_at_end=end.best_cost,
        last_improvement=last_improvement(points),
        effort_at_base=base.effort,
        effort_at_end=end.effort,
    )


def window_yield(points: Sequence[GenerationPoint], start: int, end: int, field: str) -> tuple[int, float]:
    """La baisse du meilleur coût et l'effort dépensé entre la fin de la génération ``start`` et celle de ``end``."""
    first = point_at(points, start)
    last = point_at(points, end)
    return first.best_cost - last.best_cost, last.effort[field] - first.effort[field]


def base_matches(prolonged: Sequence[dict[str, Any]], base: Sequence[dict[str, Any]],
                 base_generation: int = ProlongedConstants.BASE_GENERATIONS) -> list[tuple[int, int, int]]:
    """Graine par graine : (graine, coût de la série de base, meilleur coût de la série prolongée à la génération
    ``base_generation``). Égaux si le moteur est reproductible et que le préfixe ne dépend pas du nombre de
    générations."""
    base_by_seed = {seed_of(run): run for run in base}
    matches = []
    for run in prolonged:
        seed = seed_of(run)
        if seed not in base_by_seed:
            continue
        base_cost = base_by_seed[seed][ResultKeys.BEST][ResultKeys.BEST_COST][ResultKeys.TOTAL]
        matches.append((seed, base_cost, point_at(trajectory(run), base_generation).best_cost))
    return matches


# ---------------------------------------------------------------------------------------------------------------------
# Rapport
# ---------------------------------------------------------------------------------------------------------------------

def quartiles(values: Sequence[float]) -> tuple[float, float, float]:
    """Premier quartile, médiane et troisième quartile (méthode inclusive)."""
    first, middle, third = statistics.quantiles(values, n=4, method="inclusive")
    return first, middle, third


def millions(value: float) -> float:
    return value / ProlongedConstants.MILLION


def cost_text(cost: float) -> str:
    """Un coût pour le rapport : « infaisable » à partir de ``ProlongedConstants.INFEASIBLE_THRESHOLD``."""
    if cost >= ProlongedConstants.INFEASIBLE_THRESHOLD:
        return ProlongedConstants.INFEASIBLE_TEXT
    return f"{cost:g}"


def print_reproducibility(matches: Sequence[tuple[int, int, int]]) -> None:
    equal = sum(1 for _, base_cost, prolonged_cost in matches if base_cost == prolonged_cost)
    print("## Le préfixe de 26 générations reproduit-il la série de base ?\n")
    print(f"{equal} graines sur {len(matches)} : même meilleur coût à la génération 26 que `bench3_validation`.\n")
    differing = [match for match in matches if match[1] != match[2]]
    if differing:
        print("| Graine | bench3_validation | Base prolongée, génération 26 |")
        print("|---:|---:|---:|")
        for seed, base_cost, prolonged_cost in differing:
            print(f"| {seed} | {base_cost} | {prolonged_cost} |")
        print()


def print_per_seed(summaries: Sequence[SeedSummary]) -> None:
    print("## Par graine\n")
    print("| Graine | Coût à 26 | Coût à 80 | Dernière amélioration | M propagations à 26 | à 80 | "
          "solveTime à 26 (s) | à 80 (s) |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|")
    for summary in summaries:
        print(f"| {summary.seed} | {summary.cost_at_base} | {summary.cost_at_end} | {summary.last_improvement} | "
              f"{millions(summary.effort_at_base[SolverEffortFields.PROPAGATIONS]):.0f} | "
              f"{millions(summary.effort_at_end[SolverEffortFields.PROPAGATIONS]):.0f} | "
              f"{summary.effort_at_base[SolverEffortFields.SOLVE_TIME_SECONDS]:.0f} | "
              f"{summary.effort_at_end[SolverEffortFields.SOLVE_TIME_SECONDS]:.0f} |")
    print()


def print_comparison(summaries: Sequence[SeedSummary]) -> None:
    base_costs = [summary.cost_at_base for summary in summaries]
    end_costs = [summary.cost_at_end for summary in summaries]
    improved = sum(1 for summary in summaries if summary.cost_at_end < summary.cost_at_base)
    w_plus, p_value, nonzero = wilcoxon_signed_rank([b - e for b, e in zip(base_costs, end_costs)])
    lasts = [summary.last_improvement for summary in summaries]
    print("## 26 contre 80 générations\n")
    print("| | 26 générations | 80 générations |")
    print("|---|---:|---:|")
    print(f"| Coût : min / Q1 / médiane / Q3 / max | {min(base_costs)} / "
          + " / ".join(f"{v:g}" for v in quartiles(base_costs)) + f" / {max(base_costs)} | {min(end_costs)} / "
          + " / ".join(f"{v:g}" for v in quartiles(end_costs)) + f" / {max(end_costs)} |")
    print(f"| Coût moyen | {statistics.mean(base_costs):.2f} | {statistics.mean(end_costs):.2f} |")
    print(f"| Optimum ({ProlongedConstants.OPTIMUM}) atteint | "
          f"{sum(c <= ProlongedConstants.OPTIMUM for c in base_costs)} | "
          f"{sum(c <= ProlongedConstants.OPTIMUM for c in end_costs)} |")
    for field, label, scale in (
            (SolverEffortFields.PROPAGATIONS, "Propagations médianes (M)", millions),
            (SolverEffortFields.DETERMINISTIC_TIME, "Temps déterministe médian", float),
            (SolverEffortFields.SOLVE_TIME_SECONDS, "solveTime médian (s)", float),
            (SolverEffortFields.CALLS, "Appels médians", float)):
        print(f"| {label} | {scale(statistics.median(s.effort_at_base[field] for s in summaries)):.0f} | "
              f"{scale(statistics.median(s.effort_at_end[field] for s in summaries)):.0f} |")
    print()
    print(f"- Graines améliorées après la génération 26 : **{improved} sur {len(summaries)}**.")
    print(f"- Wilcoxon apparié (coût à 26 moins coût à 80) : W+ = {w_plus:g}, n = {nonzero} différences non nulles, "
          f"p = {p_value:.2g} (bilatéral, loi exacte).")
    print(f"- Dernière amélioration : médiane génération {statistics.median(lasts):g}, "
          f"Q1–Q3 {quartiles(lasts)[0]:g}–{quartiles(lasts)[2]:g}, max {max(lasts)} ; "
          f"{sum(last > ProlongedConstants.BASE_GENERATIONS for last in lasts)} graines après la génération 26.\n")


def print_curve(trajectories: Sequence[Sequence[GenerationPoint]]) -> None:
    print("## Courbe coût / effort (médianes sur les graines)\n")
    print("| Génération | Coût médian (Q1–Q3) | M propagations | Temps déterministe | solveTime (s) | Appels |")
    print("|---:|---:|---:|---:|---:|---:|")
    for generation in ProlongedConstants.CHECKPOINTS:
        points = [point_at(points, generation) for points in trajectories]
        costs = [point.best_cost for point in points]
        first, middle, third = quartiles(costs)

        def median_effort(field: str) -> float:
            return statistics.median(point.effort[field] for point in points)

        print(f"| {generation} | {cost_text(middle)} ({cost_text(first)}–{cost_text(third)}) | "
              f"{millions(median_effort(SolverEffortFields.PROPAGATIONS)):.0f} | "
              f"{median_effort(SolverEffortFields.DETERMINISTIC_TIME):.0f} | "
              f"{median_effort(SolverEffortFields.SOLVE_TIME_SECONDS):.0f} | "
              f"{median_effort(SolverEffortFields.CALLS):.0f} |")
    print()


def print_yield(trajectories: Sequence[Sequence[GenerationPoint]]) -> None:
    print("## Rendement de l'effort, par tranche de générations\n")
    print("| Tranche | Baisse médiane du coût | Graines qui baissent | M propagations médianes | "
          "Temps déterministe médian | solveTime médian (s, indicatif) |")
    print("|---|---:|---:|---:|---:|---:|")
    for start, end in ProlongedConstants.WINDOWS:
        yields = [window_yield(points, start, end, SolverEffortFields.PROPAGATIONS) for points in trajectories]
        units = [window_yield(points, start, end, SolverEffortFields.DETERMINISTIC_TIME)[1] for points in trajectories]
        times = [window_yield(points, start, end, SolverEffortFields.SOLVE_TIME_SECONDS)[1] for points in trajectories]
        drops = [drop for drop, _ in yields]
        print(f"| {start} → {end} | {statistics.median(drops):g} | {sum(drop > 0 for drop in drops)} | "
              f"{millions(statistics.median(effort for _, effort in yields)):.0f} | {statistics.median(units):.0f} | "
              f"{statistics.median(times):.0f} |")
    print()


def print_effort_to_reach(trajectories: Sequence[Sequence[GenerationPoint]]) -> None:
    print("## Effort pour atteindre un coût\n")
    print("| Coût visé | Graines qui l'atteignent | M propagations médianes (parmi elles) | "
          "Temps déterministe médian (parmi elles) | Génération médiane |")
    print("|---:|---:|---:|---:|---:|")
    for target in ProlongedConstants.TARGETS:
        reached = [(effort_to_reach(points, SolverEffortFields.PROPAGATIONS, target),
                    effort_to_reach(points, SolverEffortFields.DETERMINISTIC_TIME, target),
                    next((p.generation for p in points if p.best_cost <= target), None)) for points in trajectories]
        reached = [values for values in reached if values[0] is not None]
        if reached:
            print(f"| {target} | {len(reached)} | {millions(statistics.median(p for p, _, _ in reached)):.0f} | "
                  f"{statistics.median(u for _, u, _ in reached):.0f} | "
                  f"{statistics.median(g for _, _, g in reached):g} |")
        else:
            print(f"| {target} | 0 | — | — | — |")
    print()


def print_cpsat_witness(summaries: Sequence[SeedSummary], cpsat_runs: Sequence[dict[str, Any]]) -> None:
    keys = CpSatAloneResultKeys
    print("## Témoin CP-SAT seul, 1 thread (10g), à propagations égales\n")
    print("| Effort du mémétique | M propagations médianes | Coût médian du mémétique | "
          "CP-SAT seul au même effort (modèle/graine : coût) |")
    print("|---|---:|---:|---|")
    for label, efforts, costs in (
            ("26 générations", [s.effort_at_base for s in summaries], [s.cost_at_base for s in summaries]),
            ("80 générations", [s.effort_at_end for s in summaries], [s.cost_at_end for s in summaries])):
        budget = statistics.median(effort[SolverEffortFields.PROPAGATIONS] for effort in efforts)
        cells = []
        for run in sorted(cpsat_runs, key=lambda r: (r[keys.MODEL], r[keys.SEED])):
            best = best_at_effort(run[keys.SOLUTIONS], keys.PROPAGATIONS, budget)
            cells.append(f"{run[keys.MODEL]}/s{run[keys.SEED]} : {'aucune' if best is None else best}")
        print(f"| {label} | {millions(budget):.0f} | {statistics.median(costs):g} | " + " ; ".join(cells) + " |")
    print()


def main() -> None:
    runs = load_series(ProlongedConstants.SERIES)
    base_runs = load_series(ProlongedConstants.BASE_SERIES)
    trajectories = [trajectory(run) for run in runs]
    summaries = [summarize(run) for run in runs]
    print_reproducibility(base_matches(runs, base_runs))
    print_comparison(summaries)
    print_curve(trajectories)
    print_yield(trajectories)
    print_effort_to_reach(trajectories)
    print_per_seed(summaries)
    print_cpsat_witness(summaries, load_cpsat_runs(sorted(ProjectPaths.EXPERIMENT_RESULTS_DIR.glob("**/*.json"))))


if __name__ == "__main__":
    main()
