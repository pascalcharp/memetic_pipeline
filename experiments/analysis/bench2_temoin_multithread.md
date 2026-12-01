# bench_2 : temoin multithread
Optimum connu : 38
Nombre de runs CP-SAT : 5

| Modele | Graine | Limite DT | Cout | Preuve | CPU total (s) |
|---|---:|---:|---:|---|---:|
| reference | 0 | 3000.0 | 38 | True | 8.872 |
| reference | 1 | 3000.0 | 38 | True | 5.377 |
| reference | 2 | 3000.0 | 38 | True | 8.518 |
| reference | 3 | 3000.0 | 38 | True | 8.926 |
| reference | 4 | 3000.0 | 38 | True | 7.244 |

## Comparaison CPU conservatrice

CPU CP-SAT : compilation incluse.
Memetique : solveTime cumule, approximation CPU.
Aucune interpolation du CPU intermediaire.

| Configuration | N | Cout min | Cout median | Effort median (s) | Optimum atteint | Temoin au budget median |
|---|---:|---:|---:|---:|---:|---|
| bench2_initial_ls_false_s00 | 21 | 38 | 38 | 3.344 | 21 | reference/s0: indetermine; reference/s1: indetermine; reference/s2: indetermine; reference/s3: indetermine; reference/s4: indetermine |
| bench2_memetique_ref_s00 | 21 | 38 | 38 | 3.880 | 21 | reference/s0: indetermine; reference/s1: indetermine; reference/s2: indetermine; reference/s3: indetermine; reference/s4: indetermine |
| bench2_validation_s00 | 21 | 38 | 38 | 4.060 | 21 | reference/s0: indetermine; reference/s1: indetermine; reference/s2: indetermine; reference/s3: indetermine; reference/s4: indetermine |
| bench2_mut_block_boundary_s00 | 21 | 38 | 38 | 4.241 | 21 | reference/s0: indetermine; reference/s1: indetermine; reference/s2: indetermine; reference/s3: indetermine; reference/s4: indetermine |
| bench2_memetique_pop18_s00 | 21 | 38 | 38 | 4.779 | 21 | reference/s0: indetermine; reference/s1: indetermine; reference/s2: indetermine; reference/s3: indetermine; reference/s4: indetermine |
| bench2_mut_activity_s00 | 21 | 38 | 38 | 4.819 | 21 | reference/s0: indetermine; reference/s1: indetermine; reference/s2: indetermine; reference/s3: indetermine; reference/s4: indetermine |
| bench2_temoin_aleatoire_s00 | 21 | 38 | 42 | 8.872 | 1 | reference/s0: indetermine; reference/s1: 38 (prouve); reference/s2: 38 (prouve); reference/s3: indetermine; reference/s4: 38 (prouve) |
| bench2_temoin_redemarrages_s00 | 21 | 38 | 42 | 9.382 | 1 | reference/s0: 38 (prouve); reference/s1: 38 (prouve); reference/s2: 38 (prouve); reference/s3: 38 (prouve); reference/s4: 38 (prouve) |
