# Calibration de la fenêtre temporelle sur bench_3 (étape 10k)

**But.** Mesurer l'effort et la réussite d'un appel au `LocalSolver` selon la taille du sous-problème (nombre de variables libérées), avant d'écrire `TimeWindowNeighborhood`. Il s'agit d'en tirer la cible K et la limite par appel.

**Méthode** (`experiments/drivers/calibrate_window.py`, commit `c19af4d`, Mac, 2026-11-29)
- **Horaires de départ** : les 21 meilleurs horaires de `bench3_base_budget`, sous trois formes :
  - `optimum` : l'horaire lui-même, qui est un optimum local pour le voisinage d'un employé ;
  - `mutant` : l'horaire après une `ShiftStartMutation` ;
  - `enfant` : le premier enfant d'un `UniformGeneCrossover` avec l'horaire de la graine suivante.
- **Libérations**, pour chaque horaire :
  - des fenêtres de largeur 2, 3, 4, 6, 8, 10, 12, 16, 20, 24 et 30 périodes, placées au hasard selon le design de TASKS.md. Une fenêtre libère, chez tous les employés, les jalons qui tombent dedans et les activités des blocs qui la chevauchent ;
  - comme témoins, des employés entiers : k = 1, 2 et 3, soit 9, 18 et 27 variables.
- **Résolution** : 882 appels, un par cas, par CP-SAT en recherche libre, avec le modèle assoupli, à 5 unités de temps déterministe par appel. Les résultats sont reproductibles : une seconde exécution a donné exactement les mêmes issues, coûts et temps.
- **Données** : `experiments/results/2026-11-29/bench3_calibration_fenetre.json`. Les tableaux ci-dessous viennent de `python -m experiments.analysis.analyze_window_calibration` appliqué à ce fichier.

## Conclusions

1. **Une fenêtre coûte beaucoup moins cher que des employés entiers de même taille.** Jusqu'à 28 variables, la fenêtre est toujours prouvée optimale avant le plafond :
   - temps médian de 0,08 unité pour 17 à 20 variables, et de 1,1 pour 25 à 28 ;
   - avec 3 employés entiers (27 variables), le temps médian est de 5,0, et 62 % des appels atteignent le plafond sur les optimums ;
   - au-delà de 28 variables, 24 % des fenêtres atteignent le plafond.

   Le chiffre de 22 unités pour 30 variables, noté plus tôt, venait d'une recherche fixe et d'une libération éparse (les pauses et le dîner de tous les employés).
2. **Sur les horaires sans cellule découverte, la fenêtre trouve plus de gain pour moins d'effort.**

   | Libération | Gain moyen par appel | Effort |
   |---|---|---|
   | fenêtre, 10 à 12 variables | 1,3 | 0,01 unité |
   | fenêtre, 25 à 28 variables | 7,1 | 1,6 unité |
   | 1 employé entier | 0,03 | — |
   | 3 employés entiers | 3,6 | 3,4 unités |

   Une petite fenêtre suffit à sortir des optimums locaux du voisinage d'un employé.
3. **Une fenêtre ne répare presque pas.** Elle ne peut couvrir que les cellules qui tombent dedans : seulement 6 horaires sur 362 se retrouvent sans cellule découverte. Les employés entiers réparent : 24 horaires sur 33 avec k = 3, 12 avec k = 2, 2 avec k = 1. Les horaires de départ à réparer ont environ 22 cellules découvertes.

## Ce qu'on en tire pour `TimeWindowNeighborhood`

- **Cible K = 24 variables au départ**, avec la limite actuelle de 5 unités par appel. Elle reste sous le seuil de 28 où le plafond commence à mordre. On pourra essayer ensuite K = 16 et K = 28.
- **Repli par la couverture** (proposition) : libérer des employés entiers si l'horaire a des cellules découvertes, et une fenêtre sinon. Sans ce repli, la fenêtre perdrait les réparations de l'initialisation et des enfants.

## Limites

- Une seule position de fenêtre par cas, et un seul appel par cas.
- Uniquement bench_3, au Mac.
- Les optimums de départ viennent d'un voisinage d'un employé (k = 1) : tout autre voisinage y est avantagé, et k = 1 n'y trouve presque rien par construction.
- « Cellule découverte » : une cellule qui vaut 10⁶ dans le coût total, soit parce que personne n'y travaille alors que la demande est non nulle, soit parce qu'elle est sous-couverte avec un sous-coût quasi dur. On les compte par division entière du coût total.

## Tableaux

### Effort et issue : fenêtres, optimum

| Variables | Appels | Prouvés optimaux | Améliorés | Au plafond | Temps médian | Temps moyen |
|---|---|---|---|---|---|---|
| 1-4 | 28 | 100% | 0% | 0% | 0.000 | 0.000 |
| 5-8 | 66 | 100% | 2% | 0% | 0.000 | 0.004 |
| 9 | 13 | 100% | 15% | 0% | 0.001 | 0.003 |
| 10-12 | 30 | 100% | 33% | 0% | 0.002 | 0.013 |
| 13-16 | 35 | 100% | 46% | 0% | 0.018 | 0.035 |
| 17-20 | 19 | 100% | 84% | 0% | 0.099 | 0.134 |
| 21-24 | 12 | 100% | 92% | 0% | 0.379 | 0.594 |
| 25-28 | 14 | 100% | 100% | 0% | 1.094 | 1.599 |
| 29-40 | 14 | 79% | 100% | 21% | 3.789 | 3.433 |

### Effort et issue : employés entiers, optimum

| Variables | Appels | Prouvés optimaux | Améliorés | Au plafond | Temps médian | Temps moyen |
|---|---|---|---|---|---|---|
| 9 | 21 | 100% | 0% | 0% | 0.001 | 0.010 |
| 17-20 | 21 | 100% | 43% | 0% | 0.375 | 0.386 |
| 25-28 | 21 | 38% | 67% | 62% | 5.000 | 3.504 |

### Effort et issue : fenêtres, mutant

| Variables | Appels | Prouvés optimaux | Améliorés | Au plafond | Temps médian | Temps moyen |
|---|---|---|---|---|---|---|
| 0 | 1 | 100% | 0% | 0% | 0.000 | 0.000 |
| 1-4 | 31 | 100% | 0% | 0% | 0.000 | 0.007 |
| 5-8 | 47 | 100% | 32% | 0% | 0.000 | 0.002 |
| 9 | 15 | 100% | 67% | 0% | 0.004 | 0.015 |
| 10-12 | 32 | 100% | 56% | 0% | 0.002 | 0.016 |
| 13-16 | 35 | 100% | 63% | 0% | 0.022 | 0.053 |
| 17-20 | 17 | 100% | 82% | 0% | 0.074 | 0.157 |
| 21-24 | 18 | 100% | 94% | 0% | 0.513 | 1.054 |
| 25-28 | 18 | 100% | 94% | 0% | 1.141 | 1.715 |
| 29-40 | 16 | 69% | 100% | 31% | 3.941 | 4.151 |

### Effort et issue : employés entiers, mutant

| Variables | Appels | Prouvés optimaux | Améliorés | Au plafond | Temps médian | Temps moyen |
|---|---|---|---|---|---|---|
| 9 | 21 | 100% | 52% | 0% | 0.101 | 0.113 |
| 17-20 | 21 | 100% | 67% | 0% | 0.551 | 0.501 |
| 25-28 | 21 | 48% | 95% | 52% | 5.000 | 3.563 |

### Effort et issue : fenêtres, enfant

| Variables | Appels | Prouvés optimaux | Améliorés | Au plafond | Temps médian | Temps moyen |
|---|---|---|---|---|---|---|
| 0 | 1 | 100% | 0% | 0% | 0.000 | 0.000 |
| 1-4 | 40 | 100% | 55% | 0% | 0.000 | 0.006 |
| 5-8 | 60 | 100% | 88% | 0% | 0.003 | 0.011 |
| 9 | 9 | 100% | 100% | 0% | 0.013 | 0.015 |
| 10-12 | 26 | 100% | 100% | 0% | 0.016 | 0.027 |
| 13-16 | 36 | 100% | 100% | 0% | 0.024 | 0.044 |
| 17-20 | 28 | 100% | 100% | 0% | 0.076 | 0.217 |
| 21-24 | 9 | 100% | 100% | 0% | 1.197 | 1.626 |
| 25-28 | 10 | 100% | 100% | 0% | 1.035 | 1.660 |
| 29-40 | 12 | 83% | 100% | 17% | 3.929 | 3.600 |

### Effort et issue : employés entiers, enfant

| Variables | Appels | Prouvés optimaux | Améliorés | Au plafond | Temps médian | Temps moyen |
|---|---|---|---|---|---|---|
| 9 | 21 | 100% | 100% | 0% | 0.164 | 0.157 |
| 17-20 | 21 | 100% | 100% | 0% | 0.559 | 0.688 |
| 25-28 | 21 | 71% | 100% | 29% | 3.132 | 3.101 |

### Amélioration (départ sans cellule découverte) : fenêtres

| Variables | Appels | Gain moyen | Gain maximal | Temps moyen |
|---|---|---|---|---|
| 1-4 | 41 | 0.00 | 0 | 0.000 |
| 5-8 | 87 | 0.02 | 1 | 0.003 |
| 9 | 18 | 0.78 | 8 | 0.003 |
| 10-12 | 44 | 1.32 | 14 | 0.012 |
| 13-16 | 53 | 1.66 | 11 | 0.037 |
| 17-20 | 28 | 3.07 | 13 | 0.115 |
| 21-24 | 19 | 5.32 | 16 | 0.740 |
| 25-28 | 20 | 7.10 | 22 | 1.619 |
| 29-40 | 20 | 7.40 | 25 | 3.559 |

### Amélioration (départ sans cellule découverte) : employés entiers

| Variables | Appels | Gain moyen | Gain maximal | Temps moyen |
|---|---|---|---|---|
| 9 | 30 | 0.03 | 1 | 0.012 |
| 17-20 | 30 | 1.03 | 6 | 0.399 |
| 25-28 | 30 | 3.57 | 18 | 3.397 |

### Réparation (départ avec cellules découvertes) : fenêtres

| Variables | Appels | Cellules au départ | Réparés | Cellules couvertes par appel |
|---|---|---|---|---|
| 0 | 2 | 22.0 | 0 | 0.00 |
| 1-4 | 58 | 22.9 | 0 | 2.64 |
| 5-8 | 86 | 21.1 | 0 | 5.08 |
| 9 | 19 | 18.4 | 0 | 7.11 |
| 10-12 | 44 | 21.1 | 0 | 6.98 |
| 13-16 | 53 | 23.8 | 0 | 9.00 |
| 17-20 | 36 | 26.1 | 0 | 12.14 |
| 21-24 | 20 | 19.9 | 2 | 11.65 |
| 25-28 | 22 | 15.6 | 2 | 8.91 |
| 29-40 | 22 | 21.1 | 2 | 14.82 |

### Réparation (départ avec cellules découvertes) : employés entiers

| Variables | Appels | Cellules au départ | Réparés | Cellules couvertes par appel |
|---|---|---|---|---|
| 9 | 33 | 21.7 | 2 | 13.55 |
| 17-20 | 33 | 21.7 | 12 | 19.03 |
| 25-28 | 33 | 21.7 | 24 | 21.00 |
