"""Résultat principal du rapport : le mémétique retenu contre CP-SAT seul monothread, bench_1 à bench_5 (étape 10i).

Usage, depuis la racine du dépôt :

    python -m experiments.analysis.analyze_resultats_principaux

Stratégie : la même sur les cinq instances, celle retenue sur bench_4 (``bench4_croisement_temporel``) : croisement
temporel à une coupe, mutation ``shift_start``, voisinages choisis par ALNS (mémoire 0,9), recherche libre, arrêt à
400 unités de temps déterministe cumulé (1 000 sur bench_5).

Pour chaque instance :

    - le meilleur coût atteint par le mémétique, toutes graines confondues, et s'il égale l'optimum prouvé ;
    - le nombre de graines qui l'atteignent ;
    - l'effort pour l'atteindre la première fois : temps déterministe de CP-SAT cumulé sur tous les appels au solveur
      local (population initiale comprise), à la fin de la première génération où il est atteint ; minimum et
      médiane sur les graines qui l'atteignent ;
    - le témoin CP-SAT seul, portefeuille déterministe monothread (``interleave_search``), modèle de référence :
      exécuté par paliers de temps déterministe (``cpsat_monothread_paliers``). Pour chaque graine, le premier palier
      dont le meilleur coût est ≤ celui du mémétique encadre l'effort du témoin : il est dans l'intervalle
      (palier précédent, palier]. On rapporte la médiane des paliers sur les graines.

Le témoin ne donne qu'un encadrement : son effort pour une solution donnée n'est pas enregistré solution par solution
en temps déterministe. On vérifie que son meilleur coût décroît avec le palier (la recherche monothread déterministe
est la même quel que soit le palier) ; sinon, l'analyse le signale.
"""

import json
import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from experiments.analysis.analyze_bench3_base_prolongee import effort_to_reach, load_series, seed_of, trajectory
from experiments.drivers.run_cpsat_alone import CpSatAloneResultKeys
from src.config import ProjectPaths
from src.observability.collectors import SolverEffortFields


@dataclass(frozen=True)
class InstanceSpec:
    """Une instance du tableau : la série du mémétique, ses graines et l'optimum prouvé (modèle de référence)."""

    instance: str
    series: str
    seeds: tuple[int, ...]
    optimum: int


class MainResultsConstants:
    """Constantes de l'analyse du résultat principal."""

    SEEDS_21: tuple[int, ...] = tuple(range(21))
    SEEDS_7: tuple[int, ...] = tuple(range(7))
    INSTANCES: tuple[InstanceSpec, ...] = (
        InstanceSpec("bench_1", "bench1_croisement_temporel", SEEDS_21, 94),
        InstanceSpec("bench_2", "bench2_croisement_temporel", SEEDS_21, 38),
        InstanceSpec("bench_3", "bench3_croisement_temporel", SEEDS_21, 16),
        InstanceSpec("bench_4", "bench4_croisement_temporel", SEEDS_21, 10),
        InstanceSpec("bench_5", "bench5_croisement_temporel_1000", SEEDS_7, 267),
    )
    CPSAT_GLOB: str = "**/*_monothread_dt*_s*.json"
    CPSAT_MODEL: str = "reference"
    CPSAT_THREADS: int = 1
    ENCODING: str = "utf-8"
    EFFORT_FIELD: str = SolverEffortFields.DETERMINISTIC_TIME
    YES: str = "oui"
    NO: str = "non"
    NOT_REACHED: str = "non atteint"


class MainResultsMessages:
    """Gabarits des messages d'erreur de l'analyse."""

    NON_MONOTONE: str = (
        "Témoin CP-SAT {instance}, graine {seed} : le meilleur coût remonte d'un palier à l'autre ({costs})."
    )
    DUPLICATE_PALIER: str = "Témoin CP-SAT {instance}, graine {seed} : palier {palier} en double."
    NO_CPSAT_RUNS: str = "Aucun résultat du témoin CP-SAT monothread pour {instance}."


class MainResultsError(Exception):
    """Les résultats ne permettent pas de monter le tableau (témoin absent, paliers incohérents)."""


@dataclass(frozen=True)
class WitnessReach:
    """L'encadrement de l'effort du témoin pour une graine : il atteint le coût cible au palier ``upper`` et pas au
    palier ``lower`` (``0`` si dès le premier palier). ``upper`` vaut ``None`` si aucun palier ne l'atteint ; ``best``
    est alors son meilleur coût au plus grand palier."""

    seed: int
    lower: float
    upper: float | None
    best: int


@dataclass(frozen=True)
class InstanceResult:
    """Une ligne du tableau."""

    spec: InstanceSpec
    best_cost: int
    seeds_reaching: int
    seed_count: int
    memetic_efforts: tuple[float, ...]
    witness: tuple[WitnessReach, ...]

    @property
    def is_optimal(self) -> bool:
        return self.best_cost == self.spec.optimum


# ---------------------------------------------------------------------------------------------------------------------
# Mémétique
# ---------------------------------------------------------------------------------------------------------------------

def memetic_summary(runs: Sequence[dict[str, Any]]) -> tuple[int, tuple[float, ...]]:
    """Le meilleur coût toutes graines confondues, et l'effort de chaque graine qui l'atteint pour l'atteindre."""
    trajectories = [trajectory(run) for run in runs]
    best_cost = min(points[-1].best_cost for points in trajectories)
    efforts = []
    for points in trajectories:
        effort = effort_to_reach(points, MainResultsConstants.EFFORT_FIELD, best_cost)
        if effort is not None:
            efforts.append(effort)
    return best_cost, tuple(efforts)


# ---------------------------------------------------------------------------------------------------------------------
# Témoin CP-SAT par paliers
# ---------------------------------------------------------------------------------------------------------------------

def load_witness(instance: str, root: Path = ProjectPaths.EXPERIMENT_RESULTS_DIR) -> dict[int, dict[float, int]]:
    """Par graine, le meilleur coût du témoin à chaque palier de temps déterministe.

    Raises:
        MainResultsError: si aucun résultat n'est trouvé, ou si un palier apparaît deux fois pour une graine.
    """
    witness: dict[int, dict[float, int]] = {}
    for path in sorted(root.glob(MainResultsConstants.CPSAT_GLOB)):
        run = json.loads(path.read_text(encoding=MainResultsConstants.ENCODING))
        if not is_witness_run(run, instance):
            continue
        seed = run[CpSatAloneResultKeys.SEED]
        palier = run[CpSatAloneResultKeys.DETERMINISTIC_TIME_UNITS]
        by_palier = witness.setdefault(seed, {})
        if palier in by_palier:
            raise MainResultsError(MainResultsMessages.DUPLICATE_PALIER.format(
                instance=instance, seed=seed, palier=palier
            ))
        by_palier[palier] = run[CpSatAloneResultKeys.BEST_OBJECTIVE]
    if not witness:
        raise MainResultsError(MainResultsMessages.NO_CPSAT_RUNS.format(instance=instance))
    return witness


def is_witness_run(run: dict[str, Any], instance: str) -> bool:
    """Le résultat est-il celui du témoin monothread, modèle de référence, sur ``instance`` ?"""
    return (run.get(CpSatAloneResultKeys.INSTANCE) == instance
            and run.get(CpSatAloneResultKeys.MODEL) == MainResultsConstants.CPSAT_MODEL
            and run.get(CpSatAloneResultKeys.THREADS) == MainResultsConstants.CPSAT_THREADS
            and run.get(CpSatAloneResultKeys.BEST_OBJECTIVE) is not None)


def witness_reach(instance: str, seed: int, by_palier: dict[float, int], target: int) -> WitnessReach:
    """L'encadrement de l'effort du témoin pour atteindre un coût ≤ ``target``.

    Raises:
        MainResultsError: si le meilleur coût remonte d'un palier au suivant.
    """
    paliers = sorted(by_palier)
    costs = [by_palier[palier] for palier in paliers]
    for previous, current in zip(costs, costs[1:]):
        if current > previous:
            raise MainResultsError(MainResultsMessages.NON_MONOTONE.format(instance=instance, seed=seed, costs=costs))
    lower = 0.0
    for palier, cost in zip(paliers, costs):
        if cost <= target:
            return WitnessReach(seed, lower, palier, cost)
        lower = palier
    return WitnessReach(seed, lower, None, costs[-1])


# ---------------------------------------------------------------------------------------------------------------------
# Tableau
# ---------------------------------------------------------------------------------------------------------------------

def analyze_instance(spec: InstanceSpec, root: Path = ProjectPaths.EXPERIMENT_RESULTS_DIR) -> InstanceResult:
    runs = load_series(spec.series, root, spec.seeds)
    best_cost, efforts = memetic_summary(runs)
    witness = load_witness(spec.instance, root)
    reaches = tuple(witness_reach(spec.instance, seed, witness[seed], best_cost) for seed in sorted(witness))
    return InstanceResult(spec, best_cost, len(efforts), len(runs), efforts, reaches)


def witness_median(reaches: Sequence[WitnessReach]) -> float | None:
    """La médiane des paliers qui atteignent la cible, une graine qui ne l'atteint pas comptant pour l'infini ;
    ``None`` si cette médiane est infinie."""
    paliers = [math.inf if reach.upper is None else reach.upper for reach in reaches]
    median = statistics.median(paliers)
    return None if math.isinf(median) else median


def number_text(value: float) -> str:
    return f"{value:.3g}".replace(".", ",")


def witness_text(reaches: Sequence[WitnessReach]) -> str:
    """Les encadrements par graine : « (5 ; 10] » ou « > 400 (coût 272) »."""
    parts = []
    for reach in reaches:
        if reach.upper is None:
            parts.append(f"> {number_text(reach.lower)} ({reach.best})")
        else:
            parts.append(f"({number_text(reach.lower)} ; {number_text(reach.upper)}]")
    return " ; ".join(parts)


def print_markdown(results: Sequence[InstanceResult]) -> None:
    print("| Instance | Optimum prouvé | Meilleur coût | Optimum ? | Graines | Mémétique min | Mémétique médiane "
          "| CP-SAT médiane | CP-SAT par graine |")
    print("|---|---:|---:|---|---:|---:|---:|---:|---|")
    for result in results:
        median_witness = witness_median(result.witness)
        print(f"| {result.spec.instance} | {result.spec.optimum} | {result.best_cost} "
              f"| {MainResultsConstants.YES if result.is_optimal else MainResultsConstants.NO} "
              f"| {result.seeds_reaching}/{result.seed_count} "
              f"| {number_text(min(result.memetic_efforts))} "
              f"| {number_text(statistics.median(result.memetic_efforts))} "
              f"| {MainResultsConstants.NOT_REACHED if median_witness is None else '≤ ' + number_text(median_witness)} "
              f"| {witness_text(result.witness)} |")


def main() -> None:
    results = [analyze_instance(spec) for spec in MainResultsConstants.INSTANCES]
    print_markdown(results)


if __name__ == "__main__":
    main()
