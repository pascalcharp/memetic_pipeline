# bench_5 : temoin monothread
Optimum connu : 267
Nombre de runs CP-SAT : 3

| Modele | Graine | Limite DT | Cout | Preuve | CPU total (s) |
|---|---:|---:|---:|---|---:|
| reference | 0 | 30.0 | 277 | False | 30.942 |
| reference | 1 | 30.0 | 280 | False | 32.289 |
| reference | 2 | 30.0 | 275 | False | 30.222 |

## Comparaison CPU conservatrice

CPU CP-SAT : compilation incluse.
Memetique : solveTime cumule, approximation CPU.
Aucune interpolation du CPU intermediaire.

| Configuration | N | Cout min | Cout median | Effort median (s) | Optimum atteint | Temoin au budget median |
|---|---:|---:|---:|---:|---:|---|
| bench5_fenetre_k24_r1_s00 | 7 | 269 | 271 | 812.367 | 0 | reference/s0: <= 277 (borne); reference/s1: <= 280 (borne); reference/s2: <= 275 (borne) |
| bench5_fenetre_k24_r2_s00 | 7 | 271 | 276 | 1154.150 | 0 | reference/s0: <= 277 (borne); reference/s1: <= 280 (borne); reference/s2: <= 275 (borne) |
| bench5_fenetre_k24_r3_s00 | 7 | 273 | 277 | 1189.671 | 0 | reference/s0: <= 277 (borne); reference/s1: <= 280 (borne); reference/s2: <= 275 (borne) |
