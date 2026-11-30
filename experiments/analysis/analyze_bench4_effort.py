"""Comparaison des configurations de bench_4 a effort egal."""

import json
import math
from pathlib import Path
from statistics import mean, median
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
    *,
    expected_terminal_effort: float = 0.0,
) -> list[tuple[int, float, int]]:
    """Construit la trajectoire du meilleur cout et de l'effort cumule.

    Un effort terminal non enregistre peut etre declare explicitement
    pour une execution historique affectee par le restart terminal.
    Cet effort ne produit aucun point supplementaire dans la trajectoire.
    """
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

    if (
        not math.isfinite(expected_terminal_effort)
        or expected_terminal_effort < 0
    ):
        raise ValueError(EffortMessages.INVALID_EFFORT.format(metric=metric))

    if not math.isclose(
        cumulative + expected_terminal_effort,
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


class ExtendedEconomicalStudy:
    """Parametres de la campagne economique prolongee sur bench_4."""

    GROUP = "economique_effort"
    METRIC = "deterministic_time"
    SEEDS = tuple(range(21))
    TARGET_BUDGET = 3000
    BUDGETS = (100, 250, 500, 1000, 1500, 2000, 2500, 2800)
    RESULTS = Path(__file__).resolve().parents[1] / "results"

    # Efforts des restarts terminaux absents des points observes.
    TERMINAL_EFFORTS = {
        10: 16.975699,
        12: 23.887738,
        16: 20.835826,
        17: 20.046930,
        19: 21.134580,
    }


def load_extended_economical() -> dict[int, dict[str, Any]]:
    """Charge la campagne prolongee sans modifier les resultats."""
    study = ExtendedEconomicalStudy
    runs = {}

    for path in sorted(study.RESULTS.rglob(
        f"bench4_{study.GROUP}_s*.json"
    )):
        run = json.loads(path.read_text(encoding="utf-8"))
        seed = run["settings"]["master_seed"]

        if seed in runs:
            raise ValueError(f"Doublon : {study.GROUP}, graine {seed}")

        if run["instance"] != "bench_4":
            raise ValueError(f"Instance invalide : {path}")

        if run["experiment"] != f"bench4_{study.GROUP}_s{seed:02d}":
            raise ValueError(f"Experience invalide : {path}")

        if run["git_dirty"] is True:
            raise ValueError(f"Code non propre : {path}")

        if run["solver_effort"][study.METRIC] < study.TARGET_BUDGET:
            raise ValueError(f"Budget non atteint : {path}")

        runs[seed] = run

    if set(runs) != set(study.SEEDS):
        raise ValueError("Graines invalides : economique_effort")

    return runs


def holm_adjustment(probabilities: dict[int, float]) -> dict[int, float]:
    """Correction de Holm pour une famille de tests."""
    ordered = sorted(probabilities.items(), key=lambda item: item[1])
    adjusted = {}
    previous = 0.0

    for i, (budget, probability) in enumerate(ordered):
        corrected = min(
            1.0,
            max(previous, (len(ordered) - i) * probability),
        )
        adjusted[budget] = corrected
        previous = corrected

    return adjusted


def analyze_extended_economical(
    candidate: dict[int, dict[str, Any]],
) -> None:
    """Compare les configurations aux budgets observes communs."""
    study = ExtendedEconomicalStudy
    economical = load_extended_economical()
    metric = study.METRIC

    if set(economical) != set(candidate):
        raise ValueError("Graines appariees invalides")

    te = {
        seed: trajectory(
            run,
            metric,
            expected_terminal_effort=study.TERMINAL_EFFORTS.get(seed, 0.0),
        )
        for seed, run in economical.items()
    }

    tc = {
        seed: trajectory(run, metric)
        for seed, run in candidate.items()
    }

    print("\n===== ECONOMIQUE PROLONGEE / CANDIDATE =====")

    print("\nEfforts terminaux non enregistres :")
    for seed, effort in study.TERMINAL_EFFORTS.items():
        print(f"Graine {seed} : {effort:.6f}")

    print("\n--- EFFORT TOTAL ---")

    for name, runs in (
        (study.GROUP, economical),
        (CANDIDATE, candidate),
    ):
        efforts = [run["solver_effort"][metric] for run in runs.values()]
        print(
            f"{name} : min={min(efforts):.2f}, "
            f"max={max(efforts):.2f}, moyenne={mean(efforts):.2f}"
        )

    probabilities = {}

    for budget in study.BUDGETS:
        pairs = []
        feasible_e = 0
        feasible_c = 0

        for seed in study.SEEDS:
            if min(te[seed][-1][1], tc[seed][-1][1]) < budget:
                continue

            first = best_at(te[seed], budget)
            second = best_at(tc[seed], budget)

            if first is None or second is None:
                continue

            pairs.append((first, second))
            feasible_e += feasible_at(economical[seed], first[0])
            feasible_c += feasible_at(candidate[seed], second[0])

        count = len(pairs)
        print(f"\nBudget : {budget} | Paires : {count}/{len(study.SEEDS)}")

        if not pairs:
            continue

        ce = [first[1] for first, _ in pairs]
        cc = [second[1] for _, second in pairs]

        print(
            f"Economique : moyenne={mean(ce):.2f}, "
            f"mediane={median(ce)}, "
            f"generation mediane={median(a[0] for a, _ in pairs)}, "
            f"faisables={feasible_e}/{count}"
        )

        print(
            f"Candidate : moyenne={mean(cc):.2f}, "
            f"mediane={median(cc)}, "
            f"generation mediane={median(b[0] for _, b in pairs)}, "
            f"faisables={feasible_c}/{count}"
        )

        differences = [a - b for a, b in zip(ce, cc)]

        print("Victoires economique :", sum(d < 0 for d in differences))
        print("Egalites :", sum(d == 0 for d in differences))
        print("Defaites economique :", sum(d > 0 for d in differences))

        if count != len(study.SEEDS):
            print("Comparaison complete indisponible.")
            continue

        if all(d == 0 for d in differences):
            w, probability, nonzero = 0.0, 1.0, 0
        else:
            w, probability, nonzero = wilcoxon_signed_rank(differences)

        probabilities[budget] = probability
        print(f"Wilcoxon : W+={w}, p={probability:.8g}, n={nonzero}")

    print("\n--- CORRECTION DE HOLM ---")

    adjusted = holm_adjustment(probabilities)

    for budget, probability in sorted(probabilities.items()):
        print(
            f"Budget {budget} | p={probability:.8g} "
            f"| p Holm={adjusted[budget]:.8g} "
            f"| significatif={adjusted[budget] < 0.05}"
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


    analyze_extended_economical(groups[CANDIDATE])


if __name__ == "__main__":
    main()
