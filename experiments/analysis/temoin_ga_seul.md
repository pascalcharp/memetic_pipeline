# Témoin « GA seul » : l'algorithme génétique sans le solveur (étape 10i)

## 1. Question

Que fait l'algorithme génétique sans aucun appel au solveur ? Le coût minimum et moyen de la population finit-il par s'approcher de l'optimum ? Demande de Pascal, 2026-12-05 : sans ce témoin, on ne peut pas dire ce que la recherche locale apporte au GA.

## 2. Protocole

- `local_search = false` : le `LocalSolver` est `IdentityLocalSolver`, qui rend l'horaire tel quel. Initialisation aléatoire sans recherche locale. Les individus infaisables sont évalués avec une pénalité de 10⁶ par violation (structurelle, de couverture ou cellule quasi dure), et la sélection fait tout le travail.
- Deux croisements : `uniform_gene`, qui ne casse aucun quart, et `temporal_cut` sans appariement. Mutation `shift_start`, celle du mémétique.
- Population 100, NR = 50, NM = 50 (150 individus évalués par génération), tournoi 2, restart après 100 générations sans amélioration (élite 1), 3 000 générations, soit 450 000 individus évalués.
- 5 instances × 2 croisements × 7 graines (0 à 6) ; serveur, commit `5759e55`.
- **Pas d'axe d'effort commun avec le mémétique** : le GA seul ne dépense aucun temps déterministe. On compare en individus évalués, en sachant qu'un individu du mémétique coûte en plus un appel au solveur.

## 3. Résultats

### Meilleur coût de chaque graine après 3 000 générations

« 3 v + 44 » : 3 violations (3 × 10⁶) et un coût de couverture de 44.

| Instance (optimum) | `uniform_gene` | À l'optimum | `temporal_cut` | À l'optimum |
|---|---|---:|---|---:|
| bench_1 (94) | 94, 94, 95, 95, 95, 95, 95 | 2/7 | 94, 94, 95, 95, 95, 96, 97 | 2/7 |
| bench_2 (38) | 38, 38, 39, 39, 39, 39, 39 | 2/7 | 38, 38, 38, 38, 39, 39, 39 | 4/7 |
| bench_3 (16) | infaisable : 1 à 5 violations | 0/7 | infaisable : 2 à 5 violations | 0/7 |
| bench_4 (10) | infaisable : 1 à 8 violations | 0/7 | infaisable : 2 à 6 violations | 0/7 |
| bench_5 (267) | infaisable : 7 à 10 violations | 0/7 | infaisable : 3 à 7 violations | 0/7 |

### Trajectoire du meilleur (médiane des graines : violations / coût de couverture)

| Instance | Croisement | Génération 0 | 100 | 500 | 1 000 | 2 000 | 3 000 |
|---|---|---|---|---|---|---|---|
| bench_1 | `uniform_gene` | 0 v / 131 | 0 v / 100 | 0 v / 96 | 0 v / 96 | 0 v / 95 | 0 v / 95 |
| bench_1 | `temporal_cut` | 0 v / 131 | 0 v / 99 | 0 v / 97 | 0 v / 96 | 0 v / 96 | 0 v / 95 |
| bench_2 | `uniform_gene` | 6 v / 59 | 0 v / 41 | 0 v / 40 | 0 v / 39 | 0 v / 39 | 0 v / 39 |
| bench_2 | `temporal_cut` | 6 v / 59 | 0 v / 43 | 0 v / 39 | 0 v / 39 | 0 v / 39 | 0 v / 38 |
| bench_3 | `uniform_gene` | 36 v / 102 | 6 v / 110 | 3 v / 92 | 3 v / 91 | 2 v / 88 | 2 v / 83 |
| bench_3 | `temporal_cut` | 36 v / 102 | 4 v / 86 | 4 v / 61 | 4 v / 49 | 3 v / 44 | 3 v / 44 |
| bench_4 | `uniform_gene` | 62 v / 231 | 14 v / 157 | 12 v / 167 | 10 v / 160 | 7 v / 141 | 7 v / 152 |
| bench_4 | `temporal_cut` | 62 v / 231 | 6 v / 167 | 5 v / 127 | 4 v / 108 | 3 v / 89 | 3 v / 82 |
| bench_5 | `uniform_gene` | 62 v / 366 | 15 v / 382 | 14 v / 370 | 13 v / 359 | 10 v / 362 | 10 v / 360 |
| bench_5 | `temporal_cut` | 62 v / 366 | 11 v / 311 | 9 v / 298 | 7 v / 291 | 7 v / 290 | 6 v / 294 |

### Population finale (médiane des graines)

| Instance | Croisement | Individus faisables (sur 100) | Coût moyen |
|---|---|---:|---:|
| bench_1 | `uniform_gene` / `temporal_cut` | 100 / 100 | 118 / 99 |
| bench_2 | `uniform_gene` / `temporal_cut` | 11 / 100 | 3 v + 160 / 45 |
| bench_3 à bench_5 | les deux | 0 à 9 | plusieurs millions |

Le coût moyen dépend du temps écoulé depuis le dernier restart, qui remplace la population par des individus aléatoires (environ 27 à 29 restarts par exécution).

### Individus évalués pour atteindre l'optimum

| | GA seul (graines qui l'atteignent) | Mémétique, croisement temporel (21 graines) |
|---|---|---|
| bench_1 | 85 600 à 383 350 (4 graines sur 14) | 36 (médiane, 21 graines sur 21) |
| bench_2 | 100 300 à 446 050 (6 graines sur 14) | 36 (21 sur 21) |
| bench_3 | jamais | 324 (13 sur 21) |
| bench_4 | jamais | 360 (16 sur 21) |

## 4. Interprétation

**Sur les petites instances, le GA seul trouve l'optimum ou s'en approche.** Sur bench_1 et bench_2, toutes les graines finissent à 1 à 3 de l'optimum, et 10 exécutions sur 28 l'atteignent. Le coût minimum et le coût moyen de la population descendent ensemble vers l'optimum (bench_1 : moyenne finale 99 avec `temporal_cut`, pour un optimum de 94 ; bench_2 : 45 pour 38). Le GA cherche donc bien par lui-même : l'algorithme mémétique n'est pas un solveur déguisé autour d'un GA inutile.

**Sur bench_3 à bench_5, il ne devient jamais faisable en 3 000 générations.** Le meilleur s'améliore encore à la fin (génération du meilleur entre 2 000 et 2 900 en médiane), mais lentement : sur bench_4, `temporal_cut` passe de 4 à 3 violations entre la génération 1 000 et la génération 3 000. Ces séries ne permettent pas de dire si le GA seul convergerait vers l'optimum avec plus de générations, seulement qu'il n'y arrive pas dans ce budget.

**Les violations restantes ne sont pas de même nature selon le croisement.** Avec `temporal_cut`, ce sont des quarts cassés par la coupe (violations structurelles), que la mutation `shift_start` ne sait pas réparer : sur bench_5, le meilleur individu de la graine 0 a 3 quarts cassés pour un coût de couverture de 290, proche de l'optimum de 267. Avec `uniform_gene`, qui ne casse aucun quart, ce sont des cellules découvertes. Dans le mémétique, la recherche locale répare justement les quarts cassés (D11) : c'est ce qui rend le croisement temporel utilisable.

**Le solveur multiplie l'efficacité par plusieurs ordres de grandeur en individus évalués.** Le mémétique atteint l'optimum de bench_1 et bench_2 en 36 individus évalués (médiane), contre 85 000 à 450 000 pour le GA seul ; il atteint aussi l'optimum de bench_3 et bench_4, que le GA seul n'approche pas. Chaque individu du mémétique coûte un appel au solveur : la comparaison n'est donc pas à effort égal. Mais elle montre ce que chaque composante apporte.

**Pour le rapport**, le cadrage qui en découle : l'hybride fait mieux que chacune de ses composantes utilisée seule.
- Le GA seul trouve les petites instances mais plafonne sur les grandes.
- La recherche locale seule, à partir d'individus aléatoires (10d, 1 graine sur 21 à l'optimum de bench_2) ou itérée (10e, 5 sur 21), reste bloquée.
- Le mémétique atteint l'optimum de bench_1 à bench_4.

Il ne fait pas mieux que CP-SAT monothread complet, qui reste devant à effort égal sur les 5 instances (`rapport/results.tex`).

## 5. Données

70 résultats (`bench{1..5}_ga_seul_{uniforme,temporel}_s*`, environ 2,7 Mo chacun, 186 Mo en tout), **gardés hors du dépôt** par décision de Pascal (2026-12-05) : sur le serveur (`experiments/results/2026-12-05/`) et sur le Mac de Pascal ; `.gitignore` les exclut. Leurs entrées sont dans l'EXPLOG.

La synthèse versionnée est dans `rapport/data/ga_seul_convergence_bench*.csv` : médianes sur les graines du coût minimum et du coût moyen de la population, une génération sur 5, pour les deux croisements. Elle vient de :

    python -m experiments.analysis.export_ga_seul_convergence

La figure du rapport (`rapport/figure_ga_seul.tex`, `\label{fig:ga_seul}`) la lit avec pgfplots. Les autres tableaux viennent de `cost_statistics` (`total_min`, `total_mean`, `feasible_count`) et de `best.cost` des fichiers de résultats.
