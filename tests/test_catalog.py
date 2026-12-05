"""Tests du catalogue des stratégies ``src/memetic/catalog.py`` (étape 10c).

Sans MiniZinc : noms stables des stratégies, création par le nom avec le contexte de construction, vérification des
paramètres sans création, choix par défaut (ceux de l'assemblage de référence), forme JSON des choix. Le rôle
``neighborhood`` (étape 10k) a sa propre classe de tests : ses stratégies ne sont pas des opérateurs génétiques.
"""

import random
import unittest
from dataclasses import replace

from src.config import ProjectPaths
from src.ga.chromosome import BlockEncoding
from src.ga.operators import (
    ActivityMutation,
    AlignedUniformCrossover,
    GreedyCoverageCrossover,
    TemporalCutCrossover,
    LinearInterpolationCrossover,
    GuidedCutCrossover,
    OnePointBlockCrossover,
    LinearOrderCrossover,
    CutBreakCrossover,
    ConsensusCrossover,
    MixedCrossover,
    MixedMutation,
    BlockBoundaryMutation,
    RandomGenomeCrossover,
    RandomGenomeMutation,
    ShiftStartMutation,
    UniformGeneCrossover,
)
from src.ga.registry import InvalidOperatorParametersError, UnknownOperatorError
from src.memetic.catalog import (
    BuildContext,
    CatalogDefaults,
    MissingBuildContextError,
    ReservedStrategyParameterError,
    StrategyCatalog,
    StrategyChoice,
    StrategyChoices,
    StrategyError,
    StrategyKeys,
    StrategyNames,
    StrategyRoles,
    UnknownStrategyRoleError,
)
from src.memetic.local_search import (
    InvalidNeighborhoodError,
    Neighborhood,
    NeighborhoodDefaults,
    RandomEmployeesNeighborhood,
    RepairModes,
    TimeWindowNeighborhood,
    WindowChoices,
)
from src.model.horaire import Horaire
from src.utils.io import load_instance

UNKNOWN_ROLE: str = "sélection_magique"
UNKNOWN_NAME: str = "croisement_inexistant"
UNEXPECTED_PARAMETER: str = "taux"
# bench_3 : 6 employés ; une taille entre 1 et 5 rend le tirage visible (ni personne, ni tout le monde).
NEIGHBORHOOD_INSTANCE: str = "bench_3.json"
NEIGHBORHOOD_SIZE: int = 2
NEGATIVE_NEIGHBORHOOD_SIZE: int = -1
SELECTION_SEED: int = 5
# Horaire faisable de bench_3 (meilleur horaire de la graine 0 de bench3_base_budget, 2026-11-29) : aucun employé
# n'est libéré d'office pour réparation, seul le tirage compte.
FEASIBLE_BENCH_3: dict[str, list] = {
    "debut": [1, 6, 5, 1, 13, 13],
    "pause1": [7, 20, 17, 8, 24, 19],
    "diner": [20, 26, 25, 17, 36, 32],
    "pause2": [30, 37, 36, 29, 44, 40],
    "fin": [36, 41, 40, 36, 48, 48],
    "activites": [[1, 3, 3, 3], [2, 1, 3, 2], [1, 2, 1, 2], [3, 2, 2, 2], [3, 2, 1, 1], [2, 3, 1, 1]],
}
EXPECTED_CLASSES: dict[str, dict[str, type]] = {
    StrategyRoles.CROSSOVER: {
        StrategyNames.UNIFORM_GENE: UniformGeneCrossover,
        StrategyNames.ALIGNED_UNIFORM: AlignedUniformCrossover,
        StrategyNames.GREEDY_COVERAGE: GreedyCoverageCrossover,
        StrategyNames.TEMPORAL_CUT: TemporalCutCrossover,
        StrategyNames.LINEAR_INTERPOLATION: LinearInterpolationCrossover,
        StrategyNames.LINEAR_ORDER: LinearOrderCrossover,
        StrategyNames.GUIDED_CUT: GuidedCutCrossover,
        StrategyNames.ONE_POINT: OnePointBlockCrossover,
        StrategyNames.CUT_BREAK: CutBreakCrossover,
        StrategyNames.CONSENSUS: ConsensusCrossover,
        StrategyNames.RANDOM_GENOME: RandomGenomeCrossover,
    },
    StrategyRoles.MUTATION: {
        StrategyNames.SHIFT_START: ShiftStartMutation,
        StrategyNames.BLOCK_BOUNDARY: BlockBoundaryMutation,
        StrategyNames.ACTIVITY: ActivityMutation,
        StrategyNames.RANDOM_GENOME: RandomGenomeMutation,
    },
}


# Stratégies sans valeur par défaut pour un de leurs paramètres (étape 10i, test écrit par Claude) : elles sont
# créées avec ces paramètres.
EXPECTED_WITH_PARAMETERS: dict[str, dict[str, tuple[type, dict]]] = {
    StrategyRoles.CROSSOVER: {
        StrategyNames.MIXED: (MixedCrossover, {"crossovers": [
            {"name": StrategyNames.TEMPORAL_CUT, "weight": 3.0},
            {"name": StrategyNames.CONSENSUS, "weight": 1.0},
        ]}),
    },
    StrategyRoles.MUTATION: {
        StrategyNames.MIXED: (MixedMutation, {"mutations": [
            {"name": StrategyNames.SHIFT_START, "weight": 1.0},
            {"name": StrategyNames.ACTIVITY, "weight": 1.0},
        ]}),
    },
}


class TestCatalogNames(unittest.TestCase):

    def test_givenCatalog_whenListingNames_thenEachRoleHasItsSortedStableNames(self) -> None:
        catalog = StrategyCatalog()
        for role, classes in EXPECTED_CLASSES.items():
            with self.subTest(role=role):
                names = set(classes) | set(EXPECTED_WITH_PARAMETERS.get(role, {}))
                self.assertEqual(catalog.names(role), tuple(sorted(names)))

    def test_givenCatalog_whenListingRoles_thenAllRolesInOrder(self) -> None:
        self.assertEqual(StrategyCatalog().roles(), StrategyRoles.ALL)

    def test_givenUnknownRole_whenListingNames_thenRaisesNamingTheRoleAndTheKnownRoles(self) -> None:
        with self.assertRaises(UnknownStrategyRoleError) as context:
            StrategyCatalog().names(UNKNOWN_ROLE)
        for text in (UNKNOWN_ROLE, StrategyRoles.CROSSOVER, StrategyRoles.MUTATION):
            self.assertIn(text, str(context.exception))

    def test_givenStrategyErrors_whenCheckingHierarchy_thenEveryErrorIsAStrategyError(self) -> None:
        for error in (UnknownStrategyRoleError, ReservedStrategyParameterError):
            with self.subTest(error=error.__name__):
                self.assertTrue(issubclass(error, StrategyError))


class TestCatalogCreate(unittest.TestCase):

    def setUp(self) -> None:
        self.instance = load_instance(ProjectPaths.DATA_DIR / "bench_1.json")
        self.encoding = BlockEncoding()
        self.context = BuildContext(instance=self.instance, encoding=self.encoding)
        self.catalog = StrategyCatalog()

    def test_givenEachName_whenCreate_thenOperatorOfTheExpectedClassCompatibleWithTheEncoding(self) -> None:
        for role, classes in EXPECTED_CLASSES.items():
            for name, expected_class in classes.items():
                with self.subTest(role=role, name=name):
                    operator = self.catalog.create(role, StrategyChoice(name), self.context)
                    self.assertIsInstance(operator, expected_class)
                    self.assertTrue(operator.is_compatible_with(self.encoding))

    def test_givenStrategyWithRequiredParameters_whenCreate_thenItHasTheExpectedClass(self) -> None:
        for role, strategies in EXPECTED_WITH_PARAMETERS.items():
            for name, (expected_class, parameters) in strategies.items():
                with self.subTest(role=role, name=name):
                    operator = self.catalog.create(role, StrategyChoice(name, parameters), self.context)
                    self.assertIsInstance(operator, expected_class)
                    self.assertTrue(operator.is_compatible_with(self.encoding))

    def test_givenMutationNeedingTheInstance_whenCreate_thenItReceivesTheContextInstance(self) -> None:
        for name in (StrategyNames.SHIFT_START, StrategyNames.ACTIVITY):
            with self.subTest(name=name):
                mutation = self.catalog.create(StrategyRoles.MUTATION, StrategyChoice(name), self.context)
                self.assertIs(mutation.instance, self.instance)

    def test_givenRandomGenomeWitness_whenCreateForEachRole_thenItReceivesTheContextInstance(self) -> None:
        for role in (StrategyRoles.CROSSOVER, StrategyRoles.MUTATION):
            with self.subTest(role=role):
                operator = self.catalog.create(role, StrategyChoice(StrategyNames.RANDOM_GENOME), self.context)
                self.assertIs(operator.instance, self.instance)

    def test_givenSameChoice_whenCreateTwice_thenTwoDistinctOperators(self) -> None:
        choice = StrategyChoice(StrategyNames.SHIFT_START)
        first = self.catalog.create(StrategyRoles.MUTATION, choice, self.context)
        second = self.catalog.create(StrategyRoles.MUTATION, choice, self.context)
        self.assertIsNot(first, second)

    def test_givenUnknownName_whenCreate_thenRaisesUnknownOperatorErrorListingKnownNames(self) -> None:
        with self.assertRaises(UnknownOperatorError) as context:
            self.catalog.create(StrategyRoles.CROSSOVER, StrategyChoice(UNKNOWN_NAME), self.context)
        self.assertIn(UNKNOWN_NAME, str(context.exception))
        self.assertIn(StrategyNames.UNIFORM_GENE, str(context.exception))

    def test_givenUnexpectedParameter_whenCreate_thenRaisesInvalidOperatorParametersError(self) -> None:
        choice = StrategyChoice(StrategyNames.UNIFORM_GENE, {UNEXPECTED_PARAMETER: 0.5})
        with self.assertRaises(InvalidOperatorParametersError) as context:
            self.catalog.create(StrategyRoles.CROSSOVER, choice, self.context)
        self.assertIn(UNEXPECTED_PARAMETER, str(context.exception))

    def test_givenUnknownRole_whenCreate_thenRaisesUnknownStrategyRoleError(self) -> None:
        with self.assertRaises(UnknownStrategyRoleError):
            self.catalog.create(UNKNOWN_ROLE, StrategyChoice(StrategyNames.UNIFORM_GENE), self.context)


class TestCatalogCheck(unittest.TestCase):
    """``check`` valide un choix sans instance : c'est ce que fait ``run_experiment`` avant toute exécution."""

    def setUp(self) -> None:
        self.catalog = StrategyCatalog()

    def test_givenEveryKnownName_whenCheck_thenPasses(self) -> None:
        for role, classes in EXPECTED_CLASSES.items():
            for name in classes:
                with self.subTest(role=role, name=name):
                    self.catalog.check(role, StrategyChoice(name))

    def test_givenDefaultChoices_whenCheckAll_thenPasses(self) -> None:
        self.catalog.check_all(StrategyChoices())

    def test_givenUnknownName_whenCheck_thenRaisesUnknownOperatorError(self) -> None:
        with self.assertRaises(UnknownOperatorError):
            self.catalog.check(StrategyRoles.MUTATION, StrategyChoice(UNKNOWN_NAME))

    def test_givenUnexpectedParameter_whenCheck_thenRaisesNamingTheParameter(self) -> None:
        choice = StrategyChoice(StrategyNames.ACTIVITY, {UNEXPECTED_PARAMETER: 1})
        with self.assertRaises(InvalidOperatorParametersError) as context:
            self.catalog.check(StrategyRoles.MUTATION, choice)
        self.assertIn(UNEXPECTED_PARAMETER, str(context.exception))

    def test_givenReservedContextParameter_whenCheck_thenRaisesNamingTheParameter(self) -> None:
        choice = StrategyChoice(StrategyNames.ACTIVITY, {CatalogDefaults.CONTEXT_PARAMETER: 1})
        with self.assertRaises(ReservedStrategyParameterError) as context:
            self.catalog.check(StrategyRoles.MUTATION, choice)
        self.assertIn(CatalogDefaults.CONTEXT_PARAMETER, str(context.exception))
        self.assertIn(StrategyNames.ACTIVITY, str(context.exception))

    def test_givenUnknownRole_whenCheck_thenRaisesUnknownStrategyRoleError(self) -> None:
        with self.assertRaises(UnknownStrategyRoleError):
            self.catalog.check(UNKNOWN_ROLE, StrategyChoice(StrategyNames.UNIFORM_GENE))


class TestStrategyChoices(unittest.TestCase):

    def test_givenNoArgument_whenBuildingChoices_thenReferenceAssemblyStrategies(self) -> None:
        choices = StrategyChoices()
        self.assertEqual(choices.crossover, StrategyChoice(StrategyNames.UNIFORM_GENE))
        self.assertEqual(choices.mutation, StrategyChoice(StrategyNames.SHIFT_START))
        self.assertEqual(CatalogDefaults.CROSSOVER, StrategyNames.UNIFORM_GENE)
        self.assertEqual(CatalogDefaults.MUTATION, StrategyNames.SHIFT_START)

    def test_givenChoices_whenByRole_thenOneChoicePerRoleInRoleOrder(self) -> None:
        choices = StrategyChoices(mutation=StrategyChoice(StrategyNames.ACTIVITY))
        self.assertEqual(tuple(choices.by_role()), StrategyRoles.ALL)
        self.assertEqual(choices.by_role()[StrategyRoles.MUTATION], StrategyChoice(StrategyNames.ACTIVITY))

    def test_givenChoice_whenNoParameters_thenEmptyParameters(self) -> None:
        self.assertEqual(dict(StrategyChoice(StrategyNames.ACTIVITY).parameters), {})

    def test_givenNoArgument_whenBuildingChoices_thenReferenceNeighborhood(self) -> None:
        self.assertEqual(StrategyChoices().neighborhood, StrategyChoice(StrategyNames.RANDOM_EMPLOYEES))
        self.assertEqual(CatalogDefaults.NEIGHBORHOOD, StrategyNames.RANDOM_EMPLOYEES)

    def test_givenChoices_whenToJson_thenNameAndParametersPerRole(self) -> None:
        choices = StrategyChoices(mutation=StrategyChoice(StrategyNames.ACTIVITY))
        self.assertEqual(choices.to_json(), {
            StrategyRoles.CROSSOVER: {StrategyKeys.NAME: StrategyNames.UNIFORM_GENE, StrategyKeys.PARAMETERS: {}},
            StrategyRoles.MUTATION: {StrategyKeys.NAME: StrategyNames.ACTIVITY, StrategyKeys.PARAMETERS: {}},
            StrategyRoles.TERMINATION: {StrategyKeys.NAME: StrategyNames.GENERATION_LIMIT, StrategyKeys.PARAMETERS: {}},
            StrategyRoles.NEIGHBORHOOD: {StrategyKeys.NAME: StrategyNames.RANDOM_EMPLOYEES, StrategyKeys.PARAMETERS: {}},
            StrategyRoles.PARENT_SELECTOR: {StrategyKeys.NAME: StrategyNames.TOURNAMENT, StrategyKeys.PARAMETERS: {}},
        })


class TestNeighborhoodCatalog(unittest.TestCase):
    """Rôle ``neighborhood`` (étape 10k) : noms, taille venue du contexte, erreurs."""

    def setUp(self) -> None:
        self.instance = load_instance(ProjectPaths.DATA_DIR / NEIGHBORHOOD_INSTANCE)
        self.context = BuildContext(self.instance, BlockEncoding(), neighborhood_size=NEIGHBORHOOD_SIZE)
        self.catalog = StrategyCatalog()
        self.choice = StrategyChoice(StrategyNames.RANDOM_EMPLOYEES)

    def test_givenCatalog_whenListingRoles_thenNeighborhoodIsARole(self) -> None:
        self.assertIn(StrategyRoles.NEIGHBORHOOD, self.catalog.roles())

    def test_givenCatalog_whenListingNames_thenRandomEmployeesTimeWindowAndAdaptive(self) -> None:
        self.assertEqual(set(self.catalog.names(StrategyRoles.NEIGHBORHOOD)),
                         {StrategyNames.RANDOM_EMPLOYEES, StrategyNames.TIME_WINDOW, StrategyNames.ADAPTIVE})

    def test_givenRandomEmployees_whenCreate_thenNeighborhoodWithContextInstanceAndSize(self) -> None:
        neighborhood = self.catalog.create(StrategyRoles.NEIGHBORHOOD, self.choice, self.context)
        self.assertIsInstance(neighborhood, RandomEmployeesNeighborhood)
        self.assertIsInstance(neighborhood, Neighborhood)
        self.assertIs(neighborhood.instance, self.instance)
        self.assertEqual(neighborhood.size, NEIGHBORHOOD_SIZE)

    def test_givenSameRng_whenSelecting_thenSameEmployeesAsTheClassBuiltDirectly(self) -> None:
        horaire = Horaire.from_model_variables(FEASIBLE_BENCH_3)
        from_catalog = self.catalog.create(StrategyRoles.NEIGHBORHOOD, self.choice, self.context)
        direct = RandomEmployeesNeighborhood(self.instance, size=NEIGHBORHOOD_SIZE)
        selected = from_catalog.select(horaire, random.Random(SELECTION_SEED))
        self.assertEqual(selected, direct.select(horaire, random.Random(SELECTION_SEED)))
        self.assertEqual(len(selected.employees), NEIGHBORHOOD_SIZE)

    def test_givenZeroSize_whenCreate_thenAcceptedAsInTheClass(self) -> None:
        neighborhood = self.catalog.create(StrategyRoles.NEIGHBORHOOD, self.choice, replace(self.context, neighborhood_size=0))
        self.assertEqual(neighborhood.size, 0)

    def test_givenSameChoice_whenCreateTwice_thenTwoDistinctNeighborhoods(self) -> None:
        first = self.catalog.create(StrategyRoles.NEIGHBORHOOD, self.choice, self.context)
        second = self.catalog.create(StrategyRoles.NEIGHBORHOOD, self.choice, self.context)
        self.assertIsNot(first, second)

    def test_givenNoSizeInContext_whenCreate_thenMissingContextNamesTheField(self) -> None:
        with self.assertRaises(MissingBuildContextError) as raised:
            self.catalog.create(StrategyRoles.NEIGHBORHOOD, self.choice, replace(self.context, neighborhood_size=None))
        self.assertIn("neighborhood_size", str(raised.exception))
        self.assertIn(StrategyNames.RANDOM_EMPLOYEES, str(raised.exception))

    def test_givenNegativeSize_whenCreate_thenInvalidNeighborhoodErrorNamesTheValue(self) -> None:
        context = replace(self.context, neighborhood_size=NEGATIVE_NEIGHBORHOOD_SIZE)
        with self.assertRaises(InvalidNeighborhoodError) as raised:
            self.catalog.create(StrategyRoles.NEIGHBORHOOD, self.choice, context)
        self.assertIn(str(NEGATIVE_NEIGHBORHOOD_SIZE), str(raised.exception))

    def test_givenSizeAsChoiceParameter_whenCheck_thenRejectedNamingTheParameter(self) -> None:
        # La taille vient des réglages (settings.neighborhood_size), pas des paramètres du choix.
        choice = StrategyChoice(StrategyNames.RANDOM_EMPLOYEES, {"size": NEIGHBORHOOD_SIZE})
        with self.assertRaises(InvalidOperatorParametersError) as raised:
            self.catalog.check(StrategyRoles.NEIGHBORHOOD, choice)
        self.assertIn("size", str(raised.exception))

    def test_givenUnknownName_whenCheck_thenRaisesListingKnownNeighborhoods(self) -> None:
        with self.assertRaises(UnknownOperatorError) as raised:
            self.catalog.check(StrategyRoles.NEIGHBORHOOD, StrategyChoice(UNKNOWN_NAME))
        self.assertIn(UNKNOWN_NAME, str(raised.exception))
        self.assertIn(StrategyNames.RANDOM_EMPLOYEES, str(raised.exception))

    def test_givenReservedContextParameter_whenCheck_thenRejected(self) -> None:
        choice = StrategyChoice(StrategyNames.RANDOM_EMPLOYEES, {CatalogDefaults.CONTEXT_PARAMETER: 1})
        with self.assertRaises(ReservedStrategyParameterError):
            self.catalog.check(StrategyRoles.NEIGHBORHOOD, choice)


class TestTimeWindowCatalog(unittest.TestCase):
    """Voisinage ``time_window`` (étape 10k ; tests écrits par Claude) : cible en paramètre, repli de la taille du
    contexte."""

    def setUp(self) -> None:
        self.instance = load_instance(ProjectPaths.DATA_DIR / NEIGHBORHOOD_INSTANCE)
        self.context = BuildContext(self.instance, BlockEncoding(), neighborhood_size=NEIGHBORHOOD_SIZE)
        self.catalog = StrategyCatalog()

    def test_givenNoParameter_whenCreate_thenDefaultTargetAndRepairSizeFromContext(self) -> None:
        neighborhood = self.catalog.create(StrategyRoles.NEIGHBORHOOD, StrategyChoice(StrategyNames.TIME_WINDOW),
                                           self.context)
        self.assertIsInstance(neighborhood, TimeWindowNeighborhood)
        self.assertIs(neighborhood.instance, self.instance)
        self.assertEqual(neighborhood.target_variables, NeighborhoodDefaults.WINDOW_TARGET_VARIABLES)
        self.assertEqual(neighborhood.repair.size, NEIGHBORHOOD_SIZE)

    def test_givenTargetParameter_whenCreate_thenTargetIsUsed(self) -> None:
        choice = StrategyChoice(StrategyNames.TIME_WINDOW, {"target_variables": 16})
        neighborhood = self.catalog.create(StrategyRoles.NEIGHBORHOOD, choice, self.context)
        self.assertEqual(neighborhood.target_variables, 16)

    def test_givenSameRng_whenSelecting_thenSameReleaseAsTheClassBuiltDirectly(self) -> None:
        horaire = Horaire.from_model_variables(FEASIBLE_BENCH_3)
        from_catalog = self.catalog.create(StrategyRoles.NEIGHBORHOOD, StrategyChoice(StrategyNames.TIME_WINDOW),
                                           self.context)
        direct = TimeWindowNeighborhood(self.instance, repair_size=NEIGHBORHOOD_SIZE)
        self.assertEqual(from_catalog.select(horaire, random.Random(SELECTION_SEED)),
                         direct.select(horaire, random.Random(SELECTION_SEED)))

    def test_givenInvalidTarget_whenCreate_thenInvalidNeighborhoodErrorNamesTheValue(self) -> None:
        choice = StrategyChoice(StrategyNames.TIME_WINDOW, {"target_variables": 0})
        with self.assertRaises(InvalidNeighborhoodError) as raised:
            self.catalog.create(StrategyRoles.NEIGHBORHOOD, choice, self.context)
        self.assertIn("0", str(raised.exception))

    def test_givenNoSizeInContext_whenCreate_thenMissingContextNamesTheField(self) -> None:
        with self.assertRaises(MissingBuildContextError) as raised:
            self.catalog.create(StrategyRoles.NEIGHBORHOOD, StrategyChoice(StrategyNames.TIME_WINDOW),
                                replace(self.context, neighborhood_size=None))
        self.assertIn("neighborhood_size", str(raised.exception))
        self.assertIn(StrategyNames.TIME_WINDOW, str(raised.exception))

    def test_givenGuidedModes_whenCreate_thenModesArePassed(self) -> None:
        # Étape 10k, stratégie hybride, étape 1.
        choice = StrategyChoice(StrategyNames.TIME_WINDOW, {"repair": RepairModes.TARGETED_WINDOW,
                                                             "window_choice": WindowChoices.COST_WEIGHTED})
        neighborhood = self.catalog.create(StrategyRoles.NEIGHBORHOOD, choice, self.context)
        self.assertEqual(neighborhood.repair_mode, RepairModes.TARGETED_WINDOW)
        self.assertEqual(neighborhood.window_choice, WindowChoices.COST_WEIGHTED)

    def test_givenRepairTarget_whenCreate_thenRepairTargetIsUsed(self) -> None:
        choice = StrategyChoice(StrategyNames.TIME_WINDOW, {"repair": RepairModes.TARGETED_WINDOW,
                                                             "repair_target_variables": 12})
        neighborhood = self.catalog.create(StrategyRoles.NEIGHBORHOOD, choice, self.context)
        self.assertEqual(neighborhood.repair_target_variables, 12)
        self.assertEqual(neighborhood.target_variables, NeighborhoodDefaults.WINDOW_TARGET_VARIABLES)

    def test_givenNoMode_whenCreate_thenOriginalModes(self) -> None:
        neighborhood = self.catalog.create(StrategyRoles.NEIGHBORHOOD, StrategyChoice(StrategyNames.TIME_WINDOW),
                                           self.context)
        self.assertEqual(neighborhood.repair_mode, RepairModes.EMPLOYEES)
        self.assertEqual(neighborhood.window_choice, WindowChoices.UNIFORM)

    def test_givenUnknownMode_whenCreate_thenInvalidNeighborhoodErrorNamesTheValue(self) -> None:
        choice = StrategyChoice(StrategyNames.TIME_WINDOW, {"repair": "magique"})
        with self.assertRaises(InvalidNeighborhoodError) as raised:
            self.catalog.create(StrategyRoles.NEIGHBORHOOD, choice, self.context)
        self.assertIn("magique", str(raised.exception))

    def test_givenUnknownParameter_whenCheck_thenRejectedNamingTheParameter(self) -> None:
        choice = StrategyChoice(StrategyNames.TIME_WINDOW, {"width": 8})
        with self.assertRaises(InvalidOperatorParametersError) as raised:
            self.catalog.check(StrategyRoles.NEIGHBORHOOD, choice)
        self.assertIn("width", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
