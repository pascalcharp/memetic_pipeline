"""Catalogue des stratégies choisies par leur nom (étape 10c, D5).

Une expérience décrit ses stratégies par leur **nom**, dans son fichier de configuration :

    "strategies": {"crossover": "uniform_gene", "mutation": {"name": "activity", "parameters": {}}}

Le catalogue tient un registre (``OperatorRegistry``, étape 7a) par **rôle** du pseudo-code. Chaque nom y est associé
à une fabrique, qui reçoit le **contexte de construction** (``BuildContext`` : l'instance et l'encodage, qui ne
viennent pas du fichier de configuration) et les paramètres du choix. Les noms sont stables : ils figurent dans les
configurations et dans les fichiers de résultats ; ils ne dépendent pas du nom des classes.

Rôles couverts : le croisement, la mutation, le critère d'arrêt, le voisinage de la recherche locale (étape 10k) et
la sélection des parents (étape 10i, interdiction de l'inceste). Les autres rôles (sélection des individus à muter,
survivants, restart) suivront le même patron : un nom dans ``StrategyRoles``, un registre dans ``StrategyCatalog``, un champ dans
``StrategyChoices``.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from src.ga.chromosome import Encoding
from src.ga.operators import (
    ActivityMutation,
    AlignedUniformCrossover,
    BlockBoundaryMutation,
    ConsensusCrossover,
    Crossover,
    CutBreakCrossover,
    GreedyCoverageCrossover,
    GuidedCutCrossover,
    JunctionModes,
    LinearInterpolationCrossover,
    LinearOrderCrossover,
    MixedCrossover,
    MixedMutation,
    OnePointBlockCrossover,
    Mutation,
    OperatorDefaults,
    RandomGenomeCrossover,
    RandomGenomeMutation,
    ShiftStartMutation,
    TemporalCutCrossover,
    UniformGeneCrossover,
)
from src.ga.registry import OperatorRegistry
from src.ga.selection import AgeLayeredTournamentSelector, ParentSelector, SelectionDefaults, TournamentSelector
from src.memetic.adaptive import AdaptiveDefaults, AdaptiveNeighborhood
from src.memetic.local_search import (
    Neighborhood,
    NeighborhoodDefaults,
    RandomEmployeesNeighborhood,
    RepairModes,
    TimeWindowNeighborhood,
    WindowChoices,
)
from src.memetic.complementary import ComplementaryDefaults, ComplementaryPairSelector
from src.memetic.pairing import DistantPairSelector, PairingDefaults
from src.memetic.termination import EffortBudget, EffortMetrics, GenerationLimit, TerminationCriterion
from src.observability.hub import ObservationHub
from src.utils.io import ProblemInstance


class StrategyRoles:
    """Rôles du pseudo-code que le catalogue sait construire ; ce sont aussi les clés de ``strategies``."""

    CROSSOVER: str = "crossover"
    MUTATION: str = "mutation"
    TERMINATION: str = "termination"
    NEIGHBORHOOD: str = "neighborhood"
    PARENT_SELECTOR: str = "parent_selector"
    ALL: tuple[str, ...] = (CROSSOVER, MUTATION, TERMINATION, NEIGHBORHOOD, PARENT_SELECTOR)


class StrategyNames:
    """Noms stables des stratégies, tels qu'écrits dans les configurations et les résultats."""

    # Croisements
    UNIFORM_GENE: str = "uniform_gene"
    # Étape 10i : croisement uniforme après appariement des employés des deux parents
    ALIGNED_UNIFORM: str = "aligned_uniform"
    GREEDY_COVERAGE: str = "greedy_coverage"
    TEMPORAL_CUT: str = "temporal_cut"
    GUIDED_CUT: str = "guided_cut"
    ONE_POINT: str = "one_point"
    LINEAR_ORDER: str = "linear_order"
    LINEAR_INTERPOLATION: str = "linear_interpolation"
    CUT_BREAK: str = "cut_break"
    # Étape 10i : extrapolation du consensus (d'après EDX), et mélange de croisements
    CONSENSUS: str = "consensus"
    MIXED: str = "mixed"
    # Témoin de l'étape 10d, même nom pour le croisement et pour la mutation : des génomes tirés au hasard
    RANDOM_GENOME: str = "random_genome"
    # Mutations
    SHIFT_START: str = "shift_start"
    BLOCK_BOUNDARY: str = "block_boundary"
    ACTIVITY: str = "activity"
    # Critères d'arrêt (étape 10k)
    GENERATION_LIMIT: str = "generation_limit"
    EFFORT_BUDGET: str = "effort_budget"
    # Voisinages de la recherche locale (étape 10k)
    RANDOM_EMPLOYEES: str = "random_employees"
    TIME_WINDOW: str = "time_window"
    ADAPTIVE: str = "adaptive"
    # Sélection des parents (étape 10i) : le tournoi de référence, l'interdiction de l'inceste, et l'accouplement
    # complémentaire
    TOURNAMENT: str = "tournament"
    DISTANT_PAIRS: str = "distant_pairs"
    COMPLEMENTARY_PAIRS: str = "complementary_pairs"
    AGE_LAYERED_TOURNAMENT: str = "age_layered_tournament"


class StrategyKeys:
    """Clés de la forme objet d'un choix : ``{"name": ..., "parameters": {...}}``."""

    NAME: str = "name"
    PARAMETERS: str = "parameters"
    ALLOWED: tuple[str, ...] = (NAME, PARAMETERS)
    # Un croisement du mélange ``mixed`` (étape 10i) : un choix, plus son poids.
    WEIGHT: str = "weight"
    MIXED_ALLOWED: tuple[str, ...] = (NAME, PARAMETERS, WEIGHT)


class CatalogDefaults:
    """Choix par défaut (ceux de l'assemblage de référence) et nom des registres."""

    CROSSOVER: str = StrategyNames.UNIFORM_GENE
    MUTATION: str = StrategyNames.SHIFT_START
    TERMINATION: str = StrategyNames.GENERATION_LIMIT
    NEIGHBORHOOD: str = StrategyNames.RANDOM_EMPLOYEES
    PARENT_SELECTOR: str = StrategyNames.TOURNAMENT
    # Nom réservé : chaque fabrique reçoit le contexte de construction sous ce nom, en plus des paramètres du choix.
    CONTEXT_PARAMETER: str = "context"
    # Les croisements du mélange ``mixed`` sont numérotés à partir de 1 dans les messages d'erreur.
    FIRST_MIXED_POSITION: int = 1
    REGISTRY_NAMES: dict[str, str] = {
        StrategyRoles.CROSSOVER: "croisements",
        StrategyRoles.MUTATION: "mutations",
        StrategyRoles.TERMINATION: "critères d'arrêt",
        StrategyRoles.NEIGHBORHOOD: "voisinages",
        StrategyRoles.PARENT_SELECTOR: "sélecteurs de parents",
    }


class CatalogMessages:
    """Gabarits des messages d'erreur du catalogue."""

    UNKNOWN_ROLE: str = "Rôle de stratégie « {role} » inconnu ; rôles connus : {known}."
    RESERVED_PARAMETER: str = (
        "Le paramètre « {parameter} » de la stratégie « {name} » ({role}) est réservé : le catalogue y passe le "
        "contexte de construction."
    )
    MISSING_CONTEXT: str = (
        "La stratégie « {name} » a besoin de « {field} » dans le contexte de construction, qui ne le fournit pas."
    )
    INVALID_MIXED_ENTRY: str = (
        "Élément {position} du mélange de {role} invalide : {entry} ; il faut un objet avec les clés « {name} » et "
        "« {weight} », et au plus « {parameters} » en plus."
    )


class StrategyError(Exception):
    """Erreur de base du catalogue des stratégies."""


class UnknownStrategyRoleError(StrategyError):
    """Le catalogue ne connaît pas ce rôle."""


class ReservedStrategyParameterError(StrategyError):
    """Un choix donne un paramètre au nom réservé au contexte de construction."""


class MissingBuildContextError(StrategyError):
    """Une fabrique a besoin d'un champ du contexte de construction qui n'a pas été fourni."""


class InvalidMixedCrossoverError(StrategyError):
    """Un élément d'un mélange ``mixed`` (croisements, ou mutations depuis l'étape 10i) n'est pas décrit par un nom,
    un poids et d'éventuels paramètres."""


@dataclass(frozen=True)
class BuildContext:
    """Ce dont les fabriques ont besoin et qui ne vient pas du fichier de configuration.

    ``dispatcher`` et ``generations`` servent aux critères d'arrêt (étape 10k) : le hub auquel abonner un critère
    qui écoute les événements, et le nombre de générations de l'assemblage (``AssemblySettings.generations``), limite
    de ``generation_limit`` et plafond de sécurité de ``effort_budget``. ``neighborhood_size`` est le nombre
    d'employés que libère ``random_employees`` (``AssemblySettings.neighborhood_size``), ``tournament_size`` la taille
    du tournoi des sélecteurs de parents (``AssemblySettings.tournament_size``). Les fabriques qui en ont besoin lèvent
    ``MissingBuildContextError`` s'ils manquent.
    """

    instance: ProblemInstance
    encoding: Encoding
    dispatcher: ObservationHub | None = None
    generations: int | None = None
    neighborhood_size: int | None = None
    tournament_size: int | None = None


@dataclass(frozen=True)
class StrategyChoice:
    """Une stratégie choisie par son nom, avec les paramètres de sa fabrique (aucun par défaut)."""

    name: str
    parameters: Mapping[str, Any] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        return {StrategyKeys.NAME: self.name, StrategyKeys.PARAMETERS: dict(self.parameters)}


@dataclass(frozen=True)
class StrategyChoices:
    """Une stratégie par rôle. Les valeurs par défaut redonnent l'assemblage de référence."""

    crossover: StrategyChoice = field(default_factory=lambda: StrategyChoice(CatalogDefaults.CROSSOVER))
    mutation: StrategyChoice = field(default_factory=lambda: StrategyChoice(CatalogDefaults.MUTATION))
    termination: StrategyChoice = field(default_factory=lambda: StrategyChoice(CatalogDefaults.TERMINATION))
    neighborhood: StrategyChoice = field(default_factory=lambda: StrategyChoice(CatalogDefaults.NEIGHBORHOOD))
    parent_selector: StrategyChoice = field(default_factory=lambda: StrategyChoice(CatalogDefaults.PARENT_SELECTOR))

    def by_role(self) -> dict[str, StrategyChoice]:
        """Le choix de chaque rôle, dans l'ordre de ``StrategyRoles.ALL``."""
        return {
            StrategyRoles.CROSSOVER: self.crossover,
            StrategyRoles.MUTATION: self.mutation,
            StrategyRoles.TERMINATION: self.termination,
            StrategyRoles.NEIGHBORHOOD: self.neighborhood,
            StrategyRoles.PARENT_SELECTOR: self.parent_selector,
        }

    def to_json(self) -> dict[str, dict[str, Any]]:
        return {role: choice.to_json() for role, choice in self.by_role().items()}


# ---------------------------------------------------------------------------------------------------------------------
# Fabriques : une par nom ; chacune reçoit le contexte de construction et les paramètres du choix
# ---------------------------------------------------------------------------------------------------------------------

def uniform_gene_crossover(context: BuildContext) -> UniformGeneCrossover:
    return UniformGeneCrossover()


def aligned_uniform_crossover(context: BuildContext) -> AlignedUniformCrossover:
    return AlignedUniformCrossover(context.instance)


def greedy_coverage_crossover(
        context: BuildContext,
        candidate_count: int = OperatorDefaults.GREEDY_CANDIDATE_COUNT,
) -> GreedyCoverageCrossover:
    """``GreedyCoverageCrossover`` : le quart ajouté est tiré parmi les ``candidate_count`` meilleurs.

    Raises:
        InvalidOperatorParameterError: si ``candidate_count < 1``.
    """
    return GreedyCoverageCrossover(context.instance, candidate_count=candidate_count)


def temporal_cut_crossover(
        context: BuildContext,
        cut_count: int = OperatorDefaults.CUT_COUNT,
        junction: str = JunctionModes.FREE,
        align: bool = OperatorDefaults.TEMPORAL_ALIGN,
) -> TemporalCutCrossover:
    """``TemporalCutCrossover`` : une coupe (défaut), ou deux pour le croisement à deux points ; raccord libre
    (défaut) ou propre (``junction = "clean"``) ; employés appariés (défaut) ou non (``align = false``, témoin).

    Raises:
        InvalidOperatorParameterError: si ``cut_count`` n'est pas 1 ou 2, si ``junction`` est inconnu, ou si
            ``align`` n'est pas un booléen.
    """
    return TemporalCutCrossover(context.instance, cut_count=cut_count, junction=junction, align=align)


def guided_cut_crossover(
        context: BuildContext,
        candidate_count: int = OperatorDefaults.GUIDED_CUT_CANDIDATE_COUNT,
        align: bool = OperatorDefaults.TEMPORAL_ALIGN,
) -> GuidedCutCrossover:
    """``GuidedCutCrossover`` : croisement temporel dont la coupe de chaque enfant est tirée parmi les
    ``candidate_count`` meilleures selon le coût des parents ; employés appariés (défaut) ou non (``align = false``).

    Raises:
        InvalidOperatorParameterError: si ``candidate_count < 1``, ou si ``align`` n'est pas un booléen.
    """
    return GuidedCutCrossover(context.instance, candidate_count=candidate_count, align=align)


def one_point_crossover(context: BuildContext) -> OnePointBlockCrossover:
    """``OnePointBlockCrossover`` : croisement en un point classique sur la suite de blocs, sans appariement."""
    return OnePointBlockCrossover()


def linear_order_crossover(context: BuildContext) -> LinearOrderCrossover:
    """``LinearOrderCrossover`` : LOX transposé aux employés, appariés par l'algorithme hongrois."""
    return LinearOrderCrossover(context.instance)


def linear_interpolation_crossover(
        context: BuildContext,
        max_weight: float = OperatorDefaults.INTERPOLATION_MAX_WEIGHT,
) -> LinearInterpolationCrossover:
    """``LinearInterpolationCrossover`` : le poids du second parent est tiré dans ``[0, max_weight]``.

    Raises:
        InvalidOperatorParameterError: si ``max_weight`` n'est pas dans ``]0, 0,5]``.
    """
    return LinearInterpolationCrossover(context.instance, max_weight=max_weight)


def cut_break_crossover(
        context: BuildContext,
        break_count: int = OperatorDefaults.BREAK_COUNT,
) -> CutBreakCrossover:
    """``CutBreakCrossover`` (témoin de ``temporal_cut``) : ``break_count`` quarts cassés par enfant autour de la coupe.

    Raises:
        InvalidOperatorParameterError: si ``break_count < 1``.
    """
    return CutBreakCrossover(context.instance, break_count=break_count)


def consensus_crossover(
        context: BuildContext,
        target_variables: int = OperatorDefaults.CONSENSUS_TARGET_VARIABLES,
) -> ConsensusCrossover:
    """``ConsensusCrossover`` (d'après EDX) : enfants copiés des parents, recherche locale imposée dans une fenêtre du
    consensus d'au plus ``target_variables`` variables, qui doit en changer au moins une.

    Raises:
        InvalidOperatorParameterError: si ``target_variables < 1``.
    """
    return ConsensusCrossover(context.instance, target_variables=target_variables)


def mixed_components(role: str, entries: Sequence[Mapping[str, Any]],
                     context: BuildContext) -> tuple[list[Any], list[float]]:
    """Les stratégies du rôle ``role`` décrites par ``entries`` (objets ``{"name": ..., "parameters": {...},
    "weight": ...}``, ``parameters`` facultatif), créées par le catalogue avec le même contexte, et leurs poids.

    Raises:
        InvalidMixedCrossoverError: si un élément n'est pas un objet avec un nom et un poids, ou a une clé inconnue.
        les exceptions de ``StrategyCatalog.create`` pour chaque élément.
    """
    catalog = StrategyCatalog()
    components: list[Any] = []
    weights: list[float] = []
    for position, entry in enumerate(entries, start=CatalogDefaults.FIRST_MIXED_POSITION):
        is_valid = (
            isinstance(entry, Mapping)
            and StrategyKeys.NAME in entry
            and StrategyKeys.WEIGHT in entry
            and set(entry) <= set(StrategyKeys.MIXED_ALLOWED)
        )
        if not is_valid:
            raise InvalidMixedCrossoverError(CatalogMessages.INVALID_MIXED_ENTRY.format(
                position=position, role=role, entry=entry, name=StrategyKeys.NAME, weight=StrategyKeys.WEIGHT,
                parameters=StrategyKeys.PARAMETERS
            ))
        choice = StrategyChoice(name=entry[StrategyKeys.NAME], parameters=entry.get(StrategyKeys.PARAMETERS, {}))
        components.append(catalog.create(role, choice, context))
        weights.append(entry[StrategyKeys.WEIGHT])
    return components, weights


def mixed_crossover(context: BuildContext, crossovers: Sequence[Mapping[str, Any]]) -> MixedCrossover:
    """``MixedCrossover`` : chaque croisement de ``crossovers`` est un objet ``{"name": ..., "parameters": {...},
    "weight": ...}`` (``parameters`` facultatif), créé par le catalogue des croisements avec le même contexte.

    Exemple : ``[{"name": "temporal_cut", "weight": 0.75}, {"name": "consensus", "weight": 0.25}]``.

    Raises:
        InvalidMixedCrossoverError: si un croisement n'est pas un objet avec un nom et un poids, ou a une clé inconnue.
        les exceptions de ``StrategyCatalog.create`` pour chaque croisement, et ``InvalidOperatorParameterError`` si
        les poids ne sont pas strictement positifs (``MixedCrossover``).
    """
    components, weights = mixed_components(StrategyRoles.CROSSOVER, crossovers, context)
    return MixedCrossover(components, weights)


def mixed_mutation(context: BuildContext, mutations: Sequence[Mapping[str, Any]]) -> MixedMutation:
    """``MixedMutation`` (étape 10i) : chaque mutation de ``mutations`` est un objet ``{"name": ..., "parameters":
    {...}, "weight": ...}`` (``parameters`` facultatif), créé par le catalogue des mutations avec le même contexte.

    Exemple : ``[{"name": "shift_start", "weight": 1}, {"name": "activity", "weight": 1}]``.

    Raises:
        InvalidMixedCrossoverError: si une mutation n'est pas un objet avec un nom et un poids, ou a une clé inconnue.
        les exceptions de ``StrategyCatalog.create`` pour chaque mutation, et ``InvalidOperatorParameterError`` si
        les poids ne sont pas strictement positifs (``MixedMutation``).
    """
    components, weights = mixed_components(StrategyRoles.MUTATION, mutations, context)
    return MixedMutation(components, weights)


def random_genome_crossover(context: BuildContext) -> RandomGenomeCrossover:
    return RandomGenomeCrossover(context.instance)


def shift_start_mutation(context: BuildContext) -> ShiftStartMutation:
    return ShiftStartMutation(context.instance)


def block_boundary_mutation(context: BuildContext) -> BlockBoundaryMutation:
    return BlockBoundaryMutation()


def activity_mutation(context: BuildContext) -> ActivityMutation:
    return ActivityMutation(context.instance)


def random_genome_mutation(context: BuildContext) -> RandomGenomeMutation:
    return RandomGenomeMutation(context.instance)


def required_generations(context: BuildContext, name: str) -> int:
    """``context.generations``.

    Raises:
        MissingBuildContextError: s'il manque.
    """
    if context.generations is None:
        raise MissingBuildContextError(CatalogMessages.MISSING_CONTEXT.format(name=name, field="generations"))
    return context.generations


def generation_limit_termination(context: BuildContext) -> GenerationLimit:
    """``GenerationLimit`` avec le nombre de générations de l'assemblage : le critère de référence."""
    return GenerationLimit(required_generations(context, StrategyNames.GENERATION_LIMIT))


def effort_budget_termination(context: BuildContext, budget: float,
                              metric: str = EffortMetrics.DEFAULT) -> EffortBudget:
    """``EffortBudget(budget, metric)``, plafonné au nombre de générations de l'assemblage, et abonné au hub du
    contexte pour recevoir les événements du moteur.

    Raises:
        MissingBuildContextError: si le contexte n'a pas de hub ou pas de nombre de générations.
        InvalidTerminationParameterError: si ``budget`` ou ``metric`` est invalide.
    """
    if context.dispatcher is None:
        raise MissingBuildContextError(CatalogMessages.MISSING_CONTEXT.format(
            name=StrategyNames.EFFORT_BUDGET, field="dispatcher"
        ))
    criterion: EffortBudget = EffortBudget(
        budget, metric, maximum_generations=required_generations(context, StrategyNames.EFFORT_BUDGET)
    )
    context.dispatcher.subscribe(criterion)
    return criterion


def random_employees_neighborhood(context: BuildContext) -> RandomEmployeesNeighborhood:
    """``RandomEmployeesNeighborhood`` avec la taille de l'assemblage (``context.neighborhood_size``) : le voisinage
    de référence. La taille vient des réglages, pas des paramètres du choix, pour que les configurations existantes
    (``settings.neighborhood_size``) gardent leur sens.

    Raises:
        MissingBuildContextError: si le contexte n'a pas de taille de voisinage.
        InvalidNeighborhoodError: si la taille est négative.
    """
    if context.neighborhood_size is None:
        raise MissingBuildContextError(CatalogMessages.MISSING_CONTEXT.format(
            name=StrategyNames.RANDOM_EMPLOYEES, field="neighborhood_size"
        ))
    return RandomEmployeesNeighborhood(context.instance, size=context.neighborhood_size)


def time_window_neighborhood(
        context: BuildContext,
        target_variables: int = NeighborhoodDefaults.WINDOW_TARGET_VARIABLES,
        repair: str = RepairModes.EMPLOYEES,
        window_choice: str = WindowChoices.UNIFORM,
        repair_target_variables: int = NeighborhoodDefaults.REPAIR_TARGET_VARIABLES,
) -> TimeWindowNeighborhood:
    """``TimeWindowNeighborhood`` : fenêtre d'au plus ``target_variables`` variables libérées. La réparation par
    employés entiers libère ``context.neighborhood_size`` employés, comme le voisinage de référence. ``repair`` et
    ``window_choice`` choisissent les variantes guidées par la couverture (``RepairModes``, ``WindowChoices``) ;
    ``repair_target_variables`` est la cible des fenêtres de réparation (``NeighborhoodDefaults``).

    Raises:
        MissingBuildContextError: si le contexte n'a pas de taille de voisinage.
        InvalidNeighborhoodError: si ``target_variables`` est inférieur à 1, la taille négative, ou si ``repair`` ou
            ``window_choice`` est inconnu.
    """
    if context.neighborhood_size is None:
        raise MissingBuildContextError(CatalogMessages.MISSING_CONTEXT.format(
            name=StrategyNames.TIME_WINDOW, field="neighborhood_size"
        ))
    return TimeWindowNeighborhood(
        context.instance,
        target_variables=target_variables,
        repair_size=context.neighborhood_size,
        repair=repair,
        window_choice=window_choice,
        repair_target_variables=repair_target_variables,
    )


class AdaptiveOperatorNames:
    """Noms des voisinages des portefeuilles de ``adaptive`` (ils figurent dans les enregistrements)."""

    REPAIR_WINDOW: str = "repair_window_{target}"
    REPAIR_EMPLOYEES: str = "repair_employees_{count}"
    IMPROVE_WINDOW: str = "improve_window_{target}"


def adaptive_neighborhood(
        context: BuildContext,
        repair_targets: Sequence[int] = AdaptiveDefaults.REPAIR_TARGETS,
        repair_employee_counts: Sequence[int] = AdaptiveDefaults.REPAIR_EMPLOYEE_COUNTS,
        improve_targets: Sequence[int] = AdaptiveDefaults.IMPROVE_TARGETS,
        probability_floor: float = AdaptiveDefaults.PROBABILITY_FLOOR,
        reaction: float = AdaptiveDefaults.REACTION,
        reward_memory: float = AdaptiveDefaults.REWARD_MEMORY,
) -> AdaptiveNeighborhood:
    """``AdaptiveNeighborhood`` (ALNS, étape 10k), abonné au hub du contexte. Portefeuilles :
        - réparation : une fenêtre centrée sur une cellule découverte par cible de ``repair_targets``
          (``TimeWindowNeighborhood`` avec ``repair = "targeted_window"``), et des employés entiers tirés au hasard
          pour chaque nombre de ``repair_employee_counts`` (``RandomEmployeesNeighborhood``) ;
        - amélioration : une fenêtre par cible de ``improve_targets`` (``TimeWindowNeighborhood``).
    Les fenêtres se replient sur ``context.neighborhood_size`` employés entiers quand aucune fenêtre ne convient.

    Raises:
        MissingBuildContextError: si le contexte n'a pas de hub ou pas de taille de voisinage.
        InvalidAdaptiveParameterError: si un portefeuille est vide, ou si le plancher, la réaction ou la mémoire de la
            récompense est invalide.
        InvalidNeighborhoodError: si une cible ou un nombre d'employés est invalide.
    """
    for field_name, value in (("dispatcher", context.dispatcher), ("neighborhood_size", context.neighborhood_size)):
        if value is None:
            raise MissingBuildContextError(CatalogMessages.MISSING_CONTEXT.format(
                name=StrategyNames.ADAPTIVE, field=field_name
            ))
    repair_operators: dict[str, Neighborhood] = {}
    for target in repair_targets:
        repair_operators[AdaptiveOperatorNames.REPAIR_WINDOW.format(target=target)] = TimeWindowNeighborhood(
            context.instance, repair_size=context.neighborhood_size, repair=RepairModes.TARGETED_WINDOW,
            repair_target_variables=target,
        )
    for count in repair_employee_counts:
        repair_operators[AdaptiveOperatorNames.REPAIR_EMPLOYEES.format(count=count)] = RandomEmployeesNeighborhood(
            context.instance, size=count
        )
    improve_operators: dict[str, Neighborhood] = {
        AdaptiveOperatorNames.IMPROVE_WINDOW.format(target=target): TimeWindowNeighborhood(
            context.instance, target_variables=target, repair_size=context.neighborhood_size
        )
        for target in improve_targets
    }
    neighborhood = AdaptiveNeighborhood(context.instance, repair_operators, improve_operators,
                                        probability_floor=probability_floor, reaction=reaction,
                                        reward_memory=reward_memory)
    context.dispatcher.subscribe(neighborhood)
    return neighborhood


def required_tournament_size(context: BuildContext, name: str) -> int:
    """``context.tournament_size``.

    Raises:
        MissingBuildContextError: s'il manque.
    """
    if context.tournament_size is None:
        raise MissingBuildContextError(CatalogMessages.MISSING_CONTEXT.format(name=name, field="tournament_size"))
    return context.tournament_size


def tournament_parent_selector(context: BuildContext) -> TournamentSelector:
    """``TournamentSelector`` avec la taille de l'assemblage (``context.tournament_size``) : le sélecteur de
    référence. La taille vient des réglages, pour que les configurations existantes (``settings.tournament_size``)
    gardent leur sens.

    Raises:
        MissingBuildContextError: si le contexte n'a pas de taille de tournoi.
        InvalidSelectionParameterError: si la taille est inférieure à 1.
    """
    return TournamentSelector(required_tournament_size(context, StrategyNames.TOURNAMENT))


def distant_pairs_parent_selector(
        context: BuildContext,
        min_distance: float = PairingDefaults.MIN_DISTANCE,
        max_tries: int = PairingDefaults.MAX_TRIES,
        align: bool = PairingDefaults.ALIGN,
) -> DistantPairSelector:
    """``DistantPairSelector`` autour du tournoi de l'assemblage, sur les périodes de l'instance, abonné au hub du
    contexte pour publier ses totaux à chaque génération. ``align`` doit suivre celui du croisement.

    Raises:
        MissingBuildContextError: si le contexte n'a pas de hub ou pas de taille de tournoi.
        InvalidPairingParameterError: si ``min_distance``, ``max_tries`` ou ``align`` est invalide.
    """
    if context.dispatcher is None:
        raise MissingBuildContextError(CatalogMessages.MISSING_CONTEXT.format(
            name=StrategyNames.DISTANT_PAIRS, field="dispatcher"
        ))
    base = TournamentSelector(required_tournament_size(context, StrategyNames.DISTANT_PAIRS))
    selector: DistantPairSelector = DistantPairSelector(
        base, context.instance.period_count, min_distance=min_distance, max_tries=max_tries, align=align
    )
    context.dispatcher.subscribe(selector)
    return selector


def complementary_pairs_parent_selector(
        context: BuildContext,
        candidate_count: int = ComplementaryDefaults.CANDIDATE_COUNT,
) -> ComplementaryPairSelector:
    """``ComplementaryPairSelector`` autour du tournoi de l'assemblage, sur l'instance du contexte, abonné au hub du
    contexte pour publier ses totaux à chaque génération.

    Raises:
        MissingBuildContextError: si le contexte n'a pas de hub ou pas de taille de tournoi.
        InvalidComplementaryParameterError: si ``candidate_count`` est invalide.
    """
    if context.dispatcher is None:
        raise MissingBuildContextError(CatalogMessages.MISSING_CONTEXT.format(
            name=StrategyNames.COMPLEMENTARY_PAIRS, field="dispatcher"
        ))
    base = TournamentSelector(required_tournament_size(context, StrategyNames.COMPLEMENTARY_PAIRS))
    selector: ComplementaryPairSelector = ComplementaryPairSelector(
        base, context.instance, candidate_count=candidate_count
    )
    context.dispatcher.subscribe(selector)
    return selector


def age_layered_tournament_parent_selector(
        context: BuildContext,
        young_share: float = SelectionDefaults.YOUNG_SHARE,
        max_age: int = SelectionDefaults.YOUNG_MAX_AGE,
) -> AgeLayeredTournamentSelector:
    """``AgeLayeredTournamentSelector`` avec la taille de tournoi de l'assemblage. ``max_age`` doit suivre
    ``AssemblySettings.young_max_age`` (la même définition de la jeunesse pour la sélection des parents et des
    survivants).

    Raises:
        MissingBuildContextError: si le contexte n'a pas de taille de tournoi.
        InvalidSelectionParameterError: si ``young_share`` ou ``max_age`` est invalide.
    """
    return AgeLayeredTournamentSelector(
        required_tournament_size(context, StrategyNames.AGE_LAYERED_TOURNAMENT), young_share=young_share,
        max_age=max_age,
    )


CROSSOVER_FACTORIES: dict[str, Callable[..., Crossover]] = {
    StrategyNames.UNIFORM_GENE: uniform_gene_crossover,
    StrategyNames.ALIGNED_UNIFORM: aligned_uniform_crossover,
    StrategyNames.GREEDY_COVERAGE: greedy_coverage_crossover,
    StrategyNames.TEMPORAL_CUT: temporal_cut_crossover,
    StrategyNames.GUIDED_CUT: guided_cut_crossover,
    StrategyNames.ONE_POINT: one_point_crossover,
    StrategyNames.LINEAR_ORDER: linear_order_crossover,
    StrategyNames.LINEAR_INTERPOLATION: linear_interpolation_crossover,
    StrategyNames.CUT_BREAK: cut_break_crossover,
    StrategyNames.CONSENSUS: consensus_crossover,
    StrategyNames.MIXED: mixed_crossover,
    StrategyNames.RANDOM_GENOME: random_genome_crossover,
}
MUTATION_FACTORIES: dict[str, Callable[..., Mutation]] = {
    StrategyNames.SHIFT_START: shift_start_mutation,
    StrategyNames.BLOCK_BOUNDARY: block_boundary_mutation,
    StrategyNames.ACTIVITY: activity_mutation,
    StrategyNames.RANDOM_GENOME: random_genome_mutation,
    StrategyNames.MIXED: mixed_mutation,
}
TERMINATION_FACTORIES: dict[str, Callable[..., TerminationCriterion]] = {
    StrategyNames.GENERATION_LIMIT: generation_limit_termination,
    StrategyNames.EFFORT_BUDGET: effort_budget_termination,
}
NEIGHBORHOOD_FACTORIES: dict[str, Callable[..., Neighborhood]] = {
    StrategyNames.RANDOM_EMPLOYEES: random_employees_neighborhood,
    StrategyNames.TIME_WINDOW: time_window_neighborhood,
    StrategyNames.ADAPTIVE: adaptive_neighborhood,
}
PARENT_SELECTOR_FACTORIES: dict[str, Callable[..., ParentSelector]] = {
    StrategyNames.TOURNAMENT: tournament_parent_selector,
    StrategyNames.DISTANT_PAIRS: distant_pairs_parent_selector,
    StrategyNames.COMPLEMENTARY_PAIRS: complementary_pairs_parent_selector,
    StrategyNames.AGE_LAYERED_TOURNAMENT: age_layered_tournament_parent_selector,
}


class StrategyCatalog:
    """Un registre par rôle, rempli avec les stratégies disponibles.

    Chaque catalogue a ses propres registres : en créer un ne modifie aucun état global.
    """

    def __init__(self) -> None:
        factories_by_role = {
            StrategyRoles.CROSSOVER: CROSSOVER_FACTORIES,
            StrategyRoles.MUTATION: MUTATION_FACTORIES,
            StrategyRoles.TERMINATION: TERMINATION_FACTORIES,
            StrategyRoles.NEIGHBORHOOD: NEIGHBORHOOD_FACTORIES,
            StrategyRoles.PARENT_SELECTOR: PARENT_SELECTOR_FACTORIES,
        }
        self._registries: dict[str, OperatorRegistry] = {}
        for role, factories in factories_by_role.items():
            registry = OperatorRegistry(CatalogDefaults.REGISTRY_NAMES[role])
            for name, factory in factories.items():
                registry.register(name, factory)
            self._registries[role] = registry

    def roles(self) -> tuple[str, ...]:
        return StrategyRoles.ALL

    def names(self, role: str) -> tuple[str, ...]:
        """Les noms disponibles pour ``role``, triés.

        Raises:
            UnknownStrategyRoleError: si ``role`` est inconnu.
        """
        return self.registry(role).names()

    def registry(self, role: str) -> OperatorRegistry:
        """Le registre de ``role``.

        Raises:
            UnknownStrategyRoleError: si ``role`` est inconnu ; les rôles connus sont dans le message.
        """
        if role not in self._registries:
            raise UnknownStrategyRoleError(CatalogMessages.UNKNOWN_ROLE.format(role=role, known=", ".join(self.roles())))
        return self._registries[role]

    def check(self, role: str, choice: StrategyChoice) -> None:
        """Vérifie ``choice`` sans créer la stratégie (donc sans instance) : rôle et nom connus, paramètres qui
        conviennent à la fabrique.

        Raises:
            UnknownStrategyRoleError: si ``role`` est inconnu.
            UnknownOperatorError: si le nom est inconnu ; les noms connus sont dans le message.
            ReservedStrategyParameterError: si un paramètre porte le nom réservé au contexte.
            InvalidOperatorParametersError: si les paramètres ne conviennent pas à la fabrique.
        """
        registry = self.registry(role)
        if CatalogDefaults.CONTEXT_PARAMETER in choice.parameters:
            raise ReservedStrategyParameterError(CatalogMessages.RESERVED_PARAMETER.format(
                parameter=CatalogDefaults.CONTEXT_PARAMETER, name=choice.name, role=role
            ))
        # Le contexte n'est pas connu ici : seule sa présence compte pour vérifier la signature.
        registry.check_parameters(choice.name, **{CatalogDefaults.CONTEXT_PARAMETER: None}, **choice.parameters)

    def check_all(self, choices: StrategyChoices) -> None:
        """``check`` pour chaque rôle de ``choices``."""
        for role, choice in choices.by_role().items():
            self.check(role, choice)

    def create(self, role: str, choice: StrategyChoice, context: BuildContext) -> Any:
        """Nouvelle stratégie de ``role``, créée par la fabrique de ``choice.name`` avec ``context`` et les
        paramètres du choix.

        Raises:
            les mêmes exceptions que ``check``.
        """
        self.check(role, choice)
        return self.registry(role).create(choice.name, **{CatalogDefaults.CONTEXT_PARAMETER: context}, **choice.parameters)
