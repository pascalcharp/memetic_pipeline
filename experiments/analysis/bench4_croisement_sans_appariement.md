# bench_4 : croisement temporel sans appariement des employés (étape 10i)

## 1. Question

Le croisement temporel (`temporal_cut`) apparie d'abord les employés du second parent à ceux du premier (algorithme hongrois), pour que chaque quart soit coupé entre deux quarts semblables. Que vaut-il sans cet appariement (`align = false`) ? L'employé `i` d'un enfant prend alors le début du quart de l'employé `i` d'un parent et la fin de celui de l'employé `i` de l'autre, deux quarts qui n'ont en général rien de commun (D3).

Demande de Pascal, 2026-12-04.

## 2. Protocole

- Série `bench4_croisement_sans_appariement` : 21 graines (0 à 20), serveur, commit `ba5d7ba`, 11 processus.
- Réglages de `bench4_croisement_temporel` sauf `align` : population 18, NR = 3, NM = 12, mutation `shift_start`, voisinages ALNS (mémoire 0,9), recherche libre, arrêt à 400 unités de temps déterministe cumulé (plafond 600 générations).
- La population initiale est la même à graine égale (génération 0 : effort médian 2,6 unités dans les deux séries).
- Comparaison graine par graine (`compare_at_budget`, test de Wilcoxon apparié, loi exacte).

Prédiction sur parents aléatoires (500 paires, bench_4) : 8 % d'enfants faisables avant la recherche locale contre 20 %, et 3,2 quarts cassés par enfant contre 1,9. La recherche locale reçoit donc un plus grand sous-problème, mais l'enfant hérite moins de ses parents.

## 3. Résultats

### Coût dans le budget (médiane, et graines où le levier fait mieux / égal / pire)

| Budget | Avec appariement | Sans appariement | Mieux / égal / pire | p |
|---:|---:|---:|---|---:|
| 50 | 32 | 14 | 14 / 1 / 6 | 0,027 |
| 100 | 18 | 11 | 15 / 1 / 5 | 0,014 |
| 150 | 13 | 11 | 13 / 2 / 6 | 0,034 |
| 200 | 10 | 10 | 8 / 9 / 4 | 0,33 |
| 400 | 10 | 10 | 5 / 14 / 2 | 0,36 |

### Graines à l'optimum (10)

| Budget | Avec appariement | Sans appariement |
|---:|---:|---:|
| 100 | 2 | 6 |
| 150 | 8 | 9 |
| 200 | 12 | 15 |
| 300 | 16 | 18 |
| 400 | 16 | 19 |

À 400 unités, 5 graines atteignent l'optimum sans appariement seulement, et 2 avec appariement seulement (test des signes : p = 0,45). Effort médian pour l'atteindre : 153 unités contre 156 (minimum 52 contre 68). Le pire coût final passe de 17 à 12.

### Ce que font les enfants

| | Avec appariement | Sans appariement |
|---|---:|---:|
| Générations à 400 unités (médiane) | 51 | 23 |
| Enfants de croisement | 6 684 | 3 246 |
| Distance au parent le plus proche, avant la recherche locale | 0,061 | 0,118 |
| Enfants à moins de 0,05 de leur parent le plus proche | 57 % | 37 % |
| Faisables avant la recherche locale | 47 % | 27 % |
| Faisables après | 78 % | 81 % |
| Améliorés par la recherche locale | 62 % | 76 % |
| Gardés par la sélection | 49 % | 48 % |
| Effort par appel sur employés entiers | 1,21 | 2,06 |

Sans appariement, les enfants coûtent plus cher à réparer : deux fois moins de générations dans le même budget. Mais ils sont plus loin de leurs parents, la recherche locale les améliore plus souvent, et ils sont aussi souvent réparés et gardés. Les enfants éloignés (distance ≥ 0,25 au plus proche parent) sont réparés à 80–95 %, contre 45–60 % avec appariement.

## 4. Interprétation

L'appariement ne sert pas le croisement temporel sur bench_4 ; il le freine plutôt. Quand la population converge, l'appariement rend les parents presque identiques employé par employé : plus de la moitié des enfants sont alors des quasi-copies d'un parent (à moins de 0,05), et leur réparation est de l'effort perdu. Sans appariement, la coupe recombine des quarts différents, l'enfant s'éloigne, et le grand sous-problème autour de la coupe laisse la recherche locale reconstruire un bon horaire.

Pour la thèse du rapport (le croisement comme compromis entre la distance aux parents et la réparabilité), c'est une confirmation, mais il faut la nuancer. Le gain du croisement temporel vient du grand sous-problème autour de la coupe, et non de l'héritage de quarts bien appariés. Tant que la recherche locale répare, s'éloigner davantage paie : le point d'équilibre est plus loin des parents que ne le place l'appariement.

Le gain est net au départ (50 à 150 unités, p < 0,05), et moins sûr à la fin (19 graines contre 16 à l'optimum, p = 0,45). Par rapport au témoin CP-SAT monothread (≤ 10 unités pour l'optimum de bench_4), l'effort reste beaucoup plus élevé.

## 5. Données

21 résultats dans `experiments/results/2026-12-04/` (`bench4_croisement_sans_appariement_s*`), entrées dans l'EXPLOG. Commandes :

    python -m experiments.analysis.compare_at_budget bench4_croisement_temporel bench4_croisement_sans_appariement --budgets 50 100 150 200 300 400
    python -m experiments.analysis.analyze_offspring_distances bench4_croisement_temporel bench4_croisement_sans_appariement
    python -m experiments.analysis.analyze_subproblem_sizes bench4_croisement_sans_appariement
