# Croisement temporel à coupe guidée par le coût, et la configuration de bench_4 portée sur bench_5 (étape 10i)

## 1. Question

Le croisement temporel tire sa coupe uniformément. Choisir la coupe selon le coût des parents, pour que l'enfant prenne le meilleur début et la meilleure fin, le rend-il plus efficace ? Proposition de Claude, retenue par Pascal le 2026-12-05.

`guided_cut` : pour l'enfant « début de A, fin de B », la coupe `t` a pour score le coût des périodes de A avant `t` plus celui des périodes de B à partir de `t` (`CostEvaluator.period_costs`). La coupe est tirée parmi les 4 meilleures, avec les coupes à égalité ; chaque enfant a sa propre coupe. Le raccord reste libre : le guidage choisit où l'on coupe, pas combien on casse.

## 2. Protocole

- Serveur, commit `63a7215`, 7 graines (0 à 6) par série.
- bench_4, 400 unités : `bench4_coupe_guidee` contre `bench4_parents_distants` (même configuration avec `temporal_cut` : sans appariement, parents distants à 0,10).
- bench_5, 1 000 unités :
  - `bench5_coupe_guidee_1000` contre sa base `bench5_parents_distants_1000`, la configuration retenue sur bench_4 portée sur bench_5 ;
  - cette base est aussi comparée à `bench5_croisement_temporel_1000` (croisement temporel apparié, sans parents distants), la série du résultat principal.
- Comparaison graine par graine, test de Wilcoxon apparié (loi exacte).

## 3. Résultats

### bench_4

| Budget | Base (`temporal_cut`) | Coupe guidée | Mieux / égal / pire | p |
|---:|---:|---:|---|---:|
| 50 | 13 | 17 | 3 / 0 / 4 | 1 |
| 100 | 11 | 12 | 2 / 1 / 4 | 0,12 |
| 150 | 10 | 11 | 1 / 3 / 3 | 0,5 |
| 200 | 10 | 10 | 2 / 4 / 1 | 1 |
| 400 | 10 | 10 | 0 / 7 / 0 | — |

Les deux séries atteignent l'optimum sur les 7 graines. Effort pour l'atteindre : médiane 184 unités contre 114 pour la base. La coupe guidée est plus lente sur 4 graines et plus rapide sur 3 (p = 0,81).

| Enfants de croisement | Base | Coupe guidée |
|---|---:|---:|
| Distance au parent le plus proche, avant la recherche locale | 0,158 | 0,133 |
| À moins de 0,10 d'un parent | 40 % | 47 % |
| Distance des parents | 0,413 | 0,335 |
| Faisables avant / après la recherche locale | 7 % / 80 % | 8 % / 79 % |
| Gardés par la sélection | 50 % | 51 % |

### bench_5 : la coupe guidée contre sa base

| Budget | Base (`temporal_cut`, sans appariement, parents distants) | Coupe guidée | Mieux / égal / pire | p |
|---:|---:|---:|---|---:|
| 200 | 290 | 286 | 5 / 1 / 1 | 0,25 |
| 400 | 280 | 279 | 4 / 1 / 2 | 0,53 |
| 600 | 275 | 275 | 4 / 0 / 3 | 0,5 |
| 800 | 273 | 273 | 5 / 0 / 2 | 0,45 |
| 1 000 | 273 | 273 | 3 / 2 / 2 | 0,69 |

Le meilleur coût de la coupe guidée est 268 (graine 4), comme le meilleur résultat connu du mémétique ; l'optimum reste 267.

### bench_5 : la configuration de bench_4 contre le croisement temporel apparié

| Budget | Croisement temporel apparié (`bench5_croisement_temporel_1000`) | Sans appariement, parents distants | Mieux / égal / pire | p |
|---:|---:|---:|---|---:|
| 200 | 285 | 290 | 2 / 0 / 5 | 0,3 |
| 400 | 275 | 280 | 1 / 0 / 6 | 0,031 |
| 600 | 272 | 275 | 0 / 1 / 6 | 0,031 |
| 800 | 271 | 273 | 1 / 0 / 6 | 0,047 |
| 1 000 | 270 | 273 | 1 / 1 / 5 | 0,094 |

| Enfants de croisement, bench_5 | Apparié | Sans appariement, parents distants | Coupe guidée |
|---|---:|---:|---:|
| Distance au parent le plus proche, avant la recherche locale | 0,050 | 0,112 | 0,104 |
| Faisables avant la recherche locale | 48 % | 14 % | 14 % |
| Faisables après | 83 % | 90 % | 87 % |
| Gardés par la sélection | 54 % | 45 % | 45 % |
| Générations à 1 000 unités (médiane) | 65 | 38 | — |

## 4. Interprétation

**La coupe guidée ne bat pas le croisement temporel.** Sur bench_4, elle atteint l'optimum plus lentement, sans différence significative. Sur bench_5, elle part un peu plus vite (5 graines sur 7 meilleures à 200 unités) et finit au même niveau. Le risque prévu se voit dans les enfants. En prenant le meilleur début et la meilleure fin, l'enfant ressemble davantage au meilleur parent (47 % à moins de 0,10 d'un parent contre 40 % sur bench_4). La population converge plus vite (distance des parents 0,335 contre 0,413). Le guidage rend une partie de la diversité que la coupe uniforme apportait. C'est le même compromis que pour le raccord propre : rendre le croisement plus « intelligent » rapproche ses enfants de leurs parents, et la recherche y perd.

**La configuration retenue sur bench_4 ne se transporte pas sur bench_5.** Sans appariement et avec des parents distants, bench_5 finit à 273 au lieu de 270 (6 graines sur 7 moins bonnes de 400 à 800 unités, p ≈ 0,03). Les enfants sont deux fois plus loin de leurs parents, presque jamais faisables avant la réparation (14 % contre 48 %), et chacun coûte deux fois plus d'effort (38 générations contre 65 dans le même budget). Sur bench_4, ce coût était payé par une meilleure recherche ; sur bench_5, plus grand, il ne l'est pas dans 1 000 unités. Le point d'équilibre entre distance et réparabilité dépend donc de l'instance : plus loin des parents sur bench_4, plus près sur bench_5.

**Conséquence pour le rapport** : le tableau du résultat principal (`rapport/results.tex`) garde le croisement temporel apparié, qui reste la meilleure configuration sur bench_5. La conclusion de `bench4_croisement_sans_appariement.md` (l'appariement est inutile) vaut pour bench_4 seulement.

Avec 7 graines, ces séries ne détectent que de gros écarts.

## 5. Données

28 résultats dans `experiments/results/2026-12-05/` (`bench4_coupe_guidee_s*`, `bench5_coupe_guidee_1000_s*`, `bench5_parents_distants_1000_s*`), entrées dans l'EXPLOG. Les comparaisons sur 7 graines ont été faites avec les fonctions de `compare_at_budget` (`paired_costs`), la base `bench4_parents_distants` ayant 21 graines. Commandes pour les enfants :

    python -m experiments.analysis.analyze_offspring_distances bench4_parents_distants bench4_coupe_guidee
    python -m experiments.analysis.analyze_offspring_distances bench5_croisement_temporel_1000 bench5_parents_distants_1000 bench5_coupe_guidee_1000
