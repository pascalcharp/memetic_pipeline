# Comparaison preliminaire CP-SAT et memetique

CPU CP-SAT : processus enfants, compilation incluse.
Effort memetique : solveTime cumule, approximation CPU.
Comparaison des resultats finaux, pas des trajectoires.

## bench_2

Optimum : 38
CPU median CP-SAT 8 threads : 8.517852

| Configuration | N | Min | Median | CPU median | Optimum | Fin sous budget | Optimum sous budget |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench2_initial_ls_false_s00 | 21 | 38 | 38 | 3.344 | 21 | 21 | 21 |
| bench2_seuil_s00 | 21 | 38 | 38 | 3.389 | 21 | 21 | 21 |
| bench2_memetique_ref_s00 | 21 | 38 | 38 | 3.880 | 21 | 21 | 21 |
| bench2_validation_s00 | 21 | 38 | 38 | 4.060 | 21 | 21 | 21 |
| bench2_nr3_nm12_s00 | 21 | 38 | 38 | 4.077 | 21 | 21 | 21 |
| bench2_mut_block_boundary_s00 | 21 | 38 | 38 | 4.241 | 21 | 21 | 21 |
| bench2_stag15_s00 | 21 | 38 | 38 | 4.242 | 21 | 21 | 21 |
| bench2_dt10_s00 | 21 | 38 | 38 | 4.525 | 21 | 21 | 21 |
| bench2_pop18_s00 | 21 | 38 | 38 | 4.727 | 21 | 21 | 21 |
| bench2_dt1_s00 | 21 | 38 | 38 | 4.773 | 21 | 21 | 21 |
| bench2_memetique_pop18_s00 | 21 | 38 | 38 | 4.779 | 21 | 21 | 21 |
| bench2_dt2p5_s00 | 21 | 38 | 38 | 4.790 | 21 | 21 | 21 |
| bench2_mut_activity_s00 | 21 | 38 | 38 | 4.819 | 21 | 21 | 21 |
| bench2_pop54_s00 | 21 | 38 | 38 | 4.835 | 21 | 21 | 21 |
| bench2_nr8_nm2_s00 | 21 | 38 | 38 | 5.267 | 21 | 21 | 21 |
| bench2_stag5_s00 | 21 | 38 | 38 | 5.635 | 21 | 21 | 21 |
| bench2_stag3_s00 | 21 | 38 | 38 | 6.490 | 21 | 21 | 21 |
| bench2_pop162_s00 | 21 | 38 | 38 | 6.654 | 19 | 21 | 19 |
| bench2_vois2_s00 | 21 | 38 | 38 | 48.446 | 21 | 0 | 0 |
| bench2_vois3_s00 | 21 | 38 | 38 | 2696.718 | 21 | 0 | 0 |
| bench2_vois4_s00 | 21 | 38 | 38 | 4637.133 | 21 | 0 | 0 |
| bench2_temoin_aleatoire_s00 | 21 | 38 | 42 | 8.872 | 1 | 2 | 0 |
| bench2_temoin_redemarrages_s00 | 21 | 38 | 42 | 9.382 | 1 | 0 | 0 |

## bench_3

Optimum : 16
CPU median CP-SAT 8 threads : 6.880070000000001

| Configuration | N | Min | Median | CPU median | Optimum | Fin sous budget | Optimum sous budget |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench3_alns_s00 | 21 | 16 | 17 | 335.423 | 5 | 0 | 0 |
| bench3_fenetre_k24_s00 | 21 | 16 | 17 | 375.559 | 4 | 0 | 0 |
| bench3_libre_k3_s00 | 21 | 16 | 18 | 461.647 | 1 | 0 | 0 |
| bench3_vois2_dt10_s00 | 21 | 17 | 21 | 3605.118 | 0 | 0 | 0 |
| bench3_vois2_s00 | 21 | 17 | 22 | 2208.118 | 0 | 0 | 0 |
| bench3_libre_k1_s00 | 21 | 23 | 29 | 382.054 | 0 | 0 | 0 |
| bench3_base_prolongee_s00 | 21 | 22 | 30 | 330.686 | 0 | 0 | 0 |
| bench3_base_budget_s00 | 21 | 22 | 30 | 396.006 | 0 | 0 | 0 |
| bench3_modele_dur_s00 | 21 | 22 | 32 | 397.922 | 0 | 0 | 0 |
| bench3_nr8_nm2_s00 | 21 | 21 | 35 | 176.824 | 0 | 0 | 0 |
| bench3_mut_block_boundary_s00 | 21 | 24 | 36 | 108.834 | 0 | 0 | 0 |
| bench3_mut_activity_s00 | 21 | 24 | 36 | 151.032 | 0 | 0 | 0 |
| bench3_dt2p5_s00 | 21 | 28 | 37 | 161.870 | 0 | 0 | 0 |
| bench3_arret_effort_s17 | 4 | 22 | 37.5 | 217.417 | 0 | 0 | 0 |
| bench3_validation_s00 | 21 | 22 | 38 | 139.421 | 0 | 0 | 0 |
| bench3_dt1_s00 | 21 | 23 | 38 | 149.109 | 0 | 0 | 0 |
| bench3_vois2_dt2p5_s00 | 21 | 17 | 39 | 1321.787 | 0 | 0 | 0 |
| bench3_pop6_s00 | 21 | 27 | 39 | 125.851 | 0 | 0 | 0 |
| bench3_stag15_s00 | 21 | 28 | 41 | 140.369 | 0 | 0 | 0 |
| bench3_pop18_s00 | 21 | 28 | 41 | 163.357 | 0 | 0 | 0 |
| bench3_dt10_s00 | 21 | 28 | 41 | 163.949 | 0 | 0 | 0 |
| bench3_stag5_s00 | 21 | 28 | 41 | 222.875 | 0 | 0 | 0 |
| bench3_initial_ls_false_s00 | 21 | 29 | 41 | 136.563 | 0 | 0 | 0 |
| bench3_stag3_s00 | 21 | 34 | 43 | 281.401 | 0 | 0 | 0 |
| bench3_pop54_s00 | 21 | 33 | 50 | 310.365 | 0 | 0 | 0 |
| bench3_pop162_s00 | 21 | 46 | 3000043 | 428.828 | 0 | 0 | 0 |
| bench3_vois3_s00 | 21 | 4000056 | 12000064 | 2865.919 | 0 | 0 | 0 |
| bench3_vois2_dt1_s00 | 21 | 4000048 | 13000048 | 592.524 | 0 | 0 | 0 |
| bench3_vois4_s00 | 21 | 10000050 | 19000079 | 3159.021 | 0 | 0 | 0 |

## bench_4

Optimum : 10
CPU median CP-SAT 8 threads : 10.069721999999999

| Configuration | N | Min | Median | CPU median | Optimum | Fin sous budget | Optimum sous budget |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench4_fenetre_k24_s00 | 7 | 10 | 11 | 1178.601 | 2 | 0 | 0 |
| bench4_candidate_s00 | 21 | 22 | 28 | 2903.610 | 0 | 0 | 0 |
| bench4_economique_effort_s00 | 21 | 14 | 30 | 3080.917 | 0 | 0 | 0 |
| bench4_qualite_s00 | 21 | 24 | 31 | 3187.909 | 0 | 0 | 0 |
| bench4_voisinage_s00 | 21 | 22 | 33 | 1880.401 | 0 | 0 | 0 |
| bench4_libre_k1_s00 | 7 | 25 | 36 | 810.982 | 0 | 0 | 0 |
| bench4_budget_s00 | 21 | 30 | 43 | 154.682 | 0 | 0 | 0 |
| bench4_calibration_s00 | 21 | 26 | 44 | 154.345 | 0 | 0 | 0 |
| bench4_sans_ls_s00 | 21 | 35 | 59 | 152.176 | 0 | 0 | 0 |

## bench_5

Optimum : 267
CPU median CP-SAT 8 threads : 425.0922350000001

| Configuration | N | Min | Median | CPU median | Optimum | Fin sous budget | Optimum sous budget |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench5_fenetre_k24_r1_s00 | 7 | 269 | 271 | 812.367 | 0 | 0 | 0 |
| bench5_fenetre_k24_r2_s00 | 7 | 271 | 276 | 1154.150 | 0 | 0 | 0 |
| bench5_fenetre_k24_r3_s00 | 7 | 273 | 277 | 1189.671 | 0 | 0 | 0 |
