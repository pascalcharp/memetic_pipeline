# Fenêtre temporelle sur bench_4 et bench_5 : essai exploratoire (étape 10k)

**Question.** La fenêtre temporelle (`time_window`), décisive sur bench_3 (`bench3_fenetre.md`), tient-elle sur les deux plus grandes instances ? Et sur bench_5, combien d'employés faut-il libérer pour réparer ?

**Séries** : 7 graines chacune (0 à 6), configuration économique de Mély, recherche libre, arrêt à 1 000 unités de temps déterministe cumulé (plafond 400 générations).

| Série | Voisinage d'amélioration | Réparation |
|---|---|---|
| `bench4_libre_k1` (témoin apparié) | 1 employé entier | 1 employé entier |
| `bench4_fenetre_k24` | fenêtre d'au plus 24 variables | 1 employé entier |
| `bench5_fenetre_k24_r1` | fenêtre d'au plus 24 variables | 1 employé entier |
| `bench5_fenetre_k24_r2` | fenêtre d'au plus 24 variables | 2 employés entiers |
| `bench5_fenetre_k24_r3` | fenêtre d'au plus 24 variables | 3 employés entiers |

**Conditions**
- Serveur `xavier-l.dev`, image Docker `memetic-pipeline-pascal-10k-exp` (Python 3.13.18, MiniZinc 2.10.0), commit `45840ed`, copies propres (`git_dirty` faux), 8 processus, les 30 novembre et 1ᵉʳ décembre 2026.
- **Optima prouvés** : bench_4 = 10, bench_5 = 267.
- Essai exploratoire : 7 graines seulement. Avec 7 graines, la plus petite valeur p possible du test de Wilcoxon est 0,016 (toutes les graines du même côté).

**Outils**
- `python -m experiments.analysis.compare_at_budget BASE LEVIER --budgets 100 300 600 1000 --seeds 7` (option `--seeds` ajoutée pour ces séries de 7 graines) ;
- `python -m experiments.analysis.analyze_subproblem_sizes SÉRIE`.

## Conclusions

1. **Sur bench_4, la fenêtre écrase le témoin, et atteint l'optimum.** Elle gagne sur les 7 graines à chaque budget (p = 0,016, la plus petite valeur possible) :

   | Budget | `libre_k1` : médiane (min–max) | `fenetre_k24` : médiane (min–max) |
   |---:|---|---|
   | 100 | 50 (41–66) | **22** (12–34) |
   | 300 | 40 (35–59) | **13** (10–20) |
   | 1 000 | 36 (25–42) | **11** (10–19) |

   - À 1 000 unités, **2 graines atteignent 10, l'optimum prouvé**, et 6 sur 7 finissent à 12 ou moins.
   - Toutes les graines de la fenêtre passent sous 20 en 119 unités médianes. Aucune graine du témoin n'y arrive, et une seule passe sous 25 (en 960 unités).
   - **Comparaison non appariée aux séries de Mély** (21 graines, au Mac, configurations sans fenêtre) : sa meilleure exécution atteint 22, avec une médiane de 28 pour la configuration candidate et de 31 pour la configuration qualité, en environ 3 200 et 3 600 unités. La fenêtre fait deux fois mieux avec moins du tiers de l'effort.

2. **Le témoin apparié se comporte comme prévu.** Les deux séries ont exactement la même trajectoire jusqu'à ce que la population soit réparée (premier horaire faisable entre 44 et 82 unités, aux mêmes générations) : la fenêtre ne s'active que sur des horaires sans cellule découverte. La différence vient donc entièrement des fenêtres d'amélioration.

3. **Les fenêtres coûtent peu de l'effort total sur bench_4** :

   | Famille | Appels | Part des appels (médiane par graine) | Part de l'effort | Effort par appel | Appels qui améliorent |
   |---|---:|---:|---:|---:|---:|
   | Réparations (1 employé) | 25 627 | 89 % | 88 % | 0,24 unité | 86 % |
   | Fenêtres | 3 197 | 11 % | 12 % | 0,27 unité | 23 % |

   Sur bench_3, les fenêtres prenaient 42 % de l'effort à 0,58 unité par appel. Sur bench_4, elles coûtent à peine plus qu'une réparation.

4. **Sur bench_5, réparer par 1 employé est le meilleur choix**, contrairement à ce que la fumée laissait craindre :

   | Budget | `r1` : médiane (min–max) | `r2` | `r3` |
   |---:|---|---|---|
   | 300 | **281** (275–288) | aucun horaire faisable | 317 (290–infaisable) |
   | 600 | **274** (272–282) | 291 (277–327) | 287 (281–300) |
   | 1 000 | **271** (269–281) | 277 (271–295) | 277 (275–281) |

   - `r1` gagne 7 graines sur 7 à 600 unités, et 6 sur 7 à 1 000 (p = 0,078 contre `r2`, 0,062 contre `r3`).
   - La meilleure exécution finit à **269, à 2 de l'optimum prouvé**.
   - **Pourquoi** : une réparation par 2 ou 3 employés coûte 2,7 ou 4,9 unités par appel, contre 0,49 pour 1 employé. La génération 0 consomme à elle seule 90 unités (environ 19 pour `r1`), et il ne reste que 22 générations (`r2`) ou 11 (`r3`) dans le budget, contre 90 pour `r1`. Les gros voisinages réparent mieux à chaque appel (96 % et 99 % des appels améliorent, contre 81 %), mais ils tuent l'évolution, comme `libre_k3` sur bench_3.
   - **La fumée était trop courte.** Dans la fumée de 300 unités, la graine 0 gardait une cellule sans personne. Avec 1 000 unités, `r1` trouve un premier horaire faisable entre 121 et 191 unités (155 en médiane). La sélection finit par garder les réparations partielles, d'une génération à l'autre.

5. **Les fenêtres coûtent plus cher sur bench_5** : 1,34 unité par appel avec `r1` (5 activités), et 27 % de l'effort pour 13 % des appels ; elles améliorent 36 % du temps.

## Calibration de la réparation sur bench_5

Suite de `bench34_calibration_reparation.md`, avec la même méthode :
- `python -m experiments.drivers.calibrate_window --mode repair --instance bench_5 --source-glob '*/bench5_fenetre_k24_r*_s*.json'`, au commit `2b1839d`, au Mac, le 2026-12-01 ;
- sources : les meilleurs horaires des 21 exécutions de bench_5 ci-dessus ; 113 horaires de départ avec des cellules découvertes (50 mutants, 63 enfants) ;
- un appel par cas, en recherche libre, à 5 unités par appel ;
- données : `experiments/results/2026-12-01/bench5_calibration_reparation.json`.

| Libération | Appels | Variables (moyenne) | Réparés | Cellules couvertes par appel | Temps moyen | Au plafond | Cellules couvertes par unité |
|---|---|---|---|---|---|---|---|
| k=1 | 113 | 9.0 | 11 | 8.87 | 0.431 | 0% | 20.57 |
| k=2 | 113 | 18.0 | 33 | 15.04 | 2.330 | 12% | 6.45 |
| k=3 | 113 | 27.0 | 55 | 17.05 | 4.775 | 88% | 3.57 |
| r=6 | 56 | 5.4 | 3 | 4.57 | 0.023 | 0% | 198.99 |
| r=8 | 107 | 7.4 | 7 | 6.79 | 0.043 | 0% | 157.94 |
| r=12 | 113 | 11.0 | 9 | 8.04 | 0.177 | 0% | 45.52 |
| r=16 | 113 | 14.8 | 9 | 8.78 | 0.666 | 0% | 13.17 |
| r=20 | 113 | 18.9 | 10 | 9.37 | 1.845 | 2% | 5.08 |
| r=24 | 113 | 23.1 | 12 | 10.20 | 2.592 | 9% | 3.94 |

Horaires réparés en un seul appel :

| Libération | Mutants (environ 3 cellules découvertes en médiane) | Enfants (environ 30) |
|---|---|---|
| 3 employés | 31 / 50 | 24 / 63 |
| 2 employés | 24 / 50 | 9 / 63 |
| 1 employé | 11 / 50 | 0 / 63 |
| fenêtre ciblée, cible 24 | 11 / 50 | 1 / 63 |
| fenêtre ciblée, cible 16 | 9 / 50 | 0 / 63 |
| fenêtre ciblée, cible 8 | 7 / 50 | 0 / 57 |

**Conclusions**
1. **La fenêtre ciblée de cible 8 reste de loin la plus rentable** : 158 cellules couvertes par unité d'effort, contre 21 pour 1 employé entier.
2. **Sur bench_5, la cible 16 ne vaut plus la peine** : elle coûte 0,67 unité par appel, plus qu'un employé entier (0,43), pour autant de cellules couvertes (8,8 contre 8,9). Sur bench_3 et bench_4, elle coûtait 0,07 à 0,11 unité. Avec 5 activités, le coût d'une fenêtre croît beaucoup plus vite avec sa taille.
3. **Les gros voisinages réparent mieux, mais plafonnent** : 3 employés réparent 55 horaires sur 113, mais 88 % des appels atteignent le plafond de 5 unités. C'est ce que l'essai a montré au niveau de la population : `r3` n'a fait que 11 générations.
4. Pour l'ALNS sur bench_5, le portefeuille de réparation par défaut (cibles 8 et 16, 1 employé) convient, mais la cible 16 devrait y perdre son poids. Ça ne marche que si la récompense mesure vraiment le gain par unité d'effort (voir le défaut décrit dans `bench3_alns.md`). Une variante à essayer : réparation par la cible 8 et 1 employé seulement.

## Conséquences

- La fenêtre temporelle est le levier de l'étape 10k sur les trois instances mesurées : bench_3, bench_4 et bench_5.
- bench_4 est l'instance la plus parlante pour une série de 21 graines : l'écart avec la campagne de Mély est énorme, et l'optimum est atteint.
- Sur bench_5, l'essai confirme l'orientation de l'ALNS : des réparations bon marché, et pas de gros voisinages systématiques. La série ALNS sur bench_5 se compare naturellement à `r1`.
- Le budget de 1 000 unités ne suffit pas encore à bench_5 : les trajectoires de `r1` descendent toujours à la fin (274 à 600 unités, 271 à 1 000).

## Limites

- 7 graines : les valeurs p sont des ordres de grandeur, pas des preuves. La plus petite possible est 0,016.
- La comparaison avec Mély n'est pas appariée : 21 graines contre 7, au Mac contre au serveur, sans recherche libre.
- Le classement en familles se fait par la taille des libérations : une fenêtre de 9 ou 18 variables exactement serait comptée parmi les réparations.

## Tableaux

### bench_4, par graine

| Graine | `libre_k1` à 100 / 300 / 1 000 | `fenetre_k24` à 100 / 300 / 1 000 |
|---:|---|---|
| 0 | 50 / 40 / 25 | 16 / 10 / 10 |
| 1 | 50 / 39 / 36 | 33 / 13 / 11 |
| 2 | 41 / 41 / 38 | 14 / 13 / 11 |
| 3 | 59 / 59 / 30 | 22 / 19 / 11 |
| 4 | 52 / 44 / 42 | 34 / 20 / 19 |
| 5 | 47 / 35 / 31 | 12 / 10 / 10 |
| 6 | 66 / 40 / 36 | 27 / 20 / 12 |

### bench_4, générations dans le budget (médiane, min–max)

| Budget | `libre_k1` | `fenetre_k24` |
|---:|---:|---:|
| 100 | 29 (25–31) | 21 (19–26) |
| 300 | 82 (73–98) | 65 (62–74) |
| 1 000 | 250 (233–286) | 212 (207–224) |

### bench_5, premier horaire faisable (effort, génération)

| Graine | `r1` | `r2` | `r3` |
|---:|---|---|---|
| 0 | 187 (g 20) | 370 (g 4) | 358 (g 3) |
| 1 | 155 (g 14) | 418 (g 5) | 269 (g 2) |
| 2 | 153 (g 13) | 580 (g 7) | 269 (g 2) |
| 3 | 134 (g 11) | 412 (g 5) | 267 (g 2) |
| 4 | 179 (g 18) | 368 (g 4) | 268 (g 2) |
| 5 | 191 (g 17) | 379 (g 4) | 270 (g 2) |
| 6 | 121 (g 9) | 308 (g 3) | 180 (g 1) |

### bench_5, coûts finaux (1 000 unités) et générations

| Graine | `r1` | `r2` | `r3` |
|---:|---|---|---|
| 0 | 269 (91 g) | 271 (20 g) | 277 (12 g) |
| 1 | 271 (101 g) | 275 (24 g) | 273 (12 g) |
| 2 | 274 (81 g) | 292 (17 g) | 276 (12 g) |
| 3 | 281 (82 g) | 276 (23 g) | 278 (12 g) |
| 4 | 272 (92 g) | 278 (23 g) | 275 (12 g) |
| 5 | 270 (88 g) | 277 (22 g) | 277 (12 g) |
| 6 | 270 (95 g) | 274 (23 g) | 280 (12 g) |
