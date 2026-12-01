"""Tests de ``experiments/analysis/analyze_subproblem_sizes.py`` (étape 10k), sur des résultats construits à la main.

Tests écrits par Claude. Sans MiniZinc.
"""

import json
import tempfile
import unittest
from pathlib import Path

from experiments.analysis.analyze_subproblem_sizes import (
    SizeFamilies,
    SubproblemAnalysisError,
    family_of,
    family_totals,
    load_runs,
    report,
    series_sizes,
)
from experiments.drivers.run_experiment import ResultKeys
from src.observability.collectors import SolverEffortFields, SubproblemSizeFields

PLACES: int = 9


def group(freed: int, calls: int, improved: int, effort: float | None, origin: str = "mutation") -> dict:
    return {SubproblemSizeFields.ORIGIN: origin, SubproblemSizeFields.FREED_VARIABLES: freed,
            SolverEffortFields.CALLS: calls, SubproblemSizeFields.IMPROVED: improved,
            SolverEffortFields.DETERMINISTIC_TIME: effort}


def run(*groups: dict) -> dict:
    return {ResultKeys.SUBPROBLEM_SIZES: list(groups)}


# Deux graines : la première avec des fenêtres (23 variables), la seconde sans.
RUNS: list[dict] = [
    run(group(9, 6, 3, 1.0, "initialization"), group(9, 2, 1, 1.0), group(23, 2, 1, 2.0)),
    run(group(9, 4, 4, 2.0), group(18, 1, 0, None)),
]


class TestFamilies(unittest.TestCase):

    def test_multiples_of_nine_are_whole_employees(self) -> None:
        for size in (9, 18, 27, 36):
            self.assertEqual(family_of(size), SizeFamilies.WHOLE_EMPLOYEES)

    def test_other_sizes_and_zero_are_partial(self) -> None:
        for size in (0, 1, 23, 24):
            self.assertEqual(family_of(size), SizeFamilies.OTHER)


class TestSeriesSizes(unittest.TestCase):

    def test_groups_of_all_seeds_and_origins_are_summed_by_size(self) -> None:
        sizes = series_sizes(RUNS)
        self.assertEqual(sorted(sizes.by_size), [9, 18, 23])
        nine = sizes.by_size[9]
        self.assertEqual((nine.calls, nine.improved), (12, 8))
        self.assertAlmostEqual(nine.effort, 4.0, places=PLACES)

    def test_missing_effort_counts_as_zero(self) -> None:
        self.assertEqual(series_sizes(RUNS).by_size[18].effort, 0.0)

    def test_shares_of_partial_releases_are_computed_per_seed(self) -> None:
        sizes = series_sizes(RUNS)
        self.assertEqual(len(sizes.other_call_shares), 2)
        self.assertAlmostEqual(sizes.other_call_shares[0], 2 / 10, places=PLACES)
        self.assertAlmostEqual(sizes.other_effort_shares[0], 2.0 / 4.0, places=PLACES)
        self.assertEqual(sizes.other_call_shares[1], 0.0)

    def test_family_totals(self) -> None:
        totals = family_totals(series_sizes(RUNS))
        self.assertEqual(totals[SizeFamilies.WHOLE_EMPLOYEES].calls, 13)
        self.assertEqual(totals[SizeFamilies.OTHER].calls, 2)
        self.assertEqual(totals[SizeFamilies.OTHER].improved, 1)

    def test_report_lists_every_size_and_both_families(self) -> None:
        text = report("essai", series_sizes(RUNS))
        self.assertIn("## essai", text)
        for row in ("| 9 | 12 |", "| 18 | 1 |", "| 23 | 2 |"):
            self.assertIn(row, text)
        self.assertIn(SizeFamilies.WHOLE_EMPLOYEES, text)
        self.assertIn(SizeFamilies.OTHER, text)


class TestLoadRuns(unittest.TestCase):

    def test_results_of_several_day_directories_are_read(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for day, seed in (("2026-11-30", 0), ("2026-12-01", 1)):
                (root / day).mkdir()
                (root / day / "essai_s{seed:02d}_000000.json".format(seed=seed)).write_text(json.dumps(RUNS[seed]))
            (root / "2026-12-01" / "autre_s00_000000.json").write_text(json.dumps(RUNS[0]))
            self.assertEqual(len(load_runs("essai", root)), 2)

    def test_unknown_series_raises_naming_it(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(SubproblemAnalysisError) as raised:
                load_runs("inexistante", Path(directory))
            self.assertIn("inexistante", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
