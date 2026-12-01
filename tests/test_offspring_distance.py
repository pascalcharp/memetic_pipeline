"""Tests de ``OffspringDistanceCollector`` (src/observability/collectors.py) — étape 10i.

Tests écrits par Claude. Sans MiniZinc : événements construits à la main, horaires dérivés de l'horaire faisable de
bench_3 des tests du catalogue.
"""

import unittest
from datetime import timedelta

from src.ga.chromosome import BlockEncoding
from src.ga.individual import Individu
from src.memetic.local_search import LocalSearchResult, Release
from src.memetic.solver import SolveOutcome, SolverStatistics
from src.model.distance import schedule_distance
from src.model.evaluation import CostBreakdown
from src.model.horaire import Horaire
from src.observability.collectors import (
    CollectorDefaults,
    InvalidCollectorParameterError,
    OffspringDistanceCollector,
    OffspringDistanceFields,
    RecordFields,
    RecordNames,
    Scopes,
)
from src.observability.events import (
    GenerationEnded,
    IndividualCreated,
    LocalSearchDone,
    OffspringCreated,
    Origins,
    RunEnded,
    RunStarted,
)
from tests.test_catalog import FEASIBLE_BENCH_3
from tests.test_distance import with_start

PERIODS: int = 48
SEED: int = 1
PLACES: int = 9
CROSSOVER_NAME: str = "UniformGeneCrossover"
MUTATION_NAME: str = "ShiftStartMutation"

FEASIBLE: CostBreakdown = CostBreakdown(under_coverage_cost=5, over_coverage_cost=2, quasi_hard_cells=0,
                                        coverage_violations=0, structural_violations=0, penalty_cost=0)
INFEASIBLE: CostBreakdown = CostBreakdown(under_coverage_cost=5, over_coverage_cost=2, quasi_hard_cells=0,
                                          coverage_violations=1, structural_violations=0, penalty_cost=1_000_000)


def offspring(origin: Origins, operator: str, parents: tuple[Horaire, ...], child: Horaire,
              cost_before: CostBreakdown = INFEASIBLE) -> OffspringCreated:
    return OffspringCreated(generation=1, origin=origin.value, operator=operator, parents=parents, child=child,
                            cost_before=cost_before)


def search(origin: Origins, operator: str | None, after: Horaire, cost_before: CostBreakdown = INFEASIBLE,
           cost_after: CostBreakdown = FEASIBLE) -> LocalSearchDone:
    result = LocalSearchResult(horaire=after, outcome=SolveOutcome.FEASIBLE, release=Release(),
                               statistics=SolverStatistics(deterministic_time=0.1, solve_time=timedelta(0)))
    return LocalSearchDone(generation=1, origin=origin.value, operator=operator, cost_before=cost_before,
                           cost_after=cost_after, result=result)


class OffspringFixture:
    """Horaires, individus et événements communs aux classes de tests (pas de tests ici)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.parent_a = Horaire.from_model_variables(FEASIBLE_BENCH_3)
        cls.parent_b = Horaire.from_model_variables(with_start(FEASIBLE_BENCH_3, employee=2, shift=3))
        cls.mutant = Horaire.from_model_variables(with_start(FEASIBLE_BENCH_3, employee=4, shift=-2))
        cls.a_to_b = schedule_distance(cls.parent_a, cls.parent_b, PERIODS).normalized
        cls.a_to_mutant = schedule_distance(cls.parent_a, cls.mutant, PERIODS).normalized
        cls.encoding = BlockEncoding()
        cls.best = cls.individual(cls.parent_a)

    @classmethod
    def individual(cls, horaire: Horaire) -> Individu:
        """Un individu neuf (un objet distinct à chaque appel) dont l'horaire est ``horaire``."""
        return Individu.from_genome(cls.encoding.encode(horaire), cls.encoding).with_cost(FEASIBLE)

    @staticmethod
    def created(origin: Origins, operator: str, individual: Individu) -> IndividualCreated:
        return IndividualCreated(generation=1, origin=origin.value, operator=operator, individual=individual)

    def records(self, events: list | None = None) -> list[dict]:
        collector = OffspringDistanceCollector(PERIODS)
        records: list[dict] = []
        for event in events or self.events():
            records.extend(collector.on_event(event))
        return records

    def events(self) -> list:
        return []


class TestOffspringDistanceCollector(OffspringFixture, unittest.TestCase):
    """Distances, classes et remise à zéro."""

    def events(self) -> list:
        return [
            RunStarted(master_seed=SEED, population_size=1, crossover_count=1, mutation_count=1),
            # Recherche de l'initialisation : pas d'enfant en attente, ignorée.
            search(Origins.INITIALIZATION, None, self.parent_a),
            # Enfant de croisement identique au parent A ; la recherche locale le laisse tel quel.
            offspring(Origins.CROSSOVER, CROSSOVER_NAME, (self.parent_a, self.parent_b), self.parent_a, FEASIBLE),
            search(Origins.CROSSOVER, CROSSOVER_NAME, self.parent_a, cost_before=FEASIBLE, cost_after=FEASIBLE),
            # Mutant du parent A, ramené sur A par la recherche locale.
            offspring(Origins.MUTATION, MUTATION_NAME, (self.parent_a,), self.mutant),
            search(Origins.MUTATION, MUTATION_NAME, self.parent_a),
            RunEnded(generations=1, best=self.best),
        ]

    def by_origin(self) -> dict[str, dict]:
        return {record[OffspringDistanceFields.ORIGIN]: record for record in self.records()}

    def test_no_record_before_the_end_of_the_run(self) -> None:
        collector = OffspringDistanceCollector(PERIODS)
        for event in self.events()[:-1]:
            with self.subTest(event=type(event).__name__):
                self.assertEqual(collector.on_event(event), [])

    def test_one_cumulative_record_per_group_and_searches_without_offspring_are_ignored(self) -> None:
        records = self.records()
        self.assertEqual(len(records), 2)
        for record in records:
            self.assertEqual(record["event"], RecordNames.OFFSPRING_DISTANCES)
            self.assertEqual(record[RecordFields.SCOPE], Scopes.CUMULATIVE)
            self.assertEqual(record[RecordFields.GENERATION], 1)
            self.assertEqual(record[OffspringDistanceFields.COUNT], 1)
        self.assertNotIn(Origins.INITIALIZATION.value, self.by_origin())

    def test_crossover_child_distances_to_its_nearest_and_farthest_parent(self) -> None:
        record = self.by_origin()[Origins.CROSSOVER.value]
        self.assertEqual(record[OffspringDistanceFields.OPERATOR], CROSSOVER_NAME)
        self.assertEqual(record[OffspringDistanceFields.NEAREST_BEFORE_SUM], 0.0)
        self.assertAlmostEqual(record[OffspringDistanceFields.FARTHEST_BEFORE_SUM], self.a_to_b, places=PLACES)
        self.assertAlmostEqual(record[OffspringDistanceFields.FARTHEST_AFTER_SUM], self.a_to_b, places=PLACES)
        self.assertEqual(record[OffspringDistanceFields.SEARCH_MOVE_SUM], 0.0)
        self.assertEqual(record[OffspringDistanceFields.NEAREST_BIN], 0.0)
        self.assertEqual((record[OffspringDistanceFields.FEASIBLE_BEFORE], record[OffspringDistanceFields.FEASIBLE_AFTER],
                          record[OffspringDistanceFields.IMPROVED]), (1, 1, 0))

    def test_mutant_has_one_parent_and_the_search_move_is_measured(self) -> None:
        record = self.by_origin()[Origins.MUTATION.value]
        self.assertAlmostEqual(record[OffspringDistanceFields.NEAREST_BEFORE_SUM], self.a_to_mutant, places=PLACES)
        self.assertAlmostEqual(record[OffspringDistanceFields.FARTHEST_BEFORE_SUM], self.a_to_mutant, places=PLACES)
        self.assertEqual(record[OffspringDistanceFields.NEAREST_AFTER_SUM], 0.0)
        self.assertAlmostEqual(record[OffspringDistanceFields.SEARCH_MOVE_SUM], self.a_to_mutant, places=PLACES)
        self.assertEqual((record[OffspringDistanceFields.FEASIBLE_BEFORE], record[OffspringDistanceFields.FEASIBLE_AFTER],
                          record[OffspringDistanceFields.IMPROVED]), (0, 1, 1))
        self.assertEqual(record[OffspringDistanceFields.NEAREST_BIN],
                         OffspringDistanceCollector(PERIODS).bin_of(self.a_to_mutant))

    def test_children_of_different_distance_classes_are_separate_groups(self) -> None:
        events = self.events()
        far_child = Horaire.from_model_variables(with_start(with_start(FEASIBLE_BENCH_3, 0, 4), 3, 5))
        extra = [offspring(Origins.MUTATION, MUTATION_NAME, (self.parent_a,), far_child),
                 search(Origins.MUTATION, MUTATION_NAME, far_child)]
        records = self.records(events[:-1] + extra + events[-1:])
        mutation_bins = sorted(record[OffspringDistanceFields.NEAREST_BIN] for record in records
                               if record[OffspringDistanceFields.ORIGIN] == Origins.MUTATION.value)
        self.assertEqual(len(mutation_bins), 2)
        self.assertLess(mutation_bins[0], mutation_bins[1])

    def test_run_started_clears_previous_groups_and_pending_offspring(self) -> None:
        collector = OffspringDistanceCollector(PERIODS)
        for event in self.events()[:-1]:
            collector.on_event(event)
        collector.on_event(offspring(Origins.MUTATION, MUTATION_NAME, (self.parent_a,), self.mutant))
        collector.on_event(RunStarted(master_seed=SEED, population_size=1, crossover_count=1, mutation_count=1))
        collector.on_event(search(Origins.INITIALIZATION, None, self.parent_a))
        self.assertEqual(collector.on_event(RunEnded(generations=0, best=self.best)), [])

    def test_bins_are_lower_bounds_and_distance_one_falls_in_the_last_class(self) -> None:
        collector = OffspringDistanceCollector(PERIODS, bin_width=0.05)
        self.assertEqual(collector.bin_of(0.0), 0.0)
        self.assertEqual(collector.bin_of(0.07), 0.05)
        self.assertEqual(collector.bin_of(0.15), 0.15)
        self.assertEqual(collector.bin_of(1.0), 0.95)
        self.assertEqual(OffspringDistanceCollector(PERIODS, bin_width=1.0).bin_of(1.0), 0.0)

    def test_invalid_bin_width_is_rejected_with_the_value(self) -> None:
        for width in (0.0, -0.1, 1.5):
            with self.subTest(width=width):
                with self.assertRaises(InvalidCollectorParameterError) as raised:
                    OffspringDistanceCollector(PERIODS, bin_width=width)
                self.assertIn(str(width), str(raised.exception))
        self.assertEqual(OffspringDistanceCollector(PERIODS).bin_width, CollectorDefaults.DISTANCE_BIN_WIDTH)



class TestParentsAndSurvival(OffspringFixture, unittest.TestCase):
    """Distance entre les parents, équilibre de l'enfant entre eux, et survie à la sélection (ajoutés le 2026-12-01,
    tests écrits par Claude)."""

    def run_generation(self, children: list[tuple[OffspringCreated, LocalSearchDone, Individu]],
                       population: tuple[Individu, ...]) -> list[dict]:
        events: list = [RunStarted(master_seed=SEED, population_size=1, crossover_count=1, mutation_count=1)]
        for offspring_event, search_event, individual in children:
            events += [offspring_event, search_event,
                       self.created(Origins(offspring_event.origin), offspring_event.operator, individual)]
        events += [GenerationEnded(generation=1, population=population), RunEnded(generations=1, best=self.best)]
        return self.records(events)

    def test_parents_distance_and_balance_of_a_crossover_child(self) -> None:
        middle = Horaire.from_model_variables(with_start(FEASIBLE_BENCH_3, employee=2, shift=1))
        child = self.individual(middle)
        (record,) = self.run_generation([(
            offspring(Origins.CROSSOVER, CROSSOVER_NAME, (self.parent_a, self.parent_b), middle),
            search(Origins.CROSSOVER, CROSSOVER_NAME, middle), child)], (child,))
        nearest = min(schedule_distance(middle, self.parent_a, PERIODS).normalized,
                      schedule_distance(middle, self.parent_b, PERIODS).normalized)
        farthest = max(schedule_distance(middle, self.parent_a, PERIODS).normalized,
                       schedule_distance(middle, self.parent_b, PERIODS).normalized)
        self.assertAlmostEqual(record[OffspringDistanceFields.PARENTS_DISTANCE_SUM], self.a_to_b, places=PLACES)
        self.assertEqual(record[OffspringDistanceFields.BALANCE_COUNT], 1)
        self.assertAlmostEqual(record[OffspringDistanceFields.BALANCE_SUM], nearest / (nearest + farthest),
                               places=PLACES)
        self.assertGreater(record[OffspringDistanceFields.BALANCE_SUM], 0.0)
        self.assertLessEqual(record[OffspringDistanceFields.BALANCE_SUM], 0.5)

    def test_copy_of_a_parent_has_balance_zero_and_identical_parents_have_no_balance(self) -> None:
        copy, clone = self.individual(self.parent_a), self.individual(self.parent_a)
        records = self.run_generation([
            (offspring(Origins.CROSSOVER, CROSSOVER_NAME, (self.parent_a, self.parent_b), self.parent_a),
             search(Origins.CROSSOVER, CROSSOVER_NAME, self.parent_a), copy),
            (offspring(Origins.CROSSOVER, CROSSOVER_NAME, (self.parent_a, self.parent_a), self.parent_a),
             search(Origins.CROSSOVER, CROSSOVER_NAME, self.parent_a), clone),
        ], (copy,))
        (record,) = records
        self.assertEqual(record[OffspringDistanceFields.COUNT], 2)
        self.assertEqual(record[OffspringDistanceFields.BALANCE_COUNT], 1)
        self.assertEqual(record[OffspringDistanceFields.BALANCE_SUM], 0.0)
        self.assertAlmostEqual(record[OffspringDistanceFields.PARENTS_DISTANCE_SUM], self.a_to_b, places=PLACES)

    def test_mutants_have_no_parents_distance_nor_balance(self) -> None:
        mutant = self.individual(self.mutant)
        (record,) = self.run_generation([(offspring(Origins.MUTATION, MUTATION_NAME, (self.parent_a,), self.mutant),
                                          search(Origins.MUTATION, MUTATION_NAME, self.mutant), mutant)], (mutant,))
        self.assertEqual(record[OffspringDistanceFields.PARENTS_DISTANCE_SUM], 0.0)
        self.assertEqual(record[OffspringDistanceFields.BALANCE_COUNT], 0)

    def test_survival_counts_children_kept_by_identity_not_equal_duplicates(self) -> None:
        kept, dropped = self.individual(self.mutant), self.individual(self.mutant)
        equal_but_other = self.individual(self.mutant)
        (record,) = self.run_generation([
            (offspring(Origins.MUTATION, MUTATION_NAME, (self.parent_a,), self.mutant),
             search(Origins.MUTATION, MUTATION_NAME, self.mutant), kept),
            (offspring(Origins.MUTATION, MUTATION_NAME, (self.parent_a,), self.mutant),
             search(Origins.MUTATION, MUTATION_NAME, self.mutant), dropped),
        ], (kept, equal_but_other))
        self.assertEqual(record[OffspringDistanceFields.COUNT], 2)
        self.assertEqual(record[OffspringDistanceFields.SURVIVED], 1)

    def test_survival_is_judged_at_the_end_of_the_birth_generation_only(self) -> None:
        child = self.individual(self.mutant)
        events = [RunStarted(master_seed=SEED, population_size=1, crossover_count=1, mutation_count=1),
                  offspring(Origins.MUTATION, MUTATION_NAME, (self.parent_a,), self.mutant),
                  search(Origins.MUTATION, MUTATION_NAME, self.mutant),
                  self.created(Origins.MUTATION, MUTATION_NAME, child),
                  GenerationEnded(generation=1, population=(self.best,)),
                  GenerationEnded(generation=2, population=(child,)),
                  RunEnded(generations=2, best=self.best)]
        (record,) = self.records(events)
        self.assertEqual(record[OffspringDistanceFields.SURVIVED], 0)

    def test_individuals_of_the_initialization_are_not_counted(self) -> None:
        events = [RunStarted(master_seed=SEED, population_size=1, crossover_count=1, mutation_count=1),
                  search(Origins.INITIALIZATION, None, self.parent_a),
                  IndividualCreated(generation=0, origin=Origins.INITIALIZATION.value, operator=None,
                                    individual=self.best),
                  GenerationEnded(generation=0, population=(self.best,)),
                  RunEnded(generations=0, best=self.best)]
        self.assertEqual(self.records(events), [])


if __name__ == "__main__":
    unittest.main()
