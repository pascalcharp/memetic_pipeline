"""Lancement parallèle d'une série d'expériences (étape 10h)."""

import argparse
import dataclasses
import json
import sys
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from collections.abc import Sequence

from experiments.drivers.run_experiment import (
    ExperimentConfig,
    ExperimentDefaults,
    ResultKeys,
    append_explog_entry,
    display_path,
    explog_entry,
    load_experiment_config,
    results_document,
    run_experiment,
    write_results,
)


class SeriesDefaults:
    """Paramètres par défaut du lanceur."""

    WORKERS: int = 4


class SeriesMessages:
    """Messages d'erreur du lanceur."""

    DUPLICATE_RESULTS = "Plusieurs résultats valides pour {name}."
    INVALID_WORKERS = "Le nombre de processus doit être positif."
    MISSING_DIRECTORY = "Répertoire introuvable : {path}"
    EMPTY_DIRECTORY = "Aucune configuration dans {path}."
    EXPERIMENT_FAILED = "Erreur : {name} : {error}"
    FAILED_EXPERIMENTS = "Expériences en échec : {names}"


class SeriesError(Exception):
    """Erreur lors du lancement d'une série."""


def existing_result(
    config: ExperimentConfig,
    results_root: Path,
) -> Path | None:
    """Recherche un résultat complet correspondant à la configuration."""
    matches = []

    for path in sorted(results_root.rglob(f"{config.name}_*.json")):
        try:
            document = json.loads(path.read_text(encoding="utf-8"))

            if (
                document[ResultKeys.SCHEMA_VERSION]
                == ExperimentDefaults.RESULTS_SCHEMA_VERSION
                and document[ResultKeys.EXPERIMENT] == config.name
                and document[ResultKeys.INSTANCE] == config.instance_name
                and document[ResultKeys.SETTINGS]
                == dataclasses.asdict(config.settings)
                and document[ResultKeys.STRATEGIES]
                == config.strategies.to_json()
            ):
                # Valide les champs nécessaires à la journalisation.
                explog_entry(
                    config,
                    document,
                    path,
                    datetime.fromisoformat(
                        document[ResultKeys.STARTED_AT]
                    ),
                )
                matches.append(path)

        except (OSError, ValueError, KeyError, TypeError):
            continue

    if len(matches) > 1:
        raise SeriesError(
            SeriesMessages.DUPLICATE_RESULTS.format(name=config.name)
        )

    return matches[0] if matches else None


def execute_config(
    config_path: Path,
    results_root: Path,
) -> Path:
    """Exécute une configuration dans un processus indépendant."""
    config = load_experiment_config(config_path)
    outcome = run_experiment(config)
    document = results_document(config, outcome)

    results_dir = results_root / outcome.started_at.strftime(
        ExperimentDefaults.DATE_FORMAT
    )

    return write_results(
        document,
        results_dir,
        config.name,
        outcome.started_at,
    )


def journal_result(
    config: ExperimentConfig,
    results_path: Path,
    log_path: Path,
) -> None:
    """Journalise un résultat sans ajouter une entrée redondante."""
    document = json.loads(
        results_path.read_text(encoding="utf-8")
    )

    marker = f"- Résultats : `{display_path(results_path)}`"

    if log_path.exists():
        content = log_path.read_text(encoding="utf-8")
        if marker in content.splitlines():
            return

    started_at = datetime.fromisoformat(
        document[ResultKeys.STARTED_AT]
    )

    entry = explog_entry(
        config,
        document,
        results_path,
        started_at,
    )

    append_explog_entry(log_path, entry)


def run_series(
    config_dir: Path,
    workers: int = SeriesDefaults.WORKERS,
    results_root: Path = ExperimentDefaults.RESULTS_ROOT,
    log_path: Path = ExperimentDefaults.EXPLOG_FILE,
) -> tuple[Path, ...]:
    """Exécute les configurations restantes et journalise les résultats."""
    if workers < 1:
        raise SeriesError(
            SeriesMessages.INVALID_WORKERS
        )

    if not config_dir.is_dir():
        raise SeriesError(
            SeriesMessages.MISSING_DIRECTORY.format(path=config_dir)
        )

    paths = sorted(config_dir.glob("*.json"))

    if not paths:
        raise SeriesError(
            SeriesMessages.EMPTY_DIRECTORY.format(path=config_dir)
        )

    configs = [
        load_experiment_config(path)
        for path in paths
    ]

    pending = []
    completed = []
    failures = []

    for config in configs:
        result = existing_result(config, results_root)

        if result is not None:
            journal_result(config, result, log_path)
            completed.append(result)
            print(f"Déjà terminé : {config.name}", flush=True)
        else:
            pending.append(config)

    print(
        f"{len(pending)} expériences restantes ; "
        f"{workers} processus.",
        flush=True,
    )

    if not pending:
        return tuple(completed)

    with ProcessPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(
                execute_config,
                config.path,
                results_root,
            ): config
            for config in pending
        }

        for future in as_completed(futures):
            config = futures[future]

            try:
                result = future.result()
                journal_result(config, result, log_path)
                completed.append(result)

                print(
                    f"Terminé : {config.name} "
                    f"({len(completed)}/{len(configs)})",
                    flush=True,
                )

            except Exception as error:
                failures.append(config.name)
                traceback.print_exc()

                print(
                    SeriesMessages.EXPERIMENT_FAILED.format(
                        name=config.name, error=error
                    ),
                    file=sys.stderr,
                    flush=True,
                )

    if failures:
        raise SeriesError(
            SeriesMessages.FAILED_EXPERIMENTS.format(
                names=", ".join(failures)
            )
        )

    return tuple(completed)


def parse_arguments(argv: Sequence[str]) -> argparse.Namespace:
    """Lit les arguments du lanceur."""
    parser = argparse.ArgumentParser(
        description="Exécute une série d'expériences en parallèle."
    )

    parser.add_argument("config_dir", type=Path)
    parser.add_argument(
        "--workers",
        type=int,
        default=SeriesDefaults.WORKERS,
    )
    parser.add_argument(
        "--results-root",
        type=Path,
        default=ExperimentDefaults.RESULTS_ROOT,
    )
    parser.add_argument(
        "--log",
        type=Path,
        default=ExperimentDefaults.EXPLOG_FILE,
    )

    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> tuple[Path, ...]:
    """Point d'entrée du lanceur de séries."""
    arguments = parse_arguments(
        sys.argv[1:] if argv is None else argv
    )

    return run_series(
        arguments.config_dir,
        arguments.workers,
        arguments.results_root,
        arguments.log,
    )


if __name__ == "__main__":
    main()
