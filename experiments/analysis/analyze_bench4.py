"""Analyse comparative des six configurations de bench_4."""

import json
import statistics as st
from collections import defaultdict
from pathlib import Path
from typing import Any

from experiments.analysis.analyze_random_witness import wilcoxon_signed_rank

RESULTS = Path(__file__).resolve().parents[1] / "results"
SEED_COUNT = 21
GENERATION_COUNT = 26
LATE_GENERATION = 24
GENERATION_CHECKPOINTS = (0, 5, 10, 15, 20, GENERATION_COUNT)
INSTANCE_NAME = "bench_4"
EXPERIMENT_PREFIX = "bench4_"
MASTER_SEED = "master_seed"
SIGNIFICANCE_LEVEL = 0.05

ECONOMIQUE = "economique"
BUDGET = "budget"
VOISINAGE = "voisinage"
CANDIDATE = "candidate"
QUALITE = "qualite"
SANS_LS = "sans_ls"
CALIBRATION = "calibration"

SEEDS = tuple(range(SEED_COUNT))


class AnalysisMessages:
    """Messages d'erreur des analyses."""

    DUPLICATE = "Doublon : {group}, graine {seed}"
    INVALID_INSTANCE = "Instance invalide : {path}"
    INVALID_GENERATIONS = "Generations invalides : {path}"
    DIRTY_CODE = "Code non propre : {path}"
    INVALID_SEEDS = "Graines invalides : {group}"

GROUPS = (
    ECONOMIQUE,
    BUDGET,
    VOISINAGE,
    CANDIDATE,
    QUALITE,
    SANS_LS,
)

COMPARISONS = (
    (ECONOMIQUE, BUDGET),
    (VOISINAGE, CANDIDATE),
    (ECONOMIQUE, VOISINAGE),
    (BUDGET, CANDIDATE),
    (QUALITE, CANDIDATE),
    (SANS_LS, ECONOMIQUE),
)

EFFORT_FIELDS = (
    "calls",
    "failures",
    "propagations",
    "solve_time_seconds",
    "deterministic_time",
)

Run = dict[str, Any]


def load_results() -> dict[str, dict[int, Run]]:
    """Charge et valide les resultats des six series."""
    groups = {group: {} for group in GROUPS}

    for path in sorted(RESULTS.rglob(EXPERIMENT_PREFIX + "*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))

        group = (
            run["experiment"]
            .removeprefix(EXPERIMENT_PREFIX)
            .rsplit("_s", 1)[0]
        )

        if group == CALIBRATION:
            group = ECONOMIQUE

        if group not in groups:
            continue

        seed = run["settings"][MASTER_SEED]

        if seed in groups[group]:
            raise ValueError(AnalysisMessages.DUPLICATE.format(group=group, seed=seed))

        if run["instance"] != INSTANCE_NAME:
            raise ValueError(AnalysisMessages.INVALID_INSTANCE.format(path=path))

        if run["generations"] != GENERATION_COUNT:
            raise ValueError(AnalysisMessages.INVALID_GENERATIONS.format(path=path))

        if run["git_dirty"]:
            raise ValueError(AnalysisMessages.DIRTY_CODE.format(path=path))

        groups[group][seed] = run

    for group, runs in groups.items():
        if sorted(runs) != list(SEEDS):
            raise ValueError(AnalysisMessages.INVALID_SEEDS.format(group=group))

    return groups


def cost(run: Run) -> int:
    """Retourne le cout final."""
    return run["best"]["cost"]["total"]


def clean(run: Run) -> bool:
    """Indique si la solution est faisable et sans violation quasi dure."""
    breakdown = run["best"]["cost"]

    return (
        breakdown["is_feasible"]
        and breakdown["quasi_hard_cells"] == 0
    )


def describe(values: list) -> None:
    """Affiche les statistiques descriptives."""
    if not values:
        print("Aucune observation.")
        return

    print(f"  Nombre : {len(values)}")
    print(f"  Minimum : {min(values)}")
    print(f"  Maximum : {max(values)}")
    print(f"  Moyenne : {st.mean(values):.4f}")
    print(f"  Mediane : {st.median(values):.4f}")

    if len(values) > 1:
        print(f"  Ecart-type : {st.stdev(values):.4f}")


def analyze_group(group: str, runs: dict[int, Run]) -> None:
    """Analyse les performances finales d'une serie."""
    print(f"\n===== {group.upper()} =====")

    feasible = [
        run for run in runs.values()
        if run["best"]["cost"]["is_feasible"]
    ]

    clean_runs = [
        run for run in runs.values()
        if clean(run)
    ]

    print(f"Faisables : {len(feasible)}/{len(runs)}")
    print(f"Propres : {len(clean_runs)}/{len(runs)}")

    print("Graines non propres :", [
        seed for seed, run in sorted(runs.items())
        if not clean(run)
    ])

    print("\n--- Couts globaux ---")
    describe([cost(run) for run in runs.values()])

    print("\n--- Couts propres ---")
    describe([cost(run) for run in clean_runs])

    print("\n--- Effort moyen ---")

    for field in EFFORT_FIELDS:
        values = [
            run["solver_effort"][field]
            for run in runs.values()
            if run["solver_effort"][field] is not None
        ]

        if values:
            print(f"{field} : {st.mean(values):.4f}")

    print("Temps reel moyen :", round(st.mean(
        run["duration_seconds"] for run in runs.values()
    ), 4))

    print("Redemarrages moyens :", round(st.mean(
        run["restarts"] for run in runs.values()
    ), 4))

    print("\n--- Meilleures solutions ---")

    if clean_runs:
        best = min(cost(run) for run in clean_runs)

        print("Meilleur cout observe :", best)
        print("Graines :", [
            seed for seed, run in sorted(runs.items())
            if clean(run) and cost(run) == best
        ])

    print("\n--- Reproductibilite ---")
    print("Commits :", sorted({
        run["git_commit"] for run in runs.values()
    }))
    print("Git dirty :", {
        run["git_dirty"] for run in runs.values()
    })
    print("Python :", sorted({
        run["python_version"] for run in runs.values()
    }))


def analyze_convergence(runs: dict[int, Run]) -> None:
    """Analyse la faisabilite et la progression par generation."""
    first_feasible = []
    last_improvement = []
    histories = {}
    feasibility = defaultdict(lambda: [0, 0, 0])

    for seed, run in runs.items():
        stats = sorted(
            run["cost_statistics"],
            key=lambda event: event["generation"],
        )

        histories[seed] = {
            event["generation"]: event["total_min"]
            for event in stats
        }

        first = next(
            (
                event["generation"] for event in stats
                if event["feasible_count"] > 0
            ),
            None,
        )

        if first is not None:
            first_feasible.append(first)

        best = float("inf")
        last = None

        for event in stats:
            if event["total_min"] < best:
                best = event["total_min"]
                last = event["generation"]

        if last is not None:
            last_improvement.append(last)

        for event in run["feasibility_rates"]:
            key = (event["origin"], event["operator"])
            acc = feasibility[key]

            acc[0] += event["count"]
            acc[1] += event["feasible_before"]
            acc[2] += event["feasible_after"]

    print("\n--- Premiere generation faisable ---")
    describe(first_feasible)

    print("\n--- Derniere amelioration observee ---")
    describe(last_improvement)

    print(f"Derniere amelioration a partir de G{LATE_GENERATION} :", sum(
        generation >= LATE_GENERATION for generation in last_improvement
    ))

    print("\n--- Evolution du cout minimal de la population ---")

    for generation in GENERATION_CHECKPOINTS:
        values = [
            history[generation]
            for history in histories.values()
            if generation in history
        ]

        if values:
            print(
                f"G{generation:02d} : "
                f"mediane={st.median(values):.2f}, "
                f"minimum={min(values)}, "
                f"maximum={max(values)}, "
                f"n={len(values)}"
            )

    print("\n--- Diversite ---")

    for field in ("genotypic_diversity", "phenotypic_diversity"):
        diversity = [
            sorted(
                run["diversity"],
                key=lambda event: event["generation"],
            )
            for run in runs.values()
        ]

        initial = st.mean(history[0][field] for history in diversity)
        final = st.mean(history[-1][field] for history in diversity)

        print(f"{field} : {initial:.4f} -> {final:.4f}")

    print("\n--- Recherche locale ---")

    for (origin, operator), (count, before, after) in sorted(
        feasibility.items()
    ):
        if count:
            print(
                f"{origin} / {operator} : "
                f"avant={100 * before / count:.2f} %, "
                f"apres={100 * after / count:.2f} %, "
                f"gain={100 * (after - before) / count:.2f} pts"
            )


def analyze_pairs(
    groups: dict[str, dict[int, Run]],
) -> None:
    """Compare les configurations graine par graine."""
    print("\n===== COMPARAISONS APPARIEES =====")

    p_values = {}

    for a, b in COMPARISONS:
        print(f"\n--- {a} -> {b} ---")

        differences = [
            cost(groups[b][seed]) - cost(groups[a][seed])
            for seed in SEEDS
        ]

        print("Ameliorations :", sum(d < 0 for d in differences))
        print("Egalites :", sum(d == 0 for d in differences))
        print("Degradations :", sum(d > 0 for d in differences))

        paired = [
            cost(groups[b][seed]) - cost(groups[a][seed])
            for seed in SEEDS
            if clean(groups[a][seed]) and clean(groups[b][seed])
        ]

        print("Differences sur les paires propres :")
        describe(paired)

        w_plus, p_value, n = wilcoxon_signed_rank(differences)
        p_values[(a, b)] = p_value

        print("Wilcoxon - couts globaux :")
        print(f"  W+ : {w_plus}")
        print(f"  n : {n}")
        print(f"  p : {p_value:.8g}")

        w_plus, p_value, n = wilcoxon_signed_rank(paired)

        print("Wilcoxon - paires propres uniquement :")
        print(f"  W+ : {w_plus}")
        print(f"  n : {n}")
        print(f"  p : {p_value:.8g}")


    print("\n===== CORRECTION DE HOLM =====")

    ordered = sorted(p_values.items(), key=lambda item: item[1])
    previous = 0.0

    for index, ((a, b), p_value) in enumerate(ordered):
        adjusted = min(
            1.0,
            max(previous, (len(ordered) - index) * p_value),
        )
        previous = adjusted

        print(
            f"{a} -> {b} : "
            f"p={p_value:.8g}, "
            f"p_holm={adjusted:.8g}, "
            f"significatif={adjusted < SIGNIFICANCE_LEVEL}"
        )


def main() -> None:
    """Execute l'analyse complete de bench_4."""
    groups = load_results()

    for group, runs in groups.items():
        analyze_group(group, runs)
        analyze_convergence(runs)

    analyze_pairs(groups)


if __name__ == "__main__":
    main()
