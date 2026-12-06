# Ratio croisements/mutations avec le croisement temporel (étape 10i)

## 1. Question

Le rejeu des graines du GA seul (DEVLOG, 2026-12-06) montre que le croisement produit le premier horaire faisable
8 fois sur 9. Or le ratio NR/NM = 3/12 de toutes les séries `temporal_cut` vient des essais de Mély (bench_2 à
bench_4, `synthese_bench2_bench3.md`, `bench4_ratio.md`), faits avec `uniform_gene`, un croisement que la série sans
croisement bat. Ce ratio n'avait jamais été validé pour le croisement temporel. Question de Pascal : exploite-t-on
assez notre meilleur outil ?

## 2. Protocole

- Séries : `bench4_ratio_temporel_{6_6,8_2}` (400 unités de temps déterministe) et
  `bench5_ratio_temporel_{6_6,8_2}_1000` (1 000 unités), 7 graines (0 à 6), serveur, commit `b02c337`.
- Références 3/12, mêmes graines et mêmes réglages : `bench4_croisement_temporel` et
  `bench5_croisement_temporel_1000`.
- 2·NR + NM = 18 enfants par génération ; part des enfants issus d'un croisement : 1/3 (3/12), 2/3 (6/6), 8/9 (8/2).
- Comparaison à effort égal (temps déterministe cumulé) ; test des rangs signés de Wilcoxon apparié, exact,
  bilatéral (`analyze_random_witness.wilcoxon_signed_rank`).
- Aucune exécution n'atteint le plafond de générations.

Ce protocole fait varier la part des croisements, pas le nombre d'enfants par génération à part constante
(second levier, non testé ici).

## 3. Résultats

### bench_4 (optimum 10), meilleur coût, médiane sur 7 graines

| Ratio NR/NM | 100 unités | 200 | 300 | 400 | Graines à l'optimum | Générations |
|---|---:|---:|---:|---:|---:|---:|
| 3/12 (référence) | 17 | **10** | **10** | **10** | **5/7** | 36 à 66 |
| 6/6 | 28 | 15 | 12 | 11 | 3/7 | 19 à 46 |
| 8/2 | 27 | 19 | 14 | 12 | 3/7 | 17 à 39 |

- 6/6 contre 3/12 : pire sur 7 graines sur 7 à 100 unités (p = 0,016), sur 6 à 200 unités (p = 0,031) ; écart non
  significatif à 300 et 400 unités (p = 0,38 et 1,0).
- 8/2 contre 3/12 : pire sur 6 graines à 100 unités (p = 0,031), sur 6 sur 7 à 200 unités (p = 0,047) ; non
  significatif à 300 et 400 unités.
- Effort jusqu'à l'optimum (censuré à 420 unités) : 3/12 l'atteint en 68 à 181 unités ; 6/6 en 223 à 378, 8/2 en
  210 à 389. Plus lent dans 5 paires sur 5 (6/6, p = 0,063) et 5 sur 6 (8/2, p = 0,094).

### bench_5 (optimum 267), meilleur coût, médiane sur 7 graines

| Ratio NR/NM | 250 unités | 500 | 750 | 1 000 | Générations |
|---|---:|---:|---:|---:|---:|
| 3/12 (référence) | **278** | **273** | 271 | **270** | 64 à 71 |
| 6/6 | 292 | 276 | 271 | 271 | 35 à 54 |
| 8/2 | 292 | 279 | 273 | 273 | 26 à 40 |

- 6/6 et 8/2 contre 3/12 : pires sur 7 graines sur 7 à 250 et à 500 unités (p = 0,016 chaque fois).
- À 750 et 1 000 unités, 6/6 rejoint la référence (3 graines mieux, 3 moins bien ; p = 0,94 puis 0,66) ; 8/2 reste
  derrière sans écart significatif (p = 0,063 puis 0,25).

### Coût d'un enfant

Effort moyen par génération (hors génération 0), ajusté par moindres carrés sur les trois ratios :

| Instance | Croisement | Mutation | Rapport |
|---|---:|---:|---:|
| bench_4 | 1,02 unité par enfant | 0,16 | 6,4 |
| bench_5 | 1,82 | 0,30 | 6,1 |

Un enfant de `temporal_cut` coûte environ six fois plus cher à réparer qu'un mutant : sa coupe libère un grand
sous-problème (les quarts cassés), là où une mutation `shift_start` ne libère qu'un quart.

## 4. Lecture

- **Plus de croisements, c'est plus lent, et jamais mieux.** À effort égal, la référence 3/12 mène nettement au début
  sur les deux instances. Les autres ratios rattrapent une partie du retard en fin de budget, sans jamais la
  dépasser.
- **La raison est le prix d'un croisement.** À 8/2, une génération coûte environ deux fois plus d'effort qu'à 3/12
  (bench_4 : 16,8 unités contre 8,2) : le même budget achète deux fois moins de générations, donc deux fois moins de
  sélections.
- **Le croisement reste utile, à petite dose.** `temporal_cut` bat la série sans croisement (bench_4 et bench_5,
  `bench4_croisement_temporel.md`, `bench5_croisement_temporel_1000.md`) : l'information qu'il apporte vaut son prix
  quand il produit un tiers des enfants, pas quand il en produit les deux tiers.
- **La conclusion de Mély tient aussi pour le croisement temporel**, mais pour une autre raison. Avec `uniform_gene`,
  moins de croisements aidait parce que ce croisement nuisait. Avec `temporal_cut`, il aide, mais il coûte six
  mutations.
- **Réponse à la question de Pascal** : non, la faiblesse ne vient pas d'une sous-exploitation du croisement. À
  effort égal, en faire plus en ferait payer chaque réussite trop cher.

## 5. Suites possibles (non lancées)

- Moins de croisements que 3/12 (par exemple 2/14 ou 1/16) : la tendance laisse penser que l'optimum est peut-être
  plus bas, mais l'écart avec la série sans croisement dit qu'il n'est pas à zéro.
- Second levier : plus d'enfants par génération à part constante (6/24 contre 3/12), pour la pression de sélection.

## 6. Données

28 résultats dans `experiments/results/2026-12-06/` (versionnés), entrées dans l'EXPLOG. Références :
`experiments/results/` de `bench4_croisement_temporel` (graines 0 à 6) et `bench5_croisement_temporel_1000`.
