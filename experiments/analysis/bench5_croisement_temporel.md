# Croisement temporel à une et deux coupes sur bench_5 (étape 10i, série allégée)

**Date** : 2026-12-02. **Séries** : `bench5_croisement_deux_points` (`temporal_cut`, `cut_count` = 2), `bench5_croisement_temporel` (une coupe), `bench5_sans_croisement` (NR = 0, NM = 18) ; 7 graines (0 à 6) chacune, une vague de 21 exécutions en 23 minutes ; serveur, commit `036aea8`.

**Réglages** : protocole allégé (population 18, NR = 3, NM = 12, mutation `shift_start`, ALNS à λ = 0,9, recherche libre), arrêt à 400 unités. **Référence `uniform_gene`** : `bench5_alns_m09` (série 10k, mêmes réglages, graines 0 à 6, 1 000 unités, tronquée à 400 ; seul le plafond de générations diffère, 800 au lieu de 600, sans effet à 400 unités).

**Pourquoi bench_5** : sur bench_4, `temporal_cut` atteint déjà l'optimum (10) ; bench_5 (optimum prouvé 267) n'est jamais résolu à l'optimum par les séries passées et doit départager les variantes.

## Coût dans le budget (médiane sur 7 graines)

| Budget | `uniform_gene` | Sans croisement | `temporal_cut`, une coupe | `temporal_cut`, deux coupes |
|---:|---:|---:|---:|---:|
| 100 | **291** | 289 | 317 | 324 |
| 200 | **276** | 277 | 285 | 292 |
| 300 | **274** | 277 | 276 | 281 |
| 400 | **273** | 277 | 275 | 277 |

| Comparaison (400 unités) | Graines gagnées / égales / perdues par la seconde | p (Wilcoxon) |
|---|---|---:|
| sans croisement → une coupe | 6 / 0 / 1 | 0,078 |
| sans croisement → deux coupes | 3 / 2 / 2 | 0,62 |
| une coupe → deux coupes | 1 / 1 / 5 | 0,19 |
| `uniform_gene` → une coupe | 2 / 0 / 5 | 0,42 |
| `uniform_gene` → sans croisement | 1 / 1 / 5 | 0,062 |

Sur 7 graines, aucun écart n'est significatif à 400 unités. Les tendances :

1. **Le croisement temporel démarre lentement, puis rattrape.** À 100 unités, il est nettement derrière (317 contre 289, p = 0,016). À 400 unités, il passe devant la série sans croisement sur 6 graines sur 7. Comme sur bench_4.
2. **Il est encore dans sa première époque à 400 unités.** 27 générations en médiane (contre 108 sans croisement), aucun restart, et le coût baisse encore entre 300 et 400 unités (276 → 275), alors que la série sans croisement est arrêtée à 277 depuis 300 unités. 400 unités sont trop courtes pour juger le croisement temporel sur bench_5.
3. **La deuxième coupe n'aide pas.** Les deux coupes sont derrière la coupe unique à tous les budgets (5 graines sur 7 à 400 unités, p = 0,19). Chaque enfant coûte un peu plus (2,31 unités contre 1,92), et un peu moins d'enfants sont réparés (70 % contre 83 %).
4. **Sur bench_5, `uniform_gene` est le meilleur à 400 unités** (273), contrairement à bench_4, où il perdait contre la série sans croisement. Ses 7 graines finissaient entre 268 et 274 à 1 000 unités.

## Recherche locale

| Série | Variables libérées, enfant du croisement | Effort par enfant | Part de l'effort des croisements | Enfants faisables après |
|---|---:|---:|---:|---:|
| `uniform_gene` | 10 | 0,24 | 37 % | 39 % |
| une coupe | 21 | 1,92 | 74 % | 83 % |
| deux coupes | 22 | 2,31 | 78 % | 70 % |
| (mutant, sans croisement) | 10 | 0,19 | — | 35 % |

Même mécanisme que sur bench_4 : les quarts cassés à la coupe donnent un grand sous-problème, et la réparation réussit bien. Mais bench_5 est plus difficile : chaque enfant coûte plus cher, et le croisement temporel ne fait que 27 générations dans le budget.

## Conséquences

- La série ne tranche pas sur bench_5 : 7 graines et 400 unités sont trop peu pour un croisement qui démarre lentement. Le complément utile serait **1 000 unités** pour `temporal_cut` à une coupe et pour la série sans croisement. `uniform_gene` y existe déjà (`bench5_alns_m09`).
- La variante à deux coupes peut être mise de côté : aucun signe qu'elle fasse mieux que la coupe unique, sur aucune des deux instances testées.

## Limites

- 7 graines par série : seuls des écarts larges seraient détectés.
- `bench5_alns_m09` a été exécutée la veille (commit `b3ba741`), dans une vague de 7 exécutions au lieu de 21 ; le temps déterministe ne dépend pas de la charge de la machine.
