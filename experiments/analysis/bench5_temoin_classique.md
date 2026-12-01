# bench_5 : temoin classique
Optimum connu : 267
Nombre de runs CP-SAT : 6

| Modele | Graine | Limite DT | Cout | Preuve | CPU total (s) |
|---|---:|---:|---:|---|---:|
| reference | 0 | 30.0 | aucune solution | False | 16.116 |
| reference | 1 | 30.0 | aucune solution | False | 16.262 |
| reference | 2 | 30.0 | aucune solution | False | 16.105 |
| relaxed | 0 | 30.0 | 1.75001e+08 | False | 16.443 |
| relaxed | 1 | 30.0 | 1.75001e+08 | False | 16.540 |
| relaxed | 2 | 30.0 | 1.75001e+08 | False | 16.363 |

## Comparaison CPU conservatrice

CPU CP-SAT : compilation incluse.
Memetique : solveTime cumule, approximation CPU.
Aucune interpolation du CPU intermediaire.

| Configuration | N | Cout min | Cout median | Effort median (s) | Optimum atteint | Temoin au budget median |
|---|---:|---:|---:|---:|---:|---|
| bench5_fenetre_k24_r1_s00 | 7 | 269 | 271 | 812.367 | 0 | reference/s0: aucune solution observee; reference/s1: aucune solution observee; reference/s2: aucune solution observee; relaxed/s0: <= 175001000 (borne); relaxed/s1: <= 175001000 (borne); relaxed/s2: <= 175001000 (borne) |
| bench5_fenetre_k24_r2_s00 | 7 | 271 | 276 | 1154.150 | 0 | reference/s0: aucune solution observee; reference/s1: aucune solution observee; reference/s2: aucune solution observee; relaxed/s0: <= 175001000 (borne); relaxed/s1: <= 175001000 (borne); relaxed/s2: <= 175001000 (borne) |
| bench5_fenetre_k24_r3_s00 | 7 | 273 | 277 | 1189.671 | 0 | reference/s0: aucune solution observee; reference/s1: aucune solution observee; reference/s2: aucune solution observee; relaxed/s0: <= 175001000 (borne); relaxed/s1: <= 175001000 (borne); relaxed/s2: <= 175001000 (borne) |

## Analyse historique du temoin classique
## À effort égal : propagations (millions)

| Configuration du mémétique | Coût médian (min) | Effort médian | CP-SAT reference au même effort (par graine) | CP-SAT relaxed au même effort (par graine) |
|---|---:|---:|---|---|
| {"settings": {"crossover_count": 3, "deterministic_time_units": 5.0, "elite_count": 1, "free_search": true, "generations": 400, "hard_model_when_feasible": false, "initial_local_search": true, "mutation_count": 12, "neighborhood_size": 3, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "shift_start", "parameters": {}}, "neighborhood": {"name": "time_window", "parameters": {"target_variables": 24}}, "termination": {"name": "effort_budget", "parameters": {"budget": 1000.0, "metric": "deterministic_time"}}}} | 277 (273) | 1264 | aucune solution (fin du run), aucune solution (fin du run), aucune solution (fin du run) | 1.75001e+08 (fin du run), 1.75001e+08 (fin du run), 1.75001e+08 (fin du run) |
| {"settings": {"crossover_count": 3, "deterministic_time_units": 5.0, "elite_count": 1, "free_search": true, "generations": 400, "hard_model_when_feasible": false, "initial_local_search": true, "mutation_count": 12, "neighborhood_size": 1, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "shift_start", "parameters": {}}, "neighborhood": {"name": "time_window", "parameters": {"target_variables": 24}}, "termination": {"name": "effort_budget", "parameters": {"budget": 1000.0, "metric": "deterministic_time"}}}} | 271 (269) | 1516 | aucune solution (fin du run), aucune solution (fin du run), aucune solution (fin du run) | 1.75001e+08 (fin du run), 1.75001e+08 (fin du run), 1.75001e+08 (fin du run) |
| {"settings": {"crossover_count": 3, "deterministic_time_units": 5.0, "elite_count": 1, "free_search": true, "generations": 400, "hard_model_when_feasible": false, "initial_local_search": true, "mutation_count": 12, "neighborhood_size": 2, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "shift_start", "parameters": {}}, "neighborhood": {"name": "time_window", "parameters": {"target_variables": 24}}, "termination": {"name": "effort_budget", "parameters": {"budget": 1000.0, "metric": "deterministic_time"}}}} | 276 (271) | 1702 | aucune solution (fin du run), aucune solution (fin du run), aucune solution (fin du run) | 1.75001e+08 (fin du run), 1.75001e+08 (fin du run), 1.75001e+08 (fin du run) |

## À effort égal : temps de resolution cumule (s)

| Configuration du mémétique | Coût médian (min) | Effort médian | CP-SAT reference au même effort (par graine) | CP-SAT relaxed au même effort (par graine) |
|---|---:|---:|---|---|
| {"settings": {"crossover_count": 3, "deterministic_time_units": 5.0, "elite_count": 1, "free_search": true, "generations": 400, "hard_model_when_feasible": false, "initial_local_search": true, "mutation_count": 12, "neighborhood_size": 1, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "shift_start", "parameters": {}}, "neighborhood": {"name": "time_window", "parameters": {"target_variables": 24}}, "termination": {"name": "effort_budget", "parameters": {"budget": 1000.0, "metric": "deterministic_time"}}}} | 271 (269) | 812 | aucune solution (fin du run), aucune solution (fin du run), aucune solution (fin du run) | 1.75001e+08 (fin du run), 1.75001e+08 (fin du run), 1.75001e+08 (fin du run) |
| {"settings": {"crossover_count": 3, "deterministic_time_units": 5.0, "elite_count": 1, "free_search": true, "generations": 400, "hard_model_when_feasible": false, "initial_local_search": true, "mutation_count": 12, "neighborhood_size": 2, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "shift_start", "parameters": {}}, "neighborhood": {"name": "time_window", "parameters": {"target_variables": 24}}, "termination": {"name": "effort_budget", "parameters": {"budget": 1000.0, "metric": "deterministic_time"}}}} | 276 (271) | 1154 | aucune solution (fin du run), aucune solution (fin du run), aucune solution (fin du run) | 1.75001e+08 (fin du run), 1.75001e+08 (fin du run), 1.75001e+08 (fin du run) |
| {"settings": {"crossover_count": 3, "deterministic_time_units": 5.0, "elite_count": 1, "free_search": true, "generations": 400, "hard_model_when_feasible": false, "initial_local_search": true, "mutation_count": 12, "neighborhood_size": 3, "population_size": 18, "stagnation_generations": 10, "tournament_size": 2}, "strategies": {"crossover": {"name": "uniform_gene", "parameters": {}}, "mutation": {"name": "shift_start", "parameters": {}}, "neighborhood": {"name": "time_window", "parameters": {"target_variables": 24}}, "termination": {"name": "effort_budget", "parameters": {"budget": 1000.0, "metric": "deterministic_time"}}}} | 277 (273) | 1190 | aucune solution (fin du run), aucune solution (fin du run), aucune solution (fin du run) | 1.75001e+08 (fin du run), 1.75001e+08 (fin du run), 1.75001e+08 (fin du run) |

