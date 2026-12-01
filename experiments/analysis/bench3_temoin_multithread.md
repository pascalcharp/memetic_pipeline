# bench_3 : temoin multithread
Optimum connu : 16
Nombre de runs CP-SAT : 5

| Modele | Graine | Limite DT | Cout | Preuve | CPU total (s) |
|---|---:|---:|---:|---|---:|
| reference | 0 | 3000.0 | 16 | True | 6.880 |
| reference | 1 | 3000.0 | 16 | True | 11.786 |
| reference | 2 | 3000.0 | 16 | True | 6.402 |
| reference | 3 | 3000.0 | 16 | True | 6.055 |
| reference | 4 | 3000.0 | 16 | True | 10.175 |

## Comparaison CPU conservatrice

CPU CP-SAT : compilation incluse.
Memetique : solveTime cumule, approximation CPU.
Aucune interpolation du CPU intermediaire.

| Configuration | N | Cout min | Cout median | Effort median (s) | Optimum atteint | Temoin au budget median |
|---|---:|---:|---:|---:|---:|---|
| bench3_alns_s00 | 21 | 16 | 17 | 335.423 | 5 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_fenetre_k24_s00 | 21 | 16 | 17 | 375.559 | 4 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_libre_k3_s00 | 21 | 16 | 18 | 461.647 | 1 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_vois2_dt10_s00 | 21 | 17 | 21 | 3605.118 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_vois2_s00 | 21 | 17 | 22 | 2208.118 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_libre_k1_s00 | 21 | 23 | 29 | 382.054 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_base_prolongee_s00 | 21 | 22 | 30 | 330.686 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_base_budget_s00 | 21 | 22 | 30 | 396.006 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_modele_dur_s00 | 21 | 22 | 32 | 397.922 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_nr8_nm2_s00 | 21 | 21 | 35 | 176.824 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_mut_block_boundary_s00 | 21 | 24 | 36 | 108.834 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_mut_activity_s00 | 21 | 24 | 36 | 151.032 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_dt2p5_s00 | 21 | 28 | 37 | 161.870 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_arret_effort_s17 | 4 | 22 | 37.5 | 217.417 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_nr3_nm12_s00 | 21 | 22 | 38 | 138.926 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_dt1_s00 | 21 | 23 | 38 | 149.109 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_pop6_s00 | 21 | 27 | 39 | 125.851 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_vois2_dt2p5_s00 | 21 | 17 | 39 | 1321.787 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_initial_ls_false_s00 | 21 | 29 | 41 | 136.563 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_stag15_s00 | 21 | 28 | 41 | 140.369 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_pop18_s00 | 21 | 28 | 41 | 163.357 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_dt10_s00 | 21 | 28 | 41 | 163.949 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_stag5_s00 | 21 | 28 | 41 | 222.875 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_stag3_s00 | 21 | 34 | 43 | 281.401 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_pop54_s00 | 21 | 33 | 50 | 310.365 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_pop162_s00 | 21 | 46 | 3.00004e+06 | 428.828 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_vois3_s00 | 21 | 4000056 | 1.20001e+07 | 2865.919 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_vois2_dt1_s00 | 21 | 4000048 | 1.3e+07 | 592.524 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
| bench3_vois4_s00 | 21 | 10000050 | 1.90001e+07 | 3159.021 | 0 | reference/s0: 16 (prouve); reference/s1: 16 (prouve); reference/s2: 16 (prouve); reference/s3: 16 (prouve); reference/s4: 16 (prouve) |
