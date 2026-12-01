# bench_2 : temoin classique
Optimum connu : 38
Nombre de runs CP-SAT : 6

| Modele | Graine | Limite DT | Cout | Preuve | CPU total (s) |
|---|---:|---:|---:|---|---:|
| reference | 0 | 30.0 | 38 | False | 31.587 |
| reference | 1 | 30.0 | 38 | False | 30.675 |
| reference | 2 | 30.0 | 38 | False | 31.228 |
| relaxed | 0 | 30.0 | 38 | False | 23.100 |
| relaxed | 1 | 30.0 | 38 | False | 23.071 |
| relaxed | 2 | 30.0 | 38 | False | 21.690 |

## Comparaison CPU conservatrice

CPU CP-SAT : compilation incluse.
Memetique : solveTime cumule, approximation CPU.
Aucune interpolation du CPU intermediaire.

| Configuration | N | Cout min | Cout median | Effort median (s) | Optimum atteint | Temoin au budget median |
|---|---:|---:|---:|---:|---:|---|
| bench2_initial_ls_false_s00 | 21 | 38 | 38 | 3.344 | 21 | reference/s0: indetermine; reference/s1: indetermine; reference/s2: indetermine; relaxed/s0: indetermine; relaxed/s1: indetermine; relaxed/s2: indetermine |
| bench2_memetique_ref_s00 | 21 | 38 | 38 | 3.880 | 21 | reference/s0: indetermine; reference/s1: indetermine; reference/s2: indetermine; relaxed/s0: indetermine; relaxed/s1: indetermine; relaxed/s2: indetermine |
| bench2_validation_s00 | 21 | 38 | 38 | 4.060 | 21 | reference/s0: indetermine; reference/s1: indetermine; reference/s2: indetermine; relaxed/s0: indetermine; relaxed/s1: indetermine; relaxed/s2: indetermine |
| bench2_mut_block_boundary_s00 | 21 | 38 | 38 | 4.241 | 21 | reference/s0: indetermine; reference/s1: indetermine; reference/s2: indetermine; relaxed/s0: indetermine; relaxed/s1: indetermine; relaxed/s2: indetermine |
| bench2_memetique_pop18_s00 | 21 | 38 | 38 | 4.779 | 21 | reference/s0: indetermine; reference/s1: indetermine; reference/s2: indetermine; relaxed/s0: indetermine; relaxed/s1: indetermine; relaxed/s2: indetermine |
| bench2_mut_activity_s00 | 21 | 38 | 38 | 4.819 | 21 | reference/s0: indetermine; reference/s1: indetermine; reference/s2: indetermine; relaxed/s0: indetermine; relaxed/s1: indetermine; relaxed/s2: indetermine |
| bench2_temoin_aleatoire_s00 | 21 | 38 | 42 | 8.872 | 1 | reference/s0: indetermine; reference/s1: indetermine; reference/s2: indetermine; relaxed/s0: indetermine; relaxed/s1: indetermine; relaxed/s2: indetermine |
| bench2_temoin_redemarrages_s00 | 21 | 38 | 42 | 9.382 | 1 | reference/s0: indetermine; reference/s1: indetermine; reference/s2: indetermine; relaxed/s0: indetermine; relaxed/s1: indetermine; relaxed/s2: indetermine |

## Analyse historique du temoin classique
## À effort égal : propagations (millions)

| Configuration du mémétique | Coût médian (min) | Effort médian | CP-SAT reference au même effort (par graine) | CP-SAT relaxed au même effort (par graine) |
|---|---:|---:|---|---|
| {"settings": {"crossover_count": 3, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 26, "initial_local_search": false, "mutation_count": 12, "neighborhood_size": 1, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "shift_start", "parameters": {}}}} | 38 (38) | 4 | 38, 38, 38 | 1e+07, 8.00009e+06, 1e+07 |
| {"settings": {"crossover_count": 2, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 80, "initial_local_search": true, "mutation_count": 2, "neighborhood_size": 1, "population_size": 6, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "shift_start", "parameters": {}}}} | 38 (38) | 4 | 38, 38, 38 | 8.00009e+06, 8.00008e+06, 8.00008e+06 |
| {"settings": {"crossover_count": 3, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 26, "initial_local_search": true, "mutation_count": 12, "neighborhood_size": 1, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "block_boundary", "parameters": {}}}} | 38 (38) | 5 | 38, 38, 38 | 8.00007e+06, 8.00004e+06, 8.00007e+06 |
| {"settings": {"crossover_count": 3, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 26, "initial_local_search": true, "mutation_count": 12, "neighborhood_size": 1, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "shift_start", "parameters": {}}}} | 38 (38) | 5 | 38, 38, 38 | 8.00007e+06, 8.00004e+06, 8.00007e+06 |
| {"settings": {"crossover_count": 3, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 26, "initial_local_search": true, "mutation_count": 12, "neighborhood_size": 1, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "activity", "parameters": {}}}} | 38 (38) | 6 | 38, 38, 38 | 8.00005e+06, 6.00004e+06, 6.00004e+06 |
| {"settings": {"crossover_count": 6, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 26, "initial_local_search": true, "mutation_count": 6, "neighborhood_size": 1, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "shift_start", "parameters": {}}}} | 38 (38) | 6 | 38, 38, 38 | 8.00004e+06, 6.00004e+06, 6.00004e+06 |
| {"settings": {"crossover_count": 6, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 26, "initial_local_search": true, "mutation_count": 6, "neighborhood_size": 1, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "random_genome", "parameters": {}}, "mutation": {"name": "random_genome", "parameters": {}}}} | 42 (38) | 14 | 38, 38, 38 | 38, 38, 38 |
| {"settings": {"crossover_count": 2, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 80, "initial_local_search": true, "mutation_count": 2, "neighborhood_size": 1, "population_size": 6, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "random_genome", "parameters": {}}, "mutation": {"name": "random_genome", "parameters": {}}}} | 42 (38) | 14 | 38, 38, 38 | 38, 38, 38 |

## À effort égal : temps de resolution cumule (s)

| Configuration du mémétique | Coût médian (min) | Effort médian | CP-SAT reference au même effort (par graine) | CP-SAT relaxed au même effort (par graine) |
|---|---:|---:|---|---|
| {"settings": {"crossover_count": 3, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 26, "initial_local_search": false, "mutation_count": 12, "neighborhood_size": 1, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "shift_start", "parameters": {}}}} | 38 (38) | 3 | 38, 38, 38 | 8.00009e+06, 8.00004e+06, 8.00007e+06 |
| {"settings": {"crossover_count": 2, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 80, "initial_local_search": true, "mutation_count": 2, "neighborhood_size": 1, "population_size": 6, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "shift_start", "parameters": {}}}} | 38 (38) | 4 | 38, 38, 38 | 8.00005e+06, 8.00004e+06, 8.00004e+06 |
| {"settings": {"crossover_count": 3, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 26, "initial_local_search": true, "mutation_count": 12, "neighborhood_size": 1, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "shift_start", "parameters": {}}}} | 38 (38) | 4 | 38, 38, 38 | 8.00004e+06, 6.00008e+06, 8.00004e+06 |
| {"settings": {"crossover_count": 3, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 26, "initial_local_search": true, "mutation_count": 12, "neighborhood_size": 1, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "block_boundary", "parameters": {}}}} | 38 (38) | 4 | 38, 38, 38 | 8.00004e+06, 6.00004e+06, 8.00004e+06 |
| {"settings": {"crossover_count": 6, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 26, "initial_local_search": true, "mutation_count": 6, "neighborhood_size": 1, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "shift_start", "parameters": {}}}} | 38 (38) | 5 | 38, 38, 38 | 6.00006e+06, 4.00005e+06, 6.00004e+06 |
| {"settings": {"crossover_count": 3, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 26, "initial_local_search": true, "mutation_count": 12, "neighborhood_size": 1, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "activity", "parameters": {}}}} | 38 (38) | 5 | 38, 38, 38 | 6.00006e+06, 4.00004e+06, 6.00004e+06 |
| {"settings": {"crossover_count": 6, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 26, "initial_local_search": true, "mutation_count": 6, "neighborhood_size": 1, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "random_genome", "parameters": {}}, "mutation": {"name": "random_genome", "parameters": {}}}} | 42 (38) | 9 | 38, 38, 38 | 38, 38, 38 |
| {"settings": {"crossover_count": 2, "deterministic_time_units": 5.0, "elite_count": 1, "generations": 80, "initial_local_search": true, "mutation_count": 2, "neighborhood_size": 1, "population_size": 6, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "random_genome", "parameters": {}}, "mutation": {"name": "random_genome", "parameters": {}}}} | 42 (38) | 9 | 38, 38, 38 | 38, 38, 38 |

