# bench_4 : temoin monothread
Optimum connu : 10
Nombre de runs CP-SAT : 3

| Modele | Graine | Limite DT | Cout | Preuve | CPU total (s) |
|---|---:|---:|---:|---|---:|
| reference | 0 | 30.0 | 10 | False | 28.405 |
| reference | 1 | 30.0 | 10 | False | 30.191 |
| reference | 2 | 30.0 | 10 | False | 29.777 |

## Comparaison CPU conservatrice

CPU CP-SAT : compilation incluse.
Memetique : solveTime cumule, approximation CPU.
Aucune interpolation du CPU intermediaire.

| Configuration | N | Cout min | Cout median | Effort median (s) | Optimum atteint | Temoin au budget median |
|---|---:|---:|---:|---:|---:|---|
| bench4_fenetre_k24_s00 | 7 | 10 | 11 | 1178.601 | 2 | reference/s0: <= 10 (borne); reference/s1: <= 10 (borne); reference/s2: <= 10 (borne) |
| bench4_candidate_s00 | 21 | 22 | 28 | 2903.610 | 0 | reference/s0: <= 10 (borne); reference/s1: <= 10 (borne); reference/s2: <= 10 (borne) |
| bench4_economique_effort_s00 | 21 | 14 | 30 | 3080.917 | 0 | reference/s0: <= 10 (borne); reference/s1: <= 10 (borne); reference/s2: <= 10 (borne) |
| bench4_qualite_s00 | 21 | 24 | 31 | 3187.909 | 0 | reference/s0: <= 10 (borne); reference/s1: <= 10 (borne); reference/s2: <= 10 (borne) |
| bench4_voisinage_s00 | 21 | 22 | 33 | 1880.401 | 0 | reference/s0: <= 10 (borne); reference/s1: <= 10 (borne); reference/s2: <= 10 (borne) |
| bench4_libre_k1_s00 | 7 | 25 | 36 | 810.982 | 0 | reference/s0: <= 10 (borne); reference/s1: <= 10 (borne); reference/s2: <= 10 (borne) |
| bench4_budget_s00 | 21 | 30 | 43 | 154.682 | 0 | reference/s0: <= 10 (borne); reference/s1: <= 10 (borne); reference/s2: <= 10 (borne) |
| bench4_calibration_s00 | 21 | 26 | 44 | 154.345 | 0 | reference/s0: <= 10 (borne); reference/s1: <= 10 (borne); reference/s2: <= 10 (borne) |
| bench4_sans_ls_s00 | 21 | 35 | 59 | 152.176 | 0 | reference/s0: <= 10 (borne); reference/s1: <= 10 (borne); reference/s2: <= 10 (borne) |
