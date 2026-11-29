"""Génération des configurations d'une série (étape 10h)."""

import argparse
import copy
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from experiments.drivers.run_experiment import (
    ConfigKeys,
    ExperimentDefaults,
    load_experiment_config,
    settings_from,
)


class GenerationDefaults:
    """Constantes du générateur de séries."""

    NAME_PATTERN = r"[a-zA-Z0-9_-]+"
    MASTER_SEED = "master_seed"
    SEED_COUNT = 21
    FIRST_SEED = 0


class GenerationMessages:
    """Messages d'erreur du générateur."""

    INVALID_LABEL = "Nom de série invalide."
    INVALID_INSTANCE = "Nom d'instance invalide."
    MISSING_INSTANCE = "Instance introuvable : {instance}"
    NO_SEEDS = "Aucune graine fournie."
    INVALID_SEEDS = "Les graines doivent être des entiers positifs ou nuls."
    DUPLICATE_SEEDS = "Les graines doivent être distinctes."
    SEED_IN_SETTINGS = "La graine est définie séparément."
    CONFIG_EXISTS = "La configuration existe déjà : {path}"
    INVALID_SEED_COUNT = "Le nombre de graines doit être positif."
    INVALID_SETTINGS = "Les paramètres doivent former un objet JSON."


class GenerationError(Exception):
    """Erreur lors de la génération des configurations."""


def generate_series(
    base_path: Path,
    output_dir: Path,
    instance: str,
    label: str,
    settings: Mapping[str, Any],
    seeds: Sequence[int],
) -> tuple[Path, ...]:
    """Génère une configuration par graine à partir d'une référence."""
    load_experiment_config(base_path)

    if not re.fullmatch(GenerationDefaults.NAME_PATTERN, label):
        raise GenerationError(GenerationMessages.INVALID_LABEL)

    if not re.fullmatch(GenerationDefaults.NAME_PATTERN, instance):
        raise GenerationError(GenerationMessages.INVALID_INSTANCE)

    instance_path = (
        ExperimentDefaults.INSTANCE_DIR / f"{instance}.json"
    )

    if not instance_path.is_file():
        raise GenerationError(GenerationMessages.MISSING_INSTANCE.format(instance=instance))

    if not seeds:
        raise GenerationError(GenerationMessages.NO_SEEDS)

    if any(type(seed) is not int or seed < 0 for seed in seeds):
        raise GenerationError(GenerationMessages.INVALID_SEEDS)

    if len(set(seeds)) != len(seeds):
        raise GenerationError(GenerationMessages.DUPLICATE_SEEDS)

    if GenerationDefaults.MASTER_SEED in settings:
        raise GenerationError(GenerationMessages.SEED_IN_SETTINGS)

    base = json.loads(base_path.read_text(encoding="utf-8"))
    documents = {}

    for seed in seeds:
        document = copy.deepcopy(base)

        document[ConfigKeys.INSTANCE] = instance
        document[ConfigKeys.DESCRIPTION] = (
            f"Série {label} sur {instance}, graine {seed}."
        )

        parameters = document.setdefault(ConfigKeys.SETTINGS, {})
        parameters.update(settings)
        parameters[GenerationDefaults.MASTER_SEED] = seed

        name = f"{instance.replace('_', '')}_{label}_s{seed:02d}"
        path = output_dir / f"{name}.json"

        settings_from(path, parameters)

        if path.exists():
            raise GenerationError(
                GenerationMessages.CONFIG_EXISTS.format(path=path)
            )

        documents[path] = document

    output_dir.mkdir(parents=True, exist_ok=True)

    for path, document in documents.items():
        with path.open("x", encoding="utf-8") as file:
            json.dump(
                document,
                file,
                indent=ExperimentDefaults.JSON_INDENT,
                ensure_ascii=False,
            )
            file.write("\n")

    return tuple(documents)


def parse_arguments(argv: Sequence[str]) -> argparse.Namespace:
    """Lit les arguments du générateur."""
    parser = argparse.ArgumentParser(
        description="Génère les configurations d'une série."
    )

    parser.add_argument("base", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--instance", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--settings", type=json.loads, default={})
    parser.add_argument("--seeds", type=int, default=GenerationDefaults.SEED_COUNT)
    parser.add_argument("--first-seed", type=int, default=GenerationDefaults.FIRST_SEED)

    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> tuple[Path, ...]:
    """Point d'entrée du générateur."""
    arguments = parse_arguments(
        sys.argv[1:] if argv is None else argv
    )

    if arguments.seeds < 1:
        raise GenerationError(GenerationMessages.INVALID_SEED_COUNT)

    if not isinstance(arguments.settings, dict):
        raise GenerationError(GenerationMessages.INVALID_SETTINGS)

    seeds = range(
        arguments.first_seed,
        arguments.first_seed + arguments.seeds,
    )

    paths = generate_series(
        arguments.base,
        arguments.output_dir,
        arguments.instance,
        arguments.label,
        arguments.settings,
        seeds,
    )

    print(f"{len(paths)} configurations générées.")

    return paths


if __name__ == "__main__":
    main()
