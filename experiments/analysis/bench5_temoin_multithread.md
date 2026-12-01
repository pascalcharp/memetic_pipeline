# bench_5 : temoin multithread
Optimum connu : 267
Nombre de runs CP-SAT : 5

| Modele | Graine | Limite DT | Cout | Preuve | CPU total (s) |
|---|---:|---:|---:|---|---:|
| reference | 0 | 3000.0 | 267 | True | 425.092 |
| reference | 1 | 3000.0 | 267 | True | 237.240 |
| reference | 2 | 3000.0 | 267 | True | 481.733 |
| reference | 3 | 3000.0 | 267 | True | 477.880 |
| reference | 4 | 3000.0 | 267 | True | 254.207 |

## Comparaison CPU conservatrice

CPU CP-SAT : compilation incluse.
Memetique : solveTime cumule, approximation CPU.
Aucune interpolation du CPU intermediaire.

| Configuration | N | Cout min | Cout median | Effort median (s) | Optimum atteint | Temoin au budget median |
|---|---:|---:|---:|---:|---:|---|
| bench5_fenetre_k24_r1_s00 | 7 | 269 | 271 | 812.367 | 0 | reference/s0: 267 (prouve); reference/s1: 267 (prouve); reference/s2: 267 (prouve); reference/s3: 267 (prouve); reference/s4: 267 (prouve) |
| bench5_fenetre_k24_r2_s00 | 7 | 271 | 276 | 1154.150 | 0 | reference/s0: 267 (prouve); reference/s1: 267 (prouve); reference/s2: 267 (prouve); reference/s3: 267 (prouve); reference/s4: 267 (prouve) |
| bench5_fenetre_k24_r3_s00 | 7 | 273 | 277 | 1189.671 | 0 | reference/s0: 267 (prouve); reference/s1: 267 (prouve); reference/s2: 267 (prouve); reference/s3: 267 (prouve); reference/s4: 267 (prouve) |
