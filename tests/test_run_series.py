"""Tests du lanceur de séries (étape 10h)."""

import dataclasses
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from experiments.drivers.run_series import (
    SeriesError,
    existing_result,
    journal_result,
    parse_arguments,
    run_series,
)
from experiments.drivers.run_experiment import (
    ExperimentDefaults,
    load_experiment_config,
)
from src.observability.collectors import SolverEffortFields


class TestRunSeries(unittest.TestCase):
    """Validation du lancement, de la reprise et du journal."""

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.root = Path(self.directory.name)
        self.config_dir = self.root / "config"
        self.results_root = self.root / "results"
        self.log_path = self.root / "EXPLOG.md"

        self.config_dir.mkdir()
        self.results_root.mkdir()

        self.config_path = self.config_dir / "essai_s00.json"

        self.config_path.write_text(
            json.dumps({
                "description": "Test du lanceur.",
                "instance": "bench_1",
                "settings": {
                    "population_size": 4,
                    "generations": 1,
                    "crossover_count": 1,
                    "mutation_count": 1,
                    "master_seed": 0,
                },
            }),
            encoding="utf-8",
        )

        self.config = load_experiment_config(self.config_path)

    def write_result(self, name="essai_s00_120000.json"):
        path = self.results_root / name

        document = {
            "schema_version": ExperimentDefaults.RESULTS_SCHEMA_VERSION,
            "experiment": self.config.name,
            "description": self.config.description,
            "config_path": str(self.config_path),
            "instance": self.config.instance_name,
            "settings": dataclasses.asdict(self.config.settings),
            "strategies": self.config.strategies.to_json(),
            "started_at": "2026-11-28T12:00:00+00:00",
            "duration_seconds": 1.0,
            "git_commit": "test",
            "git_dirty": False,
            "generations": self.config.settings.generations,
            "restarts": 0,
            "best": {
                "cost": {
                    "total": 94,
                    "is_feasible": True,
                },
            },
            "solver_effort": {
                SolverEffortFields.CALLS: 7,
                SolverEffortFields.FAILURES: 0,
                SolverEffortFields.PROPAGATIONS: 100,
                SolverEffortFields.NODES: None,
                SolverEffortFields.DETERMINISTIC_TIME: 0.1,
                SolverEffortFields.SOLVE_TIME_SECONDS: 0.5,
            },
        }

        path.write_text(
            json.dumps(document),
            encoding="utf-8",
        )

        return path

    def test_default_workers(self) -> None:
        arguments = parse_arguments([str(self.config_dir)])
        self.assertEqual(arguments.workers, 4)

    def test_custom_workers(self) -> None:
        arguments = parse_arguments([
            str(self.config_dir),
            "--workers", "8",
        ])
        self.assertEqual(arguments.workers, 8)

    def test_invalid_workers(self) -> None:
        with self.assertRaises(SeriesError):
            run_series(self.config_dir, workers=0)

    def test_missing_directory(self) -> None:
        with self.assertRaises(SeriesError):
            run_series(self.root / "absent")

    def test_empty_directory(self) -> None:
        empty = self.root / "empty"
        empty.mkdir()

        with self.assertRaises(SeriesError):
            run_series(empty)

    def test_missing_result(self) -> None:
        self.assertIsNone(
            existing_result(self.config, self.results_root)
        )

    def test_existing_result(self) -> None:
        path = self.write_result()

        self.assertEqual(
            existing_result(self.config, self.results_root),
            path,
        )

    def test_invalid_json_is_ignored(self) -> None:
        path = self.results_root / "essai_s00_120000.json"
        path.write_text("{invalid", encoding="utf-8")

        self.assertIsNone(
            existing_result(self.config, self.results_root)
        )

    def test_incomplete_result_is_ignored(self) -> None:
        path = self.results_root / "essai_s00_120000.json"
        path.write_text("{}", encoding="utf-8")

        self.assertIsNone(
            existing_result(self.config, self.results_root)
        )

    def test_different_settings_are_ignored(self) -> None:
        path = self.write_result()
        document = json.loads(path.read_text(encoding="utf-8"))

        document["settings"]["master_seed"] = 10

        path.write_text(json.dumps(document), encoding="utf-8")

        self.assertIsNone(
            existing_result(self.config, self.results_root)
        )

    def test_duplicate_results_are_rejected(self) -> None:
        self.write_result("essai_s00_120000.json")
        self.write_result("essai_s00_130000.json")

        with self.assertRaises(SeriesError):
            existing_result(self.config, self.results_root)

    def test_journal_entry_is_created(self) -> None:
        path = self.write_result()

        journal_result(self.config, path, self.log_path)

        content = self.log_path.read_text(encoding="utf-8")

        self.assertIn("essai_s00", content)
        self.assertIn("94", content)

    def test_journal_entry_is_not_duplicated(self) -> None:
        path = self.write_result()

        journal_result(self.config, path, self.log_path)
        original = self.log_path.read_bytes()

        journal_result(self.config, path, self.log_path)

        self.assertEqual(self.log_path.read_bytes(), original)

    def test_completed_experiment_is_not_rerun(self) -> None:
        path = self.write_result()

        with mock.patch(
            "experiments.drivers.run_series.ProcessPoolExecutor"
        ) as executor:

            results = run_series(
                self.config_dir,
                workers=2,
                results_root=self.results_root,
                log_path=self.log_path,
            )

        executor.assert_not_called()
        self.assertEqual(results, (path,))

    def test_real_effort_budget_resume(self) -> None:
        """Une serie arretee a l'effort ne doit pas etre relancee."""
        document = json.loads(
            self.config_path.read_text(encoding="utf-8")
        )

        document["settings"].update({
            "generations": 80,
            "initial_local_search": True,
            "deterministic_time_units": 1.0,
        })

        document["strategies"] = {
            "termination": {
                "name": "effort_budget",
                "parameters": {
                    "budget": 0.001,
                    "metric": "deterministic_time",
                },
            },
        }

        self.config_path.write_text(
            json.dumps(document), encoding="utf-8"
        )

        first = run_series(
            self.config_dir,
            workers=1,
            results_root=self.results_root,
            log_path=self.log_path,
        )

        self.assertEqual(len(first), 1)

        result = json.loads(
            first[0].read_text(encoding="utf-8")
        )

        self.assertLess(
            result["generations"],
            document["settings"]["generations"],
        )

        self.assertGreaterEqual(
            result["solver_effort"]["deterministic_time"],
            0.001,
        )

        original_log = self.log_path.read_bytes()
        original_result = first[0].read_bytes()

        second = run_series(
            self.config_dir,
            workers=1,
            results_root=self.results_root,
            log_path=self.log_path,
        )

        self.assertEqual(first, second)
        self.assertEqual(
            len(list(self.results_root.rglob("*.json"))), 1
        )
        self.assertEqual(
            self.log_path.read_bytes(), original_log
        )
        self.assertEqual(
            second[0].read_bytes(), original_result
        )

    def test_resume_recovers_missing_log_entry(self) -> None:
        self.write_result()

        self.assertFalse(self.log_path.exists())

        run_series(
            self.config_dir,
            workers=2,
            results_root=self.results_root,
            log_path=self.log_path,
        )

        self.assertTrue(self.log_path.exists())


if __name__ == "__main__":
    unittest.main()
