# bench_4 : temoin multithread
Optimum connu : 10
Nombre de runs CP-SAT : 5

| Modele | Graine | Limite DT | Cout | Preuve | CPU total (s) |
|---|---:|---:|---:|---|---:|
| reference | 0 | 3000.0 | 10 | True | 12.388 |
| reference | 1 | 3000.0 | 10 | True | 11.411 |
| reference | 2 | 3000.0 | 10 | True | 8.308 |
| reference | 3 | 3000.0 | 10 | True | 9.407 |
| reference | 4 | 3000.0 | 10 | True | 10.070 |

## Comparaison CPU conservatrice

CPU CP-SAT : compilation incluse.
Memetique : solveTime cumule, approximation CPU.
Aucune interpolation du CPU intermediaire.

| Configuration | N | Cout min | Cout median | Effort median (s) | Optimum atteint | Temoin au budget median |
|---|---:|---:|---:|---:|---:|---|
| bench4_fenetre_k24_s00 | 7 | 10 | 11 | 1178.601 | 2 | reference/s0: 10 (prouve); reference/s1: 10 (prouve); reference/s2: 10 (prouve); reference/s3: 10 (prouve); reference/s4: 10 (prouve) |
| bench4_candidate_s00 | 21 | 22 | 28 | 2903.610 | 0 | reference/s0: 10 (prouve); reference/s1: 10 (prouve); reference/s2: 10 (prouve); reference/s3: 10 (prouve); reference/s4: 10 (prouve) |
| bench4_economique_effort_s00 | 21 | 14 | 30 | 3080.917 | 0 | reference/s0: 10 (prouve); reference/s1: 10 (prouve); reference/s2: 10 (prouve); reference/s3: 10 (prouve); reference/s4: 10 (prouve) |
| bench4_qualite_s00 | 21 | 24 | 31 | 3187.909 | 0 | reference/s0: 10 (prouve); reference/s1: 10 (prouve); reference/s2: 10 (prouve); reference/s3: 10 (prouve); reference/s4: 10 (prouve) |
| bench4_voisinage_s00 | 21 | 22 | 33 | 1880.401 | 0 | reference/s0: 10 (prouve); reference/s1: 10 (prouve); reference/s2: 10 (prouve); reference/s3: 10 (prouve); reference/s4: 10 (prouve) |
| bench4_libre_k1_s00 | 7 | 25 | 36 | 810.982 | 0 | reference/s0: 10 (prouve); reference/s1: 10 (prouve); reference/s2: 10 (prouve); reference/s3: 10 (prouve); reference/s4: 10 (prouve) |
| bench4_budget_s00 | 21 | 30 | 43 | 154.682 | 0 | reference/s0: 10 (prouve); reference/s1: 10 (prouve); reference/s2: 10 (prouve); reference/s3: 10 (prouve); reference/s4: 10 (prouve) |
| bench4_calibration_s00 | 21 | 26 | 44 | 154.345 | 0 | reference/s0: 10 (prouve); reference/s1: 10 (prouve); reference/s2: 10 (prouve); reference/s3: 10 (prouve); reference/s4: 10 (prouve) |
| bench4_sans_ls_s00 | 21 | 35 | 59 | 152.176 | 0 | reference/s0: 10 (prouve); reference/s1: 10 (prouve); reference/s2: 10 (prouve); reference/s3: 10 (prouve); reference/s4: 10 (prouve) |
