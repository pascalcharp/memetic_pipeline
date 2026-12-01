"""Comparer un levier à sa base, graine par graine, à budget d'effort égal (étape 10k).

Usage, depuis la racine du dépôt :

    python -m experiments.analysis.compare_at_budget BASE LEVIER [--budgets 100 330] [--metric deterministic_time]
        [--seeds 21]

    python -m experiments.analysis.compare_at_budget bench3_base_budget bench3_modele_dur

``BASE`` et ``LEVIER`` sont deux séries de ``run_experiment`` (préfixes des fichiers de résultats), avec les mêmes
graines, exécutées sur la même machine (l'effort n'est reproductible qu'à environ 1 % près d'une architecture à
l'autre, voir ``bench3_base_prolongee.md``).

Pour chaque budget, le coût d'une exécution est le meilleur coût trouvé **dans le budget** : à la fin de la dernière
génération dont l'effort cumulé ne dépasse pas le budget. Les séries arrêtées par ``EffortBudget`` au plus grand
budget contiennent donc aussi les plus petits : leur trajectoire en est un préfixe.

Sorties : coût dans chaque budget (quartiles, graines gagnées, test de Wilcoxon apparié, loi exacte), générations
atteintes, effort pour atteindre des coûts cibles, et part des appels au ``LocalSolver`` faits sur des individus
faisables (``feasibility_rates``).
"""

import argparse
import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from experiments.analysis.analyze_bench3_base_prolongee import (
    GenerationPoint,
    ProlongedConstants,
    cost_text,
    effort_to_reach,
    load_series,
    quartiles,
    seed_of,
    trajectory,
)
from experiments.analysis.analyze_random_witness import wilcoxon_signed_rank
from experiments.drivers.run_experiment import ResultKeys
from src.memetic.termination import EffortMetrics


class BudgetComparisonDefaults:
    """Valeurs par défaut de la comparaison."""

    # Effort médian de la base économique à 26 et à 80 générations (bench3_base_prolongee.md, section 5).
    BUDGETS: tuple[float, ...] = (100.0, 330.0)
    METRIC: str = EffortMetrics.DETERMINISTIC_TIME
    TARGETS: tuple[int, ...] = (40, 35, 30, 25, 20)
    # Nombre de graines des séries (0 à SEED_COUNT − 1) ; les essais exploratoires en ont moins.
    SEED_COUNT: int = len(ProlongedConstants.SEEDS)
    # Champs de feasibility_rates (FeasibilityRateCollector).
    RATE_COUNT: str = "count"
    RATE_FEASIBLE_BEFORE: str = "feasible_before"
    RATE_SCOPE: str = "scope"
    CUMULATIVE_SCOPE: str = "cumulative"


class BudgetComparisonMessages:
    """Gabarits des messages d'erreur de la comparaison."""

    NOT_PAIRED: str = "Les séries {base} et {lever} n'ont pas les mêmes graines : {base_seeds} contre {lever_seeds}."
    BUDGET_BEFORE_FIRST_GENERATION: str = (
        "Graine {seed} : le budget {budget} est inférieur à l'effort de la génération 0 ({effort})."
    )


class BudgetComparisonError(Exception):
    """Les deux séries ne se comparent pas (graines différentes, budget trop petit)."""


@dataclass(frozen=True)
class PairedCosts:
    """Les coûts des deux séries dans un budget, graine par graine, dans l'ordre des graines."""

    budget: float
    seeds: tuple[int, ...]
    base: tuple[int, ...]
    lever: tuple[int, ...]

    def lever_wins(self) -> int:
        return sum(1 for b, l in zip(self.base, self.lever) if l < b)

    def base_wins(self) -> int:
        return sum(1 for b, l in zip(self.base, self.lever) if b < l)

    def wilcoxon(self) -> tuple[float, float, int]:
        """W+, valeur p bilatérale exacte et nombre de différences non nulles, sur base moins levier : W+ grand si le
        levier fait mieux."""
        return wilcoxon_signed_rank([b - l for b, l in zip(self.base, self.lever)])


# ---------------------------------------------------------------------------------------------------------------------
# Calculs
# ---------------------------------------------------------------------------------------------------------------------

def point_within_budget(points: Sequence[GenerationPoint], metric: str, budget: float) -> GenerationPoint:
    """Le point de la dernière génération dont l'effort cumulé ne dépasse pas ``budget``.

    Raises:
        BudgetComparisonError: si même la génération 0 dépasse le budget.
    """
    within = [point for point in points if point.effort[metric] <= budget]
    if not within:
        raise BudgetComparisonError(BudgetComparisonMessages.BUDGET_BEFORE_FIRST_GENERATION.format(
            seed="?", budget=budget, effort=points[0].effort[metric] if points else None
        ))
    return within[-1]


def paired_costs(base_runs: Sequence[dict[str, Any]], lever_runs: Sequence[dict[str, Any]], metric: str,
                 budget: float) -> PairedCosts:
    """Les coûts des deux séries dans ``budget``, appariés par graine.

    Raises:
        BudgetComparisonError: si les graines diffèrent, ou si un budget précède la génération 0 d'une exécution.
    """
    base_seeds = [seed_of(run) for run in base_runs]
    lever_seeds = [seed_of(run) for run in lever_runs]
    if base_seeds != lever_seeds:
        raise BudgetComparisonError(BudgetComparisonMessages.NOT_PAIRED.format(
            base=base_runs[0].get(ResultKeys.EXPERIMENT) if base_runs else None,
            lever=lever_runs[0].get(ResultKeys.EXPERIMENT) if lever_runs else None,
            base_seeds=base_seeds, lever_seeds=lever_seeds,
        ))

    def costs(runs: Sequence[dict[str, Any]]) -> tuple[int, ...]:
        values = []
        for run in runs:
            try:
                values.append(point_within_budget(trajectory(run), metric, budget).best_cost)
            except BudgetComparisonError as error:
                raise BudgetComparisonError(BudgetComparisonMessages.BUDGET_BEFORE_FIRST_GENERATION.format(
                    seed=seed_of(run), budget=budget, effort=trajectory(run)[0].effort[metric]
                )) from error
        return tuple(values)

    return PairedCosts(budget, tuple(base_seeds), costs(base_runs), costs(lever_runs))


def feasible_input_share(run: dict[str, Any]) -> float:
    """La part des appels au ``LocalSolver`` faits sur une entrée faisable, toutes origines confondues."""
    records = [record for record in run[ResultKeys.FEASIBILITY_RATES]
               if record[BudgetComparisonDefaults.RATE_SCOPE] == BudgetComparisonDefaults.CUMULATIVE_SCOPE]
    calls = sum(record[BudgetComparisonDefaults.RATE_COUNT] for record in records)
    feasible = sum(record[BudgetComparisonDefaults.RATE_FEASIBLE_BEFORE] for record in records)
    return feasible / calls if calls else 0.0


# ---------------------------------------------------------------------------------------------------------------------
# Rapport
# ---------------------------------------------------------------------------------------------------------------------

def costs_summary(costs: Sequence[int]) -> str:
    first, middle, third = quartiles(costs)
    return (f"{cost_text(min(costs))} / {cost_text(first)} / {cost_text(middle)} / {cost_text(third)} / "
            f"{cost_text(max(costs))}")


def print_costs(pairs: Sequence[PairedCosts], base: str, lever: str, metric: str) -> None:
    print(f"## Coût dans le budget ({metric})\n")
    print(f"| Budget | {base} : min / Q1 / médiane / Q3 / max | {lever} : min / Q1 / médiane / Q3 / max | "
          "Levier meilleur / égal / pire | Wilcoxon (base − levier) |")
    print("|---:|---|---|---|---|")
    for pair in pairs:
        w_plus, p_value, nonzero = pair.wilcoxon()
        ties = len(pair.seeds) - pair.lever_wins() - pair.base_wins()
        print(f"| {pair.budget:g} | {costs_summary(pair.base)} | {costs_summary(pair.lever)} | "
              f"{pair.lever_wins()} / {ties} / {pair.base_wins()} | W+ = {w_plus:g}, n = {nonzero}, p = {p_value:.2g} |")
    print()


def print_generations(base_runs: Sequence[dict[str, Any]], lever_runs: Sequence[dict[str, Any]], base: str,
                      lever: str, metric: str, budgets: Sequence[float]) -> None:
    print("## Générations atteintes dans le budget (médiane, min–max)\n")
    print(f"| Budget | {base} | {lever} |")
    print("|---:|---:|---:|")
    for budget in budgets:
        cells = []
        for runs in (base_runs, lever_runs):
            generations = [point_within_budget(trajectory(run), metric, budget).generation for run in runs]
            cells.append(f"{statistics.median(generations):g} ({min(generations)}–{max(generations)})")
        print(f"| {budget:g} | " + " | ".join(cells) + " |")
    print()


def print_effort_to_reach(base_runs: Sequence[dict[str, Any]], lever_runs: Sequence[dict[str, Any]], base: str,
                          lever: str, metric: str) -> None:
    print(f"## Effort pour atteindre un coût ({metric}, médiane parmi les graines qui l'atteignent)\n")
    print(f"| Coût visé | {base} : graines, effort | {lever} : graines, effort |")
    print("|---:|---|---|")
    for target in BudgetComparisonDefaults.TARGETS:
        cells = []
        for runs in (base_runs, lever_runs):
            efforts = [effort_to_reach(trajectory(run), metric, target) for run in runs]
            reached = [effort for effort in efforts if effort is not None]
            cells.append(f"{len(reached)}, {statistics.median(reached):.0f}" if reached else "0, —")
        print(f"| {target} | " + " | ".join(cells) + " |")
    print()


def print_feasible_share(base_runs: Sequence[dict[str, Any]], lever_runs: Sequence[dict[str, Any]], base: str,
                         lever: str) -> None:
    print("## Part des appels au LocalSolver sur des entrées faisables (médiane, min–max)\n")
    for name, runs in ((base, base_runs), (lever, lever_runs)):
        shares = [feasible_input_share(run) for run in runs]
        print(f"- {name} : {statistics.median(shares):.1%} ({min(shares):.1%}–{max(shares):.1%})")
    print()


def print_per_seed(pairs: Sequence[PairedCosts]) -> None:
    print("## Par graine\n")
    print("| Graine | " + " | ".join(f"base / levier à {pair.budget:g}" for pair in pairs) + " |")
    print("|---:|" + "---|" * len(pairs))
    for index, seed in enumerate(pairs[0].seeds):
        print(f"| {seed} | " + " | ".join(f"{pair.base[index]} / {pair.lever[index]}" for pair in pairs) + " |")
    print()


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m experiments.analysis.compare_at_budget",
                                     description="Compare un levier à sa base, graine par graine, à budget égal.")
    parser.add_argument("base", help="série de référence (préfixe des fichiers de résultats)")
    parser.add_argument("lever", help="série du levier")
    parser.add_argument("--budgets", type=float, nargs="+", default=list(BudgetComparisonDefaults.BUDGETS))
    parser.add_argument("--metric", choices=EffortMetrics.ALL, default=BudgetComparisonDefaults.METRIC)
    parser.add_argument("--seeds", type=int, default=BudgetComparisonDefaults.SEED_COUNT,
                        help="nombre de graines des deux séries (graines 0 à SEEDS − 1)")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    arguments = parse_arguments(argv)
    seeds = range(arguments.seeds)
    base_runs = load_series(arguments.base, seeds=seeds)
    lever_runs = load_series(arguments.lever, seeds=seeds)
    pairs = [paired_costs(base_runs, lever_runs, arguments.metric, budget) for budget in arguments.budgets]
    print_costs(pairs, arguments.base, arguments.lever, arguments.metric)
    print_generations(base_runs, lever_runs, arguments.base, arguments.lever, arguments.metric, arguments.budgets)
    print_effort_to_reach(base_runs, lever_runs, arguments.base, arguments.lever, arguments.metric)
    print_feasible_share(base_runs, lever_runs, arguments.base, arguments.lever)
    print_per_seed(pairs)


if __name__ == "__main__":
    main()
