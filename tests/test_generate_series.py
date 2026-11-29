"""Tests du générateur de configurations (étape 10h)."""

import json
import tempfile
import unittest
from pathlib import Path

from experiments.drivers.generate_series import (
    GenerationError,
    generate_series,
    parse_arguments,
)
from experiments.drivers.run_experiment import (
    InvalidExperimentConfigError,
    load_experiment_config,
)


class TestGenerateSeries(unittest.TestCase):
    """Validation de la génération des configurations."""

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.root = Path(self.directory.name)
        self.base = self.root / "base.json"
        self.output = self.root / "series"

        self.base.write_text(
            json.dumps({
                "description": "Configuration de référence.",
                "instance": "bench_1",
                "settings": {
                    "population_size": 18,
                    "generations": 26,
                    "master_seed": 0,
                },
                "strategies": {
                    "crossover": "uniform_gene",
                    "mutation": "shift_start",
                },
            }),
            encoding="utf-8",
        )

    def generate(self, seeds=(0, 1, 2), settings=None):
        return generate_series(
            self.base,
            self.output,
            "bench_4",
            "essai",
            {} if settings is None else settings,
            seeds,
        )

    def test_default_seed_count(self) -> None:
        arguments = parse_arguments([
            str(self.base),
            str(self.output),
            "--instance", "bench_4",
            "--label", "essai",
        ])

        self.assertEqual(arguments.seeds, 21)
        self.assertEqual(arguments.first_seed, 0)

    def test_generates_one_file_per_seed(self) -> None:
        paths = self.generate()

        self.assertEqual(len(paths), 3)

        for seed, path in enumerate(paths):
            self.assertTrue(path.is_file())
            self.assertEqual(
                path.name,
                f"bench4_essai_s{seed:02d}.json",
            )

            config = load_experiment_config(path)

            self.assertEqual(config.instance_name, "bench_4")
            self.assertEqual(config.settings.master_seed, seed)

    def test_preserves_reference_settings(self) -> None:
        paths = self.generate(settings={"neighborhood_size": 2})

        for path in paths:
            config = load_experiment_config(path)

            self.assertEqual(config.settings.population_size, 18)
            self.assertEqual(config.settings.generations, 26)
            self.assertEqual(config.settings.neighborhood_size, 2)

    def test_preserves_strategies(self) -> None:
        paths = self.generate()

        base = load_experiment_config(self.base)

        for path in paths:
            config = load_experiment_config(path)
            self.assertEqual(config.strategies, base.strategies)

    def test_reference_is_not_modified(self) -> None:
        original = self.base.read_bytes()

        self.generate(settings={"neighborhood_size": 2})

        self.assertEqual(self.base.read_bytes(), original)

    def test_existing_file_is_not_overwritten(self) -> None:
        paths = self.generate()
        original = paths[0].read_bytes()

        with self.assertRaises(GenerationError):
            self.generate(settings={"neighborhood_size": 2})

        self.assertEqual(paths[0].read_bytes(), original)

    def test_duplicate_seeds_are_rejected(self) -> None:
        with self.assertRaises(GenerationError):
            self.generate(seeds=(0, 0))

    def test_negative_seed_is_rejected(self) -> None:
        with self.assertRaises(GenerationError):
            self.generate(seeds=(-1,))

    def test_empty_seeds_are_rejected(self) -> None:
        with self.assertRaises(GenerationError):
            self.generate(seeds=())

    def test_boolean_seed_is_rejected(self) -> None:
        with self.assertRaises(GenerationError):
            self.generate(seeds=(True,))

    def test_unknown_setting_is_rejected(self) -> None:
        with self.assertRaises(InvalidExperimentConfigError):
            self.generate(settings={"unknown_setting": 5})

        self.assertFalse(self.output.exists())

    def test_invalid_setting_type_is_rejected(self) -> None:
        with self.assertRaises(InvalidExperimentConfigError):
            self.generate(settings={"population_size": "six"})

    def test_seed_override_is_rejected(self) -> None:
        with self.assertRaises(GenerationError):
            self.generate(settings={"master_seed": 5})

    def test_unknown_instance_is_rejected(self) -> None:
        with self.assertRaises(GenerationError):
            generate_series(
                self.base,
                self.output,
                "bench_inexistant",
                "essai",
                {},
                (0,),
            )

    def test_invalid_label_is_rejected(self) -> None:
        with self.assertRaises(GenerationError):
            generate_series(
                self.base,
                self.output,
                "bench_4",
                "../essai",
                {},
                (0,),
            )


if __name__ == "__main__":
    unittest.main()
