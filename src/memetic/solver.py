"""Indirection vers les solveurs MiniZinc : options, limite d'effort, issue et statistiques d'une résolution.

Le reste du projet ne parle jamais directement à minizinc-python : il passe par un ``SolverAdapter``
(décision D2). Chaque adaptateur cache les particularités de son solveur, notamment la façon de limiter
l'effort (décision D10) :

    - ``WallTimeLimit`` : temps mural, compris par tous les solveurs, mais non reproductible ;
    - ``DeterministicTimeLimit`` : temps déterministe de CP-SAT (``max_deterministic_time``), reproductible
      avec un seul thread et une graine fixée.

Il n'existe pas de limite « générique » que chaque solveur traduirait : les unités d'effort ne sont pas
comparables d'un solveur à l'autre. Un adaptateur déclare les types de limites qu'il comprend, et refuse
les autres dès sa construction (``UnsupportedLimitError``).

Une résolution sans solution (insatisfiable, ou budget épuisé) n'est pas une erreur : c'est une issue
(``SolveOutcome``). Seules les pannes lèvent une exception.
"""

import re
from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from enum import Enum
from pathlib import Path
from typing import Any

import minizinc

from src.config import ProjectPaths
from src.model.evaluation import PenaltyWeights
from src.model.shift_rules import ModelVariableNames
from src.utils.io import InstanceFields, ProblemInstance
from src.utils.minizinc_env import locate_minizinc_driver, lookup_solver


# ---------------------------------------------------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------------------------------------------------

class SolverIds:
    """Identifiants des solveurs dans la distribution MiniZinc (``minizinc --solvers``)."""

    CP_SAT: str = "cp-sat"


class SolverDefaults:
    """Valeurs par défaut des options d'un solveur."""

    # Un seul thread : condition de la reproductibilité de CP-SAT sous limite déterministe (D7, D10).
    THREADS: int = 1
    SEED: int = 0

    # Ordre de grandeur mesuré le 2026-11-08 : environ 5 unités pour une première solution de bench_3
    # sans variable fixée ; un sous-problème avec un employé libéré se résout en bien moins.
    DETERMINISTIC_TIME_UNITS: float = 5.0

    # Plus petite valeur acceptée pour un nombre de threads.
    MIN_THREADS: int = 1

    # Recherche fixe par défaut (étape 10k) : avec un seul thread, fzn-cp-sat suit alors l'ordre des variables
    # (search_branching: FIXED_SEARCH). C'est le comportement de toutes les exécutions antérieures au 2026-11-29.
    FREE_SEARCH: bool = False


class ModelObjective:
    """Noms des variables objectif des modèles (D12)."""

    # Coût de couverture : objectif de horaire.mzn (référence) ; aussi défini dans horaire_assoupli.mzn.
    TOTAL_COST: str = "cout_total"
    # cout_total + POIDS_COUVERTURE × violations_couverture : objectif de horaire_assoupli.mzn.
    PENALIZED_COST: str = "cout_penalise"


class RelaxedModelNames:
    """Noms propres au modèle assoupli ``horaire_assoupli.mzn`` (D12)."""

    # Paramètre : poids d'une violation de « au moins 1 », fourni par Python (PenaltyWeights.coverage_violation).
    COVERAGE_WEIGHT: str = "POIDS_COUVERTURE"
    # Variable : nombre de cellules de la plage utile où la demande est positive et personne n'est affecté.
    # Annotée ``::add_to_output`` dans le modèle, pour que minizinc-python la rende avec la solution.
    COVERAGE_VIOLATIONS: str = "violations_couverture"


class MiniZincStatisticNames:
    """Noms standard des statistiques rapportées par MiniZinc (tous les solveurs ne les rapportent pas toutes)."""

    NODES: str = "nodes"
    FAILURES: str = "failures"
    PROPAGATIONS: str = "propagations"
    SOLVE_TIME: str = "solveTime"


class MiniZincStreamTypes:
    """Types des objets du flux JSON de MiniZinc (``--json-stream``) lus en plus de ceux que minizinc-python traite."""

    TYPE_FIELD: str = "type"
    # Ligne de commentaire écrite par le solveur (son journal, avec ``--verbose-solving``) ; minizinc-python l'ignore.
    COMMENT: str = "comment"
    COMMENT_FIELD: str = "comment"


class CpSatFlags:
    """Options de ligne de commande propres à CP-SAT, transmises par minizinc-python.

    minizinc-python transmet chaque mot-clé tel quel, préfixé de ``--`` : il faut écrire ``fzn-flags``,
    car ``fzn_flags`` deviendrait ``--fzn_flags``, que MiniZinc refuse.
    """

    FZN_FLAGS_OPTION: str = "fzn-flags"
    PARAMS_TEMPLATE: str = "--params {parameters}"

    # Paramètres de ``SatParameters`` (proto texte), séparés par des virgules.
    PARAMETER_TEMPLATE: str = "{name}:{value}"
    PARAMETER_SEPARATOR: str = ","
    MAX_DETERMINISTIC_TIME: str = "max_deterministic_time"
    RANDOM_SEED: str = "random_seed"

    # Journal du solveur seul (``-v`` transmis à fzn-cp-sat, la compilation reste silencieuse) : c'est le seul endroit
    # où CP-SAT rapporte le temps déterministe consommé (étape 10d). Il ne change pas la recherche.
    VERBOSE_SOLVING_OPTION: str = "verbose-solving"
    # Ligne de fin du journal, par exemple « %% deterministic_time: 0.253438 ». Ancrée en début de ligne, pour ne pas
    # lire le paramètre « max_deterministic_time » de la ligne « %% Parameters: ... ».
    DETERMINISTIC_TIME_PATTERN: re.Pattern[str] = re.compile(
        r"^%%\s*deterministic_time:\s*([0-9.]+(?:[eE][-+]?[0-9]+)?)\s*$", re.MULTILINE
    )


class MiniZincPythonArguments:
    """Mots-clés de ``minizinc.Instance.solve`` utilisés par les adaptateurs."""

    THREADS: str = "processes"
    TIME_LIMIT: str = "time_limit"
    INTERMEDIATE_SOLUTIONS: str = "intermediate_solutions"
    FREE_SEARCH: str = "free_search"


# ---------------------------------------------------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------------------------------------------------

class SolverMessages:
    """Gabarits des messages d'erreur des solveurs."""

    UNSUPPORTED_LIMIT: str = "Le solveur {solver_id} ne comprend pas la limite {limit} ; limites comprises : {supported}."
    NON_POSITIVE_LIMIT: str = "La limite {limit} doit être strictement positive ; trouvé {value}."
    INVALID_THREADS: str = "Le nombre de threads doit être au moins {minimum} ; trouvé {value}."
    SOLVER_FAILURE: str = "Le solveur {solver_id} a échoué sur l'instance {instance} : {detail}"
    UNEXPECTED_STATUS: str = "Le solveur {solver_id} a rendu le statut inattendu {status} sur l'instance {instance}."


class SolverError(Exception):
    """Erreur de base pour toute panne d'un solveur (jamais pour une simple absence de solution)."""


class InvalidSolverOptionsError(SolverError):
    """Une option du solveur est hors de son domaine (limite nulle ou négative, nombre de threads invalide)."""


class UnsupportedLimitError(SolverError):
    """L'adaptateur ne sait pas traduire ce type de limite d'effort pour son solveur."""


class SolverFailureError(SolverError):
    """MiniZinc ou le solveur a échoué (erreur de syntaxe dans une contrainte ajoutée, statut ERROR, …)."""


# ---------------------------------------------------------------------------------------------------------------------
# Options
# ---------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class EffortLimit:
    """Limite d'effort d'une résolution. Classe de base : seules ses sous-classes sont utilisées."""


@dataclass(frozen=True)
class WallTimeLimit(EffortLimit):
    """Temps mural en secondes. Compris par tous les solveurs, mais les résultats ne sont pas reproductibles."""

    seconds: float

    def __post_init__(self) -> None:
        if self.seconds <= 0:
            raise InvalidSolverOptionsError(
                SolverMessages.NON_POSITIVE_LIMIT.format(limit=type(self).__name__, value=self.seconds)
            )


@dataclass(frozen=True)
class DeterministicTimeLimit(EffortLimit):
    """Temps déterministe de CP-SAT (``max_deterministic_time``), en unités propres à CP-SAT.

    Reproductible avec un seul thread et une graine fixée. Une unité vaut environ une seconde de calcul,
    mais ce n'est pas une durée : seul compte le fait que deux appels identiques font le même travail.
    """

    units: float

    def __post_init__(self) -> None:
        if self.units <= 0:
            raise InvalidSolverOptionsError(
                SolverMessages.NON_POSITIVE_LIMIT.format(limit=type(self).__name__, value=self.units)
            )


@dataclass(frozen=True)
class SolverOptions:
    """Options d'une résolution : limite d'effort, graine, nombre de threads et recherche libre.

    ``free_search`` (étape 10k) laisse le solveur choisir sa stratégie de recherche (option ``-f`` de MiniZinc) au
    lieu de suivre l'ordre des variables. Avec CP-SAT et un seul thread, il alterne alors plusieurs stratégies
    (``search_branching: AUTOMATIC_SEARCH``), toujours de façon reproductible sous limite déterministe. Mesuré sur
    bench_3 : même résultat pour les petits sous-problèmes, nettement meilleur pour les gros (3 employés libérés, ou
    une libération partielle de 30 variables).

    Vérifié le 2026-12-01 dans le journal du solveur : avec ``-f`` et un seul thread, ``fzn-cp-sat`` pose de lui-même
    ``interleave_search: true`` et entrelace un portefeuille de sous-solveurs (``default_lp``, ``max_lp``,
    ``quick_restart``, ``core_or_no_lp``, des LNS et une recherche locale). Le portefeuille monothread du témoin de 10j
    (``num_workers:1,interleave_search:true``) n'ajoute donc rien à la recherche libre : trajectoires identiques au bit
    près sur bench_4.
    """

    limit: EffortLimit = field(default_factory=lambda: DeterministicTimeLimit(SolverDefaults.DETERMINISTIC_TIME_UNITS))
    seed: int = SolverDefaults.SEED
    threads: int = SolverDefaults.THREADS
    free_search: bool = SolverDefaults.FREE_SEARCH

    def __post_init__(self) -> None:
        if self.threads < SolverDefaults.MIN_THREADS:
            raise InvalidSolverOptionsError(
                SolverMessages.INVALID_THREADS.format(minimum=SolverDefaults.MIN_THREADS, value=self.threads)
            )


# ---------------------------------------------------------------------------------------------------------------------
# Modèle résolu (D12)
# ---------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class ModelVariant:
    """Un modèle MiniZinc que le ``SolverAdapter`` peut résoudre (Stratégie, D5 ; décision D12).

    ``objective`` est le nom de la variable minimisée par le modèle : c'est sur elle que porte une borne de coût
    ajoutée (``LocalSearchConstraints.COST_BOUND``). ``penalizes_coverage`` est vrai si la couverture
    « au moins 1 » est une pénalité dans l'objectif plutôt qu'une contrainte dure ; le modèle attend alors le
    paramètre ``RelaxedModelNames.COVERAGE_WEIGHT``.
    """

    name: str
    path: Path
    objective: str
    penalizes_coverage: bool

    def parameters(self, weights: PenaltyWeights) -> dict[str, int]:
        """Paramètres propres à ce modèle, à transmettre à MiniZinc en plus des données de l'instance.

        ``{RelaxedModelNames.COVERAGE_WEIGHT: weights.coverage_violation}`` si ``penalizes_coverage``, sinon un
        dictionnaire vide : MiniZinc refuse une valeur pour un paramètre que le modèle ne déclare pas.
        """
        if self.penalizes_coverage:
            return {RelaxedModelNames.COVERAGE_WEIGHT: weights.coverage_violation}
        return {}


class ModelVariants:
    """Les deux modèles du projet (D12)."""

    # Modèle original fourni, couverture dure. Référence : résolution complète, comparaisons, « peine de mort ».
    REFERENCE: ModelVariant = ModelVariant(
        name="reference",
        path=ProjectPaths.REFERENCE_MODEL_FILE,
        objective=ModelObjective.TOTAL_COST,
        penalizes_coverage=False,
    )
    # Modèle du pipeline : même fonction de coût que CostEvaluator.total.
    RELAXED: ModelVariant = ModelVariant(
        name="relaxed",
        path=ProjectPaths.RELAXED_MODEL_FILE,
        objective=ModelObjective.PENALIZED_COST,
        penalizes_coverage=True,
    )


# ---------------------------------------------------------------------------------------------------------------------
# Résultat d'une résolution
# ---------------------------------------------------------------------------------------------------------------------

class SolveOutcome(Enum):
    """Issue d'une résolution, indépendante du solveur."""

    OPTIMAL = "optimal"                # solution prouvée optimale (pour le problème posé, contraintes ajoutées comprises)
    FEASIBLE = "feasible"              # solution trouvée, optimalité non prouvée (budget épuisé)
    UNSATISFIABLE = "unsatisfiable"    # aucune solution n'existe
    NO_SOLUTION = "no_solution"        # budget épuisé avant toute solution

    @property
    def has_solution(self) -> bool:
        """Vrai si la résolution a produit une solution."""
        return self in (SolveOutcome.OPTIMAL, SolveOutcome.FEASIBLE)


@dataclass(frozen=True)
class SolverStatistics:
    """Charge de travail d'une résolution (D10), d'après les statistiques standard de MiniZinc.

    Chaque champ vaut ``None`` si le solveur ne le rapporte pas (CP-SAT ne rapporte pas ``nodes``).
    ``nodes``, ``failures`` et ``propagations`` sont déterministes sous limite déterministe ;
    ``solve_time`` ne l'est jamais (D8). ``deterministic_time`` (étape 10d) est le temps déterministe consommé, dans
    les unités de ``DeterministicTimeLimit`` : déterministe, et comparable d'une machine à l'autre. Seul CP-SAT le
    rapporte, dans son journal.
    """

    nodes: int | None = None
    failures: int | None = None
    propagations: int | None = None
    solve_time: timedelta | None = None
    deterministic_time: float | None = None


class CommentCapturingInstance(minizinc.Instance):
    """``minizinc.Instance`` qui garde les commentaires du flux JSON (le journal du solveur), que minizinc-python
    ignore, dans ``solver_comments`` (étape 10d).

    S'appuie sur ``_parse_stream_obj``, une méthode interne de minizinc-python (0.10) : si elle change, les tests du
    temps déterministe (``tests/test_solver.py``) échouent.
    """

    def __init__(self, solver: minizinc.Solver, model: minizinc.Model) -> None:
        super().__init__(solver, model)
        self.solver_comments: list[str] = []

    def _parse_stream_obj(self, obj, statistics):
        if obj.get(MiniZincStreamTypes.TYPE_FIELD) == MiniZincStreamTypes.COMMENT:
            self.solver_comments.append(obj.get(MiniZincStreamTypes.COMMENT_FIELD, ""))
        return super()._parse_stream_obj(obj, statistics)


@dataclass(frozen=True)
class SolverRun:
    """Résultat d'une résolution : issue, meilleure solution trouvée et statistiques.

    ``variables`` associe chaque nom de ``ModelVariableNames`` à sa liste indexée par employé, dans la forme
    attendue par ``Horaire.from_model_variables`` ; il vaut ``None`` si aucune solution n'a été trouvée,
    comme ``objective``.
    """

    outcome: SolveOutcome
    variables: Mapping[str, Sequence[Any]] | None
    objective: int | None
    statistics: SolverStatistics


# ---------------------------------------------------------------------------------------------------------------------
# Adaptateurs
# ---------------------------------------------------------------------------------------------------------------------

class SolverAdapter(ABC):
    """Indirection vers un solveur MiniZinc (D2) : traduit les options, lance le modèle, traduit le résultat.

    Patron Méthode modèle : ``solve`` est commun à tous les solveurs ; une sous-classe ne fournit que son
    identifiant, les limites qu'elle comprend et la traduction des options en arguments de minizinc-python.

    Le modèle résolu est une ``ModelVariant`` (D12) : ``ModelVariants.RELAXED`` par défaut, le modèle du pipeline ;
    ``ModelVariants.REFERENCE`` pour le modèle original, à couverture dure. ``weights`` fournit le poids de la
    pénalité de couverture au modèle qui l'attend.
    """

    # Variables de décision récupérées dans chaque solution, une liste indexée par employé.
    EMPLOYEE_VARIABLES: tuple[str, ...] = (
        ModelVariableNames.START,
        ModelVariableNames.BREAK1,
        ModelVariableNames.LUNCH,
        ModelVariableNames.BREAK2,
        ModelVariableNames.END,
        ModelVariableNames.ACTIVITIES,
    )

    def __init__(
            self,
            options: SolverOptions = SolverOptions(),
            model: ModelVariant = ModelVariants.RELAXED,
            weights: PenaltyWeights = PenaltyWeights(),
    ) -> None:
        """Vérifie que la limite est comprise, localise MiniZinc et le solveur, et prépare le ``minizinc.Model``.

        Le ``minizinc.Model`` est construit une seule fois et partagé par tous les appels à ``solve`` (étape 12-0) :
        il garde en cache l'analyse d'interface de MiniZinc (``--model-interface-only``, environ 0,14 s), qu'un
        modèle neuf referait à chaque appel. Il n'est jamais modifié : chaque appel construit sa propre
        ``minizinc.Instance``, qui copie le modèle avant de recevoir ses données et ses contraintes.

        Raises:
            UnsupportedLimitError: si le type de ``options.limit`` n'est pas dans ``supported_limits()``.
            MiniZincNotFoundError, SolverNotAvailableError: propagées depuis ``src.utils.minizinc_env``.
        """
        if not isinstance(options.limit, self.supported_limits()):
            supported_names = ", ".join(limit_type.__name__ for limit_type in self.supported_limits())
            raise UnsupportedLimitError(
                SolverMessages.UNSUPPORTED_LIMIT.format(
                    solver_id=self.solver_id(), limit=type(options.limit).__name__, supported=supported_names
                )
            )
        self.options = options
        self.model = model
        self.weights = weights
        self.solver = lookup_solver(self.solver_id(), locate_minizinc_driver())
        self.minizinc_model = minizinc.Model(self.model.path)

    @classmethod
    @abstractmethod
    def solver_id(cls) -> str:
        """Identifiant du solveur dans la distribution MiniZinc."""

    @classmethod
    @abstractmethod
    def supported_limits(cls) -> tuple[type[EffortLimit], ...]:
        """Types de limites d'effort que cet adaptateur sait traduire."""

    @abstractmethod
    def solver_arguments(self) -> dict[str, Any]:
        """Arguments de ``minizinc.Instance.solve`` qui traduisent ``self.options`` pour ce solveur."""

    def solve(self, instance: ProblemInstance, extra_constraints: Sequence[str] = ()) -> SolverRun:
        """Résout le modèle ``self.model`` sur ``instance``, avec en plus les contraintes MiniZinc ``extra_constraints``.

        Chaque élément de ``extra_constraints`` est un item MiniZinc complet (ex. ``"constraint debut[1] = 4;"``).
        Sans contrainte ajoutée, c'est la résolution complète du modèle (référence de D10). Les paramètres propres
        au modèle (``self.model.parameters(self.weights)``) sont transmis avec les données de l'instance.
        ``SolverRun.objective`` est la valeur de ``self.model.objective``.

        Raises:
            SolverFailureError: si MiniZinc échoue (contrainte mal formée, statut ERROR ou inattendu).
        """
        minizinc_instance = CommentCapturingInstance(self.solver, self.minizinc_model)
        for name, value in self.model.parameters(self.weights).items():
            minizinc_instance[name] = value
        self._assign_instance_data(minizinc_instance, instance)
        for constraint in extra_constraints:
            minizinc_instance.add_string(constraint)

        try:
            # Solutions intermédiaires : quelle que soit la façon dont le solveur s'arrête, la dernière reçue
            # est la meilleure trouvée.
            result = minizinc_instance.solve(
                **{MiniZincPythonArguments.INTERMEDIATE_SOLUTIONS: True}, **self.solver_arguments()
            )
        except minizinc.MiniZincError as error:
            raise SolverFailureError(
                SolverMessages.SOLVER_FAILURE.format(solver_id=self.solver_id(), instance=instance.name, detail=error)
            ) from error

        outcome = self._outcome_of(result.status, instance)
        statistics = self._statistics_of(
            result.statistics, deterministic_time=self.deterministic_time_of(minizinc_instance.solver_comments)
        )
        if not outcome.has_solution:
            return SolverRun(outcome=outcome, variables=None, objective=None, statistics=statistics)

        best_solution = result.solution[-1]
        variables = {name: getattr(best_solution, name) for name in self.EMPLOYEE_VARIABLES}
        return SolverRun(
            outcome=outcome, variables=variables, objective=int(best_solution.objective), statistics=statistics
        )

    @staticmethod
    def _assign_instance_data(minizinc_instance: minizinc.Instance, instance: ProblemInstance) -> None:
        """Transmet les paramètres de ``instance`` à MiniZinc, sans passer par un fichier."""
        minizinc_instance[InstanceFields.EMPLOYEE_COUNT] = instance.employee_count
        minizinc_instance[InstanceFields.ACTIVITY_COUNT] = instance.activity_count
        minizinc_instance[InstanceFields.PERIOD_COUNT] = instance.period_count
        minizinc_instance[InstanceFields.DEMAND] = instance.demand.tolist()
        minizinc_instance[InstanceFields.OVER_COST] = instance.over_cost.tolist()
        minizinc_instance[InstanceFields.UNDER_COST] = instance.under_cost.tolist()

    def _outcome_of(self, status: minizinc.Status, instance: ProblemInstance) -> SolveOutcome:
        """Traduit un statut minizinc-python en issue ; ERROR et UNBOUNDED sont des pannes.

        Raises:
            SolverFailureError: pour un statut qui ne correspond à aucune issue.
        """
        outcomes_by_status = {
            minizinc.Status.OPTIMAL_SOLUTION: SolveOutcome.OPTIMAL,
            minizinc.Status.SATISFIED: SolveOutcome.FEASIBLE,
            minizinc.Status.ALL_SOLUTIONS: SolveOutcome.FEASIBLE,
            minizinc.Status.UNSATISFIABLE: SolveOutcome.UNSATISFIABLE,
            minizinc.Status.UNKNOWN: SolveOutcome.NO_SOLUTION,
        }
        if status not in outcomes_by_status:
            raise SolverFailureError(
                SolverMessages.UNEXPECTED_STATUS.format(solver_id=self.solver_id(), status=status.name, instance=instance.name)
            )
        return outcomes_by_status[status]

    @staticmethod
    def deterministic_time_of(solver_comments: Sequence[str]) -> float | None:
        """Le temps déterministe consommé, lu dans le journal du solveur ; ``None`` par défaut (le solveur ne le
        rapporte pas). ``CpSatAdapter`` le redéfinit."""
        return None

    @staticmethod
    def _statistics_of(raw_statistics: Mapping[str, Any], deterministic_time: float | None = None) -> SolverStatistics:
        """Extrait les statistiques standard ; une statistique absente vaut ``None``. ``deterministic_time`` vient
        du journal du solveur (``deterministic_time_of``)."""

        def optional_int(name: str) -> int | None:
            value = raw_statistics.get(name)
            return None if value is None else int(value)

        return SolverStatistics(
            nodes=optional_int(MiniZincStatisticNames.NODES),
            failures=optional_int(MiniZincStatisticNames.FAILURES),
            propagations=optional_int(MiniZincStatisticNames.PROPAGATIONS),
            solve_time=raw_statistics.get(MiniZincStatisticNames.SOLVE_TIME),
            deterministic_time=deterministic_time,
        )


class CpSatAdapter(SolverAdapter):
    """Adaptateur pour OR-Tools CP-SAT, le solveur par défaut (D2).

    Limites comprises : ``DeterministicTimeLimit`` (par défaut, reproductible avec un seul thread)
    et ``WallTimeLimit``. La graine est transmise dans les deux cas, et la recherche libre si elle est demandée. Le journal du solveur est demandé
    (``--verbose-solving``) pour lire le temps déterministe consommé (étape 10d).
    """

    @classmethod
    def solver_id(cls) -> str:
        return SolverIds.CP_SAT

    @classmethod
    def supported_limits(cls) -> tuple[type[EffortLimit], ...]:
        return DeterministicTimeLimit, WallTimeLimit

    def solver_arguments(self) -> dict[str, Any]:
        parameters = [CpSatFlags.PARAMETER_TEMPLATE.format(name=CpSatFlags.RANDOM_SEED, value=self.options.seed)]
        arguments: dict[str, Any] = {
            MiniZincPythonArguments.THREADS: self.options.threads,
            CpSatFlags.VERBOSE_SOLVING_OPTION: True,
        }
        # Absent quand il est faux : les arguments restent exactement ceux d'avant l'étape 10k.
        if self.options.free_search:
            arguments[MiniZincPythonArguments.FREE_SEARCH] = True

        limit = self.options.limit
        if isinstance(limit, DeterministicTimeLimit):
            parameters.append(
                CpSatFlags.PARAMETER_TEMPLATE.format(name=CpSatFlags.MAX_DETERMINISTIC_TIME, value=limit.units)
            )
        elif isinstance(limit, WallTimeLimit):
            arguments[MiniZincPythonArguments.TIME_LIMIT] = timedelta(seconds=limit.seconds)

        arguments[CpSatFlags.FZN_FLAGS_OPTION] = CpSatFlags.PARAMS_TEMPLATE.format(
            parameters=CpSatFlags.PARAMETER_SEPARATOR.join(parameters)
        )
        return arguments

    @staticmethod
    def deterministic_time_of(solver_comments: Sequence[str]) -> float | None:
        """La dernière valeur « %% deterministic_time: ... » du journal de CP-SAT ; ``None`` si absente."""
        matches = CpSatFlags.DETERMINISTIC_TIME_PATTERN.findall("".join(solver_comments))
        if not matches:
            return None
        return float(matches[-1])
