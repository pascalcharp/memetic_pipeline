"""Distance des enfants à leurs parents et réparabilité, par opérateur (étape 10i).

Usage, depuis la racine du dépôt :

    python -m experiments.analysis.analyze_offspring_distances SÉRIE [SÉRIE ...]

Lit la clé ``offspring_distances`` des fichiers de résultats de chaque série (``OffspringDistanceCollector``) et
additionne les groupes de toutes les graines. Deux tableaux par série :
    - par opérateur : enfants, distance moyenne au parent le plus proche et au plus éloigné avant la recherche
      locale, au parent le plus proche après, déplacement moyen de la recherche locale, part des enfants faisables
      avant et après la recherche locale, part des enfants améliorés, part des enfants gardés par la sélection des
      survivants ; pour les croisements, distance moyenne entre les parents et équilibre moyen de l'enfant entre eux
      (0 : copie d'un parent, 0,5 : à mi-chemin) ;
    - par opérateur et par classe de distance au parent le plus proche : enfants, part faisable après la recherche
      locale et part gardée par la sélection. C'est la courbe « réparabilité et utilité selon la distance » de la
      thèse du rapport : le bon compromis est la classe où les enfants sont à la fois réparés et gardés.

Les distances sont normalisées (part des cellules employé × période qui diffèrent, après le meilleur appariement des
employés, ``src/model/distance.py``).
"""

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from experiments.analysis.analyze_subproblem_sizes import load_runs
from experiments.drivers.run_experiment import ResultKeys
from src.observability.collectors import OffspringDistanceFields


class ReportTexts:
    """Morceaux de texte des tableaux."""

    UNDEFINED: str = "—"
    RATIO: str = "{value:.3f}"


@dataclass
class OffspringTotals:
    """Sommes d'un groupe d'enfants, toutes graines confondues."""

    count: int = 0
    feasible_before: int = 0
    feasible_after: int = 0
    improved: int = 0
    nearest_before: float = 0.0
    farthest_before: float = 0.0
    nearest_after: float = 0.0
    search_move: float = 0.0
    survived: int = 0
    parents_distance: float = 0.0
    balance: float = 0.0
    balance_count: int = 0

    def add(self, record: dict[str, Any]) -> None:
        self.count += record[OffspringDistanceFields.COUNT]
        self.feasible_before += record[OffspringDistanceFields.FEASIBLE_BEFORE]
        self.feasible_after += record[OffspringDistanceFields.FEASIBLE_AFTER]
        self.improved += record[OffspringDistanceFields.IMPROVED]
        self.nearest_before += record[OffspringDistanceFields.NEAREST_BEFORE_SUM]
        self.farthest_before += record[OffspringDistanceFields.FARTHEST_BEFORE_SUM]
        self.nearest_after += record[OffspringDistanceFields.NEAREST_AFTER_SUM]
        self.search_move += record[OffspringDistanceFields.SEARCH_MOVE_SUM]
        # Les champs de survie et d'équilibre datent du 2026-12-01 : absents des premiers résultats de 10i.
        self.survived += record.get(OffspringDistanceFields.SURVIVED, 0)
        self.parents_distance += record.get(OffspringDistanceFields.PARENTS_DISTANCE_SUM, 0.0)
        self.balance += record.get(OffspringDistanceFields.BALANCE_SUM, 0.0)
        self.balance_count += record.get(OffspringDistanceFields.BALANCE_COUNT, 0)

    def balance_text(self) -> str:
        """L'équilibre moyen, ou un tiret s'il n'est défini pour aucun enfant (mutants)."""
        if not self.balance_count:
            return ReportTexts.UNDEFINED
        return ReportTexts.RATIO.format(value=self.balance / self.balance_count)


@dataclass
class SeriesOffspring:
    """Totaux d'une série : par opérateur, et par (opérateur, classe de distance)."""

    by_operator: dict[tuple[str, str], OffspringTotals]
    by_bin: dict[tuple[str, str, float], OffspringTotals]


def series_offspring(runs: Sequence[dict[str, Any]]) -> SeriesOffspring:
    """Additionne les groupes ``offspring_distances`` de toutes les exécutions."""
    by_operator: dict[tuple[str, str], OffspringTotals] = {}
    by_bin: dict[tuple[str, str, float], OffspringTotals] = {}
    for run in runs:
        for record in run.get(ResultKeys.OFFSPRING_DISTANCES, []):
            operator = (record[OffspringDistanceFields.ORIGIN], record[OffspringDistanceFields.OPERATOR])
            by_operator.setdefault(operator, OffspringTotals()).add(record)
            key = operator + (record[OffspringDistanceFields.NEAREST_BIN],)
            by_bin.setdefault(key, OffspringTotals()).add(record)
    return SeriesOffspring(by_operator=by_operator, by_bin=by_bin)


def report(series: str, totals: SeriesOffspring) -> str:
    lines = ["## {series}".format(series=series), "",
             "| Origine | Opérateur | Enfants | Plus proche avant | Plus éloigné avant | Plus proche après "
             "| Déplacement de la recherche | Faisables avant | Faisables après | Améliorés | Gardés "
             "| Distance des parents | Équilibre |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for (origin, operator) in sorted(totals.by_operator):
        group = totals.by_operator[(origin, operator)]
        lines.append(("| {origin} | {operator} | {count} | {nearest_before:.3f} | {farthest_before:.3f} "
                      "| {nearest_after:.3f} | {move:.3f} | {feasible_before:.1%} | {feasible_after:.1%} "
                      "| {improved:.1%} | {survived:.1%} | {parents:.3f} | {balance} |").format(
            origin=origin, operator=operator, count=group.count,
            nearest_before=group.nearest_before / group.count, farthest_before=group.farthest_before / group.count,
            nearest_after=group.nearest_after / group.count, move=group.search_move / group.count,
            feasible_before=group.feasible_before / group.count, feasible_after=group.feasible_after / group.count,
            improved=group.improved / group.count, survived=group.survived / group.count,
            parents=group.parents_distance / group.count, balance=group.balance_text()))
    lines += ["", "| Origine | Opérateur | Distance au plus proche (classe) | Enfants | Faisables après | Gardés |",
              "|---|---|---:|---:|---:|---:|"]
    for (origin, operator, nearest_bin) in sorted(totals.by_bin):
        group = totals.by_bin[(origin, operator, nearest_bin)]
        lines.append("| {origin} | {operator} | {low:.2f} | {count} | {feasible_after:.1%} | {survived:.1%} |".format(
            origin=origin, operator=operator, low=nearest_bin, count=group.count,
            feasible_after=group.feasible_after / group.count, survived=group.survived / group.count))
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Distance des enfants à leurs parents (étape 10i).")
    parser.add_argument("series", nargs="+")
    arguments = parser.parse_args(argv)
    for series in arguments.series:
        print(report(series, series_offspring(load_runs(series))))


if __name__ == "__main__":
    main()
