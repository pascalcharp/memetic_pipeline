"""Mémétique contre CP-SAT seul sur bench_3, à effort égal (étape 10g).

Usage, depuis la racine du dépôt :

    python -m experiments.analysis.analyze_bench3_cpsat_alone

Lit les résultats du témoin CP-SAT seul (``run_cpsat_alone`` : toutes les solutions intermédiaires, chacune avec
l'effort dépensé jusqu'à elle) et ceux des configurations du mémétique sur bench_3 (séries de Mély, 21 graines
chacune). Pour chaque configuration du mémétique, on prend son effort médian (propagations cumulées, temps de
résolution cumulé) et on regarde le meilleur coût que CP-SAT seul avait trouvé **avec le même effort**.

Les propagations ne dépendent pas de la machine ; le temps de résolution, si (les séries de Mély n'ont pas tourné
sur la même machine que le témoin). On donne les deux.
"""

import argparse
import subprocess
import json
import statistics
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

class CpSatAloneResultKeys:
    """Champs des resultats CP-SAT utilises par l'analyse."""

    MODEL = "model"
    SEED = "seed"
    OBJECTIVE = "objective"
    BEST_OBJECTIVE = "best_objective"
    PROVEN_OPTIMAL = "proven_optimal"
    SOLUTIONS = "solutions"
    FINAL_STATISTICS = "final_statistics"
    PROPAGATIONS = "propagations"
    SOLVE_TIME_SECONDS = "solve_time_seconds"

from src.config import ProjectPaths


class AnalysisConstants:
    """Constantes de l'analyse."""

    INSTANCE: str = "bench_3"
    OPTIMUM: int = 16
    CPSAT_PREFIX: str = "bench3_cpsat_"
    RESULTS_GLOB: str = "**/*.json"

    # Configurations recommandées par la synthèse de Mély (synthese_bench2_bench3.md, section 15).
    ECONOMY_LABEL: str = "mémétique économique"
    QUALITY_LABEL: str = "mémétique qualité"

    # Champs du fichier de résultats du mémétique.
    SETTINGS: str = "settings"
    STRATEGIES: str = "strategies"
    BEST: str = "best"
    COST: str = "cost"
    TOTAL: str = "total"
    SOLVER_EFFORT: str = "solver_effort"
    PROPAGATIONS: str = "propagations"
    SOLVE_TIME: str = "solve_time_seconds"
    SEED: str = "master_seed"

    # Champs de settings qui identifient une configuration (la graine exceptée).
    CONFIG_FIELDS: tuple[str, ...] = (
        "population_size", "generations", "crossover_count", "mutation_count", "neighborhood_size",
        "deterministic_time_units", "stagnation_generations", "initial_local_search",
    )
    MUTATION_ROLE: str = "mutation"
    NAME: str = "name"
    MILLION: float = 1e6
    # Nom de la statistique finale de MiniZinc qui correspond à chaque champ d'effort d'une solution.
    FINAL_STAT_NAMES: dict[str, str] = {
        CpSatAloneResultKeys.PROPAGATIONS: "propagations",
        CpSatAloneResultKeys.SOLVE_TIME_SECONDS: "solveTime",
    }
    RUN_ENDED_MARK: str = " (fin du run)"


@dataclass(frozen=True)
class MemeticGroup:
    """Les exécutions (une par graine) d'une configuration du mémétique."""

    key: tuple[Any, ...]
    runs: list[dict[str, Any]]

    def median_cost(self) -> float:
        return statistics.median(run[AnalysisConstants.BEST][AnalysisConstants.COST][AnalysisConstants.TOTAL]
                                 for run in self.runs)

    def costs(self) -> list[int]:
        return [run[AnalysisConstants.BEST][AnalysisConstants.COST][AnalysisConstants.TOTAL] for run in self.runs]

    def median_effort(self, field: str) -> float:
        return statistics.median(run[AnalysisConstants.SOLVER_EFFORT][field] for run in self.runs)


def result_files(root: Path = ProjectPaths.EXPERIMENT_RESULTS_DIR) -> list[Path]:
    return sorted(root.glob(AnalysisConstants.RESULTS_GLOB))


def load_cpsat_runs(paths: Sequence[Path]) -> list[dict[str, Any]]:
    """Les résolutions « CP-SAT seul » sur bench_3."""
    runs = []
    for path in paths:
        if path.name.startswith(AnalysisConstants.CPSAT_PREFIX):
            runs.append(json.loads(path.read_text(encoding="utf-8")))
    return runs


def memetic_key(document: dict[str, Any]) -> tuple[Any, ...]:
    """Identifie une configuration complete, sans sa graine."""
    settings = {
        key: value
        for key, value in document[AnalysisConstants.SETTINGS].items()
        if key != AnalysisConstants.SEED
    }
    return (
        json.dumps(settings, sort_keys=True),
        json.dumps(document.get(AnalysisConstants.STRATEGIES, {}), sort_keys=True),
    )


def load_memetic_groups(paths: Sequence[Path]) -> dict[tuple[Any, ...], MemeticGroup]:
    """Les configurations du mémétique sur bench_3, une exécution par graine.

    Certaines configurations ont été refaites dans plusieurs séries de Mély (même réglage, résultats identiques,
    vérifié par sa série de validation) : on garde la première exécution de chaque graine.
    """
    by_key: dict[tuple[Any, ...], dict[int, dict[str, Any]]] = defaultdict(dict)
    for path in paths:
        document = json.loads(path.read_text(encoding="utf-8"))
        if document.get("instance") != AnalysisConstants.INSTANCE or AnalysisConstants.SETTINGS not in document:
            continue
        seed = document[AnalysisConstants.SETTINGS][AnalysisConstants.SEED]
        by_key[memetic_key(document)].setdefault(seed, document)
    return {key: MemeticGroup(key, list(runs.values())) for key, runs in by_key.items()}


def best_at_effort(solutions: Sequence[dict[str, Any]], field: str, effort: float) -> int | None:
    """Le meilleur coût trouvé par CP-SAT avec au plus ``effort`` ; ``None`` s'il n'avait encore rien trouvé."""
    best = None
    for point in solutions:
        if point.get(field) is not None and point[field] <= effort:
            best = point[CpSatAloneResultKeys.OBJECTIVE]
    return best


def effort_to_reach(solutions: Sequence[dict[str, Any]], field: str, cost: float) -> float | None:
    """L'effort au moment où CP-SAT trouve pour la première fois un coût ≤ ``cost`` ; ``None`` s'il n'y arrive pas."""
    for point in solutions:
        if point[CpSatAloneResultKeys.OBJECTIVE] <= cost:
            return point[field]
    return None


def describe(key: tuple[Any, ...]) -> str:
    settings = json.loads(key[0])
    strategies = json.loads(key[1])
    return json.dumps(
        {"settings": settings, "strategies": strategies},
        ensure_ascii=False,
        sort_keys=True,
    )


def run_ended_mark(run: dict[str, Any], field: str, effort: float) -> str:
    """Une marque quand le run de CP-SAT s'est arrêté (limite atteinte) avant l'effort comparé : son coût est alors
    celui de la fin du run, et il pourrait encore baisser avec plus d'effort."""
    final_effort = run[CpSatAloneResultKeys.FINAL_STATISTICS].get(AnalysisConstants.FINAL_STAT_NAMES[field])
    return AnalysisConstants.RUN_ENDED_MARK if final_effort is not None and final_effort < effort else ""


def cost_text(cost: float | None) -> str:
    if cost is None:
        return "aucune solution"
    return f"{cost:g}"


def print_cpsat_summary(runs: Sequence[dict[str, Any]]) -> None:
    keys = CpSatAloneResultKeys
    print("## CP-SAT seul (1 thread)\n")
    print("| Modèle | Graine | Meilleur coût | Prouvé | Solutions | Propagations finales (M) | solveTime final (s) |")
    print("|---|---:|---:|---|---:|---:|---:|")
    for run in sorted(runs, key=lambda r: (r[keys.MODEL], r[keys.SEED])):
        final = run[keys.FINAL_STATISTICS]
        print(f"| {run[keys.MODEL]} | {run[keys.SEED]} | {cost_text(run[keys.BEST_OBJECTIVE])} | "
              f"{run[keys.PROVEN_OPTIMAL]} | {len(run[keys.SOLUTIONS])} | "
              f"{final['propagations'] / AnalysisConstants.MILLION:.0f} | {final['solveTime']:.0f} |")
    print()


def print_comparison(groups: dict[tuple[Any, ...], MemeticGroup], runs: Sequence[dict[str, Any]], field: str,
                     cpsat_field: str, unit: str) -> None:
    keys = CpSatAloneResultKeys
    models = sorted({run[keys.MODEL] for run in runs})
    print(f"## À effort égal : {unit}\n")
    header = "| Configuration du mémétique | Coût médian (min) | Effort médian | " + " | ".join(
        f"CP-SAT {model} au même effort (par graine)" for model in models) + " |"
    print(header)
    print("|---|---:|---:|" + "---|" * len(models))
    eligible_groups = [
        group for group in groups.values()
        if all(
            run.get("solver_effort", {}).get(field) is not None
            for run in group.runs
        )
    ]
    for group in sorted(eligible_groups, key=lambda g: g.median_effort(field)):
        effort = group.median_effort(field)
        cells = []
        for model in models:
            model_runs = sorted((r for r in runs if r[keys.MODEL] == model), key=lambda r: r[keys.SEED])
            cells.append(", ".join(cost_text(best_at_effort(r[keys.SOLUTIONS], cpsat_field, effort))
                                   + run_ended_mark(r, cpsat_field, effort) for r in model_runs))
        scaled = effort / AnalysisConstants.MILLION if field == AnalysisConstants.PROPAGATIONS else effort
        print(f"| {describe(group.key)} | {group.median_cost():g} ({min(group.costs())}) | {scaled:.0f} | "
              + " | ".join(cells) + " |")
    print()


def print_effort_to_reach(groups: dict[tuple[Any, ...], MemeticGroup], runs: Sequence[dict[str, Any]]) -> None:
    keys = CpSatAloneResultKeys
    print("## Effort de CP-SAT seul pour atteindre le coût médian du mémétique\n")
    print("| Configuration | Coût médian | Effort médian du mémétique (M propagations) | "
          "CP-SAT : propagations pour l'atteindre (M), par graine |")
    print("|---|---:|---:|---|")
    for group in sorted(groups.values(), key=lambda g: g.median_cost()):
        target = group.median_cost()
        cells = []
        for run in sorted(runs, key=lambda r: (r[keys.MODEL], r[keys.SEED])):
            reached = effort_to_reach(run[keys.SOLUTIONS], keys.PROPAGATIONS, target)
            text = "jamais" if reached is None else f"{reached / AnalysisConstants.MILLION:.0f}"
            cells.append(f"{run[keys.MODEL]}/s{run[keys.SEED]} : {text}")
        print(f"| {describe(group.key)} | {target:g} | "
              f"{group.median_effort(AnalysisConstants.PROPAGATIONS) / AnalysisConstants.MILLION:.0f} | "
              + " ; ".join(cells) + " |")
    print()


class WitnessChoices:
    """Les trois temoins CP-SAT."""
    CLASSIC = "classique"
    MONOTHREAD = "monothread"
    MULTITHREAD = "multithread"
    ALL = (CLASSIC, MONOTHREAD, MULTITHREAD)


def witness_kind(run: dict[str, Any]) -> str:
    """Identifie le temoin a partir des parametres enregistres."""
    if run.get("threads", 1) > 1:
        return WitnessChoices.MULTITHREAD
    if run.get("interleave_search", False):
        return WitnessChoices.MONOTHREAD
    return WitnessChoices.CLASSIC


def load_documents(branches: Sequence[str]) -> dict[str, dict[str, Any]]:
    """Lit les resultats locaux et ceux des branches, sans fusion."""
    documents = {}
    for path in result_files():
        relative = path.relative_to(ProjectPaths.EXPERIMENT_RESULTS_DIR)
        documents[str(relative)] = json.loads(
            path.read_text(encoding="utf-8")
        )

    prefix = "experiments/results/"
    for branch in branches:
        paths = subprocess.check_output(
            ["git", "ls-tree", "-r", "--name-only",
             branch, prefix],
            text=True,
        ).splitlines()

        for path in paths:
            if not path.endswith(".json"):
                continue
            relative = path.removeprefix(prefix)
            if relative in documents:
                continue
            raw = subprocess.check_output(
                ["git", "show", f"{branch}:{path}"],
                text=True,
            )
            documents[relative] = json.loads(raw)

    return documents


def select_runs(documents, instance, witness):
    """Selectionne le temoin et les groupes memetiques."""
    cpsat = []
    groups = defaultdict(dict)

    for path, document in sorted(documents.items()):
        if document.get("instance") != instance:
            continue

        if "best_objective" in document and "solutions" in document:
            if witness_kind(document) == witness:
                cpsat.append(document)
            continue

        if AnalysisConstants.SETTINGS not in document:
            continue

        if not document.get("solver_effort"):
            continue

        if document["solver_effort"].get("solve_time_seconds") is None:
            continue

        if not isinstance(document.get("strategies"), dict):
            continue
        if document.get("best", {}).get("cost", {}).get("total") is None:
            continue
        if document["settings"].get("master_seed") is None:
            continue
        key = memetic_key(document)
        seed = document["settings"]["master_seed"]
        groups[key].setdefault(seed, document)

    return cpsat, {
        key: MemeticGroup(key, list(runs.values()))
        for key, runs in groups.items()
    }


def cpu_bound(run: dict[str, Any], budget: float) -> str:
    """Borne conservatrice du cout atteint dans le budget CPU.

    Le CPU total inclut la compilation. Aucun CPU intermediaire
    n'est mesure. Un run termine avant le budget garantit que
    son meilleur cout a ete atteint dans ce budget.
    """
    cpu = run.get("cpu_time_seconds")
    cost = run.get("best_objective")

    if cpu is None:
        return "CPU non mesure"

    if cpu > budget:
        return "indetermine"

    if cost is None:
        return "aucune solution observee"

    if run.get("proven_optimal"):
        return f"{cost} (prouve)"

    return f"<= {cost} (borne)"


def print_cpu_comparison(groups, runs, optimum):
    """Compare les couts finaux et les bornes CPU du temoin."""
    print("## Comparaison CPU conservatrice")
    print()
    print("CPU CP-SAT : compilation incluse.")
    print("Memetique : solveTime cumule, approximation CPU.")
    print("Aucune interpolation du CPU intermediaire.")
    print()
    print("| Configuration | N | Cout min | Cout median | "
          "Effort median (s) | Optimum atteint | "
          "Temoin au budget median |")
    print("|---|---:|---:|---:|---:|---:|---|")

    for group in sorted(
        groups.values(),
        key=lambda g: (g.median_cost(), g.median_effort(
            AnalysisConstants.SOLVE_TIME
        )),
    ):
        budget = group.median_effort(AnalysisConstants.SOLVE_TIME)
        name = group.runs[0].get("experiment", describe(group.key))
        reached = sum(
            run["best"]["cost"]["total"] == optimum
            and run["best"]["cost"].get("is_feasible") is True
            for run in group.runs
        )

        cells = []
        for run in sorted(
            runs, key=lambda r: (r["model"], r["seed"])
        ):
            cells.append(
                f'{run["model"]}/s{run["seed"]}: '
                + cpu_bound(run, budget)
            )

        print(
            f"| {name} | {len(group.runs)} | "
            f"{min(group.costs())} | {group.median_cost():g} | "
            f"{budget:.3f} | {reached} | "
            + "; ".join(cells) + " |"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Comparaison du memetique aux temoins CP-SAT."
    )
    parser.add_argument("--instance", default="bench_3")
    parser.add_argument("--optimum", type=int, default=16)
    parser.add_argument(
        "--temoin",
        choices=WitnessChoices.ALL,
        default=WitnessChoices.CLASSIC,
    )
    parser.add_argument(
        "--branche", action="append", default=[]
    )
    args = parser.parse_args()

    documents = load_documents(args.branche)
    runs, groups = select_runs(
        documents, args.instance, args.temoin
    )

    print(f"# {args.instance} : temoin {args.temoin}")
    print(f"Optimum connu : {args.optimum}")
    print(f"Nombre de runs CP-SAT : {len(runs)}")
    print()

    print("| Modele | Graine | Limite DT | Cout | "
          "Preuve | CPU total (s) |")
    print("|---|---:|---:|---:|---|---:|")

    for run in sorted(
        runs, key=lambda r: (r["model"], r["seed"])
    ):
        cpu = run.get("cpu_time_seconds")
        cpu_text = f"{cpu:.3f}" if cpu is not None else "N/D"
        print(
            f'| {run["model"]} | {run["seed"]} | '
            f'{run["deterministic_time_units"]} | '
            f'{cost_text(run["best_objective"])} | '
            f'{run["proven_optimal"]} | {cpu_text} |'
        )

    print()
    print_cpu_comparison(groups, runs, args.optimum)

    if args.temoin == WitnessChoices.CLASSIC and runs:
        print()
        print("## Analyse historique du temoin classique")
        print_comparison(
            groups, runs,
            AnalysisConstants.PROPAGATIONS,
            CpSatAloneResultKeys.PROPAGATIONS,
            "propagations (millions)",
        )
        print_comparison(
            groups, runs,
            AnalysisConstants.SOLVE_TIME,
            CpSatAloneResultKeys.SOLVE_TIME_SECONDS,
            "temps de resolution cumule (s)",
        )


if __name__ == "__main__":
    main()
