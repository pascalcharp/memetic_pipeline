"""Comparaison des configurations de bench_4 a effort egal."""

import math
from statistics import median
from typing import Any

from experiments.analysis.analyze_bench4 import (
    ECONOMIQUE, BUDGET, VOISINAGE, CANDIDATE,
    QUALITE, SANS_LS, GENERATION_CHECKPOINTS,
    load_results,
)
from experiments.analysis.analyze_random_witness import wilcoxon_signed_rank

METRICS = ("deterministic_time", "propagations")

COMPARISONS = (
    (ECONOMIQUE, BUDGET),
    (SANS_LS, ECONOMIQUE),
    (ECONOMIQUE, VOISINAGE),
    (BUDGET, CANDIDATE),
    (VOISINAGE, CANDIDATE),
    (QUALITE, CANDIDATE),
)

BUDGETS = {
    "deterministic_time": (
        50, 75, 100, 250, 500, 1000,
        1500, 2000, 2500, 2800,
    ),
    "propagations": (
        100_000_000,
        200_000_000,
        250_000_000,
        500_000_000,
        1_000_000_000,
        2_000_000_000,
        4_000_000_000,
        6_000_000_000,
    ),
}


class EffortMessages:
    """Messages d'erreur des trajectoires."""

    INCOMPLETE = "Trajectoire incomplete"
    DUPLICATE_EFFORT = "Efforts dupliques"
    DUPLICATE_COST = "Couts dupliques"
    INVALID_EFFORT = "Effort invalide : {metric}"
    INCONSISTENT_TOTAL = "Effort cumule incoherent : {metric}"


def trajectory(
    run: dict[str, Any],
    metric: str,
) -> list[tuple[int, float, int]]:
    """Construit la trajectoire du meilleur cout et de l'effort cumule."""
    efforts = {
        event["generation"]: event
        for event in run["solver_effort_by_generation"]
    }

    costs = {
        event["generation"]: event
        for event in run["cost_statistics"]
    }

    expected = set(range(run["generations"] + 1))

    if set(efforts) != expected or set(costs) != expected:
        raise ValueError(EffortMessages.INCOMPLETE)

    if len(efforts) != len(run["solver_effort_by_generation"]):
        raise ValueError(EffortMessages.DUPLICATE_EFFORT)

    if len(costs) != len(run["cost_statistics"]):
        raise ValueError(EffortMessages.DUPLICATE_COST)

    cumulative = 0.0
    best = float("inf")
    points = []

    for generation in sorted(expected):
        value = efforts[generation][metric]

        if value is None and efforts[generation]["calls"] == 0:
            value = 0

        if value is None or not math.isfinite(value) or value < 0:
            raise ValueError(EffortMessages.INVALID_EFFORT.format(metric=metric))

        cumulative += value
        best = min(best, costs[generation]["total_min"])

        points.append((generation, cumulative, best))

    if not math.isclose(
        cumulative,
        run["solver_effort"][metric],
        rel_tol=1e-8,
        abs_tol=1e-6,
    ):
        raise ValueError(EffortMessages.INCONSISTENT_TOTAL.format(metric=metric))

    return points


def best_at(
    points: list[tuple[int, float, int]],
    budget: float,
) -> tuple[int, int] | None:
    """Retourne la derniere generation et son meilleur cout dans le budget."""
    eligible = [
        (generation, cost)
        for generation, effort, cost in points
        if effort <= budget
    ]

    return eligible[-1] if eligible else None


def feasible_at(
    run: dict[str, Any],
    generation: int,
) -> bool:
    """Indique si une solution faisable a ete trouvee avant cette generation."""
    return any(
        event["generation"] <= generation
        and event["feasible_count"] > 0
        for event in run["cost_statistics"]
    )


def main() -> None:
    """Compare les series aux budgets communs disponibles."""
    groups = load_results()

    for metric in METRICS:
        print(f"\n===== {metric.upper()} =====")

        trajectories = {
            group: {
                seed: trajectory(run, metric)
                for seed, run in runs.items()
            }
            for group, runs in groups.items()
        }

        for a, b in COMPARISONS:
            print(f"\n--- {a} -> {b} ---")

            for budget in BUDGETS[metric]:
                all_points = [
                    points
                    for group in (a, b)
                    for points in trajectories[group].values()
                ]

                if any(p[-1][1] < budget for p in all_points):
                    continue

                pairs = []
                feasible_a = 0
                feasible_b = 0

                for seed in sorted(groups[a]):
                    first = best_at(trajectories[a][seed], budget)
                    second = best_at(trajectories[b][seed], budget)

                    if first is not None and second is not None:
                        pairs.append((first, second))
                        feasible_a += feasible_at(
                            groups[a][seed], first[0]
                        )
                        feasible_b += feasible_at(
                            groups[b][seed], second[0]
                        )

                print(f"\nBudget : {budget}")
                seed_count = len(groups[a])

                print(f"Paires observables : {len(pairs)}/{seed_count}")

                if pairs:
                    print(
                        f"Graines faisables {a} : "
                        f"{feasible_a}/{len(pairs)} "
                        f"({100 * feasible_a / len(pairs):.2f} %)"
                    )
                    print(
                        f"Graines faisables {b} : "
                        f"{feasible_b}/{len(pairs)} "
                        f"({100 * feasible_b / len(pairs):.2f} %)"
                    )

                if len(pairs) != seed_count:
                    print("Comparaison complete indisponible.")
                    continue

                costs_a = [first[1] for first, _ in pairs]
                costs_b = [second[1] for _, second in pairs]

                differences = [
                    second - first
                    for first, second in zip(costs_a, costs_b)
                ]

                print(f"Cout median {a} : {median(costs_a)}")
                print(f"Cout median {b} : {median(costs_b)}")

                print(f"Generation mediane {a} :", median(
                    first[0] for first, _ in pairs
                ))

                print(f"Generation mediane {b} :", median(
                    second[0] for _, second in pairs
                ))

                print("Ameliorations :", sum(d < 0 for d in differences))
                print("Egalites :", sum(d == 0 for d in differences))
                print("Degradations :", sum(d > 0 for d in differences))
                print("Difference mediane :", median(differences))

                w, p, n = wilcoxon_signed_rank(differences)

                print(f"Wilcoxon : W+={w}, p={p:.8g}, n={n}")

    print("\n===== DIVERSITE DES COUTS =====")

    for group, runs in groups.items():
        print(f"\n--- {group} ---")

        for generation in GENERATION_CHECKPOINTS:
            values = [
                event["distinct_costs"]
                for run in runs.values()
                for event in run["diversity"]
                if event["generation"] == generation
            ]

            print(f"G{generation:02d} : mediane={median(values)}")


if __name__ == "__main__":
    main()
