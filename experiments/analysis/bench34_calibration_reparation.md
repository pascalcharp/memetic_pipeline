# Calibration de la cible de réparation sur bench_3 et bench_4 (étape 10k, stratégie hybride)

**But.** Choisir la cible des fenêtres de réparation centrées sur une cellule découverte (`time_window` avec `repair = "targeted_window"`). Sur bench_5, dans la fumée de la graine 0, ces fenêtres de 24 variables coûtaient 2,3 unités par appel : il ne restait que 7 générations dans 300 unités.

**Méthode**
- `python -m experiments.drivers.calibrate_window --mode repair --instance bench_N --source-glob MOTIF`, au commit `7c90b44`, au Mac, le 2026-11-30.
- **Sources**, les meilleurs horaires de deux séries :
  - bench_3 : `bench3_base_budget`, 21 graines ;
  - bench_4 : `bench4_candidate` de Mély, 21 graines.
- **Horaires de départ** : pour chaque source, 3 mutants (`ShiftStartMutation`) et 3 enfants (`UniformGeneCrossover` avec une source tirée au hasard). On ne garde que ceux qui ont des cellules découvertes et aucune violation structurelle : 98 horaires sur bench_3, 110 sur bench_4.
- **Libérations**, pour chaque horaire :
  - on tire une cellule découverte, puis on libère la plus grande fenêtre centrée sur elle pour chaque cible (6, 8, 12, 16, 20, 24 ; étiquettes `r=`). La même cellule sert à toutes les cibles d'un horaire ;
  - témoins : 1, 2 ou 3 employés entiers (`k=`).
- Un appel par cas, en recherche libre, à 5 unités par appel.
- « Cellule découverte » : une cellule qui vaut 10⁶ dans le coût, soit parce que personne n'y travaille alors que la demande est non nulle, soit parce qu'elle est sous-couverte avec un sous-coût quasi dur.
- **Données** :
  - `experiments/results/2026-11-30/bench3_calibration_reparation.json` ;
  - `experiments/results/2026-11-30/bench4_calibration_reparation.json`.
- Tableaux : `python -m experiments.analysis.analyze_window_calibration FICHIER`.

## Conclusions

1. **Par unité d'effort, les petites fenêtres ciblées l'emportent de loin.** Sur bench_4, une fenêtre de cible 8 couvre 564 cellules par unité d'effort, contre 67 pour 1 employé entier et 10 pour 3 employés. Aucune fenêtre ciblée n'atteint le plafond.
2. **Le coût croît vite avec la cible, la couverture lentement.** Une cible de 16 couvre plus de 80 % des cellules d'une cible de 24 (83 % et 82 %), pour une petite fraction de son effort :

   | Instance | Cible 16 : cellules, temps | Cible 24 : cellules, temps | Effort de la cible 16 |
   |---|---|---|---|
   | bench_3 | 11,6 cellules, 0,11 unité | 13,9 cellules, 1,5 unité | 7 % |
   | bench_4 | 14,1 cellules, 0,07 unité | 17,1 cellules, 0,47 unité | 15 % |

3. **Une réparation complète en un seul appel demande des employés entiers.** Une fenêtre ne couvre que les cellules autour de son centre, alors que celles d'un enfant sont dispersées : en médiane, un enfant a 28 cellules découvertes sur bench_3 et 49 sur bench_4. Un mutant n'en a que 6 sur les deux instances. Horaires réparés en un seul appel :

   | Libération | bench_3, mutants | bench_3, enfants | bench_4, mutants | bench_4, enfants |
   |---|---|---|---|---|
   | 3 employés | 30 / 39 | 48 / 59 | 19 / 47 | 12 / 63 |
   | 2 employés | 21 / 39 | 20 / 59 | 11 / 47 | 2 / 63 |
   | 1 employé | 4 / 39 | 6 / 59 | 8 / 47 | 0 / 63 |
   | fenêtre ciblée, cible 24 | 16 / 39 | 8 / 59 | 5 / 47 | 0 / 63 |

## Décisions

- **Cible de réparation par défaut : 16** (`NeighborhoodDefaults.REPAIR_TARGET_VARIABLES`). C'est le meilleur compromis entre les cellules couvertes et l'effort.
- **Le compromis entre couverture bon marché et réparation complète coûteuse revient à l'ALNS** (stratégie hybride, étape 2). Un appel isolé ne dit pas tout : dans la fumée de bench_5, la réparation ciblée l'a emporté au niveau de la population, parce que la sélection garde les meilleures réparations partielles d'une génération à l'autre. Portefeuille proposé : fenêtres ciblées de cibles 8 et 16, et 1, 2 ou 3 employés entiers.
- **Un plancher de probabilité par voisinage est nécessaire dans l'ALNS.** Avec une récompense en gain par unité d'effort, les toutes petites fenêtres domineraient : chaque cellule couverte vaut 10⁶, pour 0,02 unité d'effort. Les réparations complètes doivent rester dans le jeu.

## Limites

- Un appel isolé par cas : la dynamique de la population n'est pas mesurée.
- Les horaires de départ dérivent de bons horaires, comme en fin de recherche. Au début, les individus ont plus de cellules découvertes.
- bench_5 manque : la calibration attend les meilleurs horaires de l'essai en cours sur le serveur. Ses fenêtres pourraient coûter plus cher, avec 5 activités.

## Tableaux

### bench_3

| Libération | Appels | Variables (moyenne) | Réparés | Cellules couvertes par appel | Temps moyen | Au plafond | Cellules couvertes par unité |
|---|---|---|---|---|---|---|---|
| k=1 | 98 | 9.0 | 10 | 13.06 | 0.161 | 0% | 81.05 |
| k=2 | 98 | 18.0 | 41 | 18.38 | 0.590 | 0% | 31.16 |
| k=3 | 98 | 27.0 | 78 | 19.99 | 3.486 | 53% | 5.74 |
| r=6 | 94 | 5.3 | 10 | 8.20 | 0.007 | 0% | 1161.97 |
| r=8 | 98 | 6.9 | 11 | 8.82 | 0.011 | 0% | 808.01 |
| r=12 | 98 | 11.0 | 12 | 10.13 | 0.031 | 0% | 324.84 |
| r=16 | 98 | 15.4 | 16 | 11.56 | 0.106 | 0% | 108.66 |
| r=20 | 98 | 19.4 | 21 | 12.94 | 0.500 | 0% | 25.87 |
| r=24 | 98 | 23.2 | 24 | 13.91 | 1.534 | 0% | 9.07 |

### bench_4

| Libération | Appels | Variables (moyenne) | Réparés | Cellules couvertes par appel | Temps moyen | Au plafond | Cellules couvertes par unité |
|---|---|---|---|---|---|---|---|
| k=1 | 110 | 9.0 | 8 | 15.07 | 0.223 | 0% | 67.49 |
| k=2 | 110 | 18.0 | 13 | 23.71 | 1.091 | 2% | 21.74 |
| k=3 | 110 | 27.0 | 31 | 27.62 | 2.790 | 25% | 9.90 |
| r=6 | 68 | 5.6 | 0 | 10.59 | 0.025 | 0% | 431.16 |
| r=8 | 107 | 7.2 | 1 | 10.71 | 0.019 | 0% | 564.14 |
| r=12 | 110 | 10.9 | 3 | 12.18 | 0.032 | 0% | 379.49 |
| r=16 | 110 | 14.8 | 3 | 14.08 | 0.069 | 0% | 204.30 |
| r=20 | 110 | 19.2 | 3 | 15.71 | 0.165 | 0% | 95.13 |
| r=24 | 110 | 23.2 | 5 | 17.09 | 0.469 | 0% | 36.43 |
