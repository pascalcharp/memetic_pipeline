# Croisement par extrapolation du consensus sur bench_4 (étape 10i)

**Date** : 2026-12-03 (UTC). **Série** (serveur, commit `c010bc5`) : `bench4_croisement_consensus`, 21 graines (0 à 20), 400 unités, plafond 600 générations.

**Réglages** : ceux de `bench4_croisement_temporel`, sauf le croisement : `mixed`, avec `temporal_cut` (poids 0,75) et `consensus` (poids 0,25, au plus 16 variables du consensus libérées, au moins une change, sans borne de coût). Comme EDX mélangé à JOX dans le papier de Sakuma et Kobayashi (GECCO 2000).

**Question** : le croisement temporel fait converger la population, comme JOX. Explorer aussi le consensus des parents (ce que la population a figé) aide-t-il à atteindre l'optimum ?

## Les enfants du consensus

| | Consensus | Temporel (même série) | Temporel (série de référence) |
|---|---:|---:|---:|
| Enfants | 2 096 (23 %) | 6 886 | 6 684 |
| Distance au parent le plus proche, avant / après la recherche locale | 0 / 0,047 | 0,054 / 0,107 | 0,061 / 0,117 |
| Faisables avant / après la recherche locale | 81 % / 82 % | 52 % / 79 % | 47 % / 78 % |
| Améliorés par la recherche locale | 24 % | 56 % | 62 % |
| Gardés par la sélection | 52 % | 47 % | 49 % |

Un enfant sur quatre est un consensus, dans la fourchette du papier. Ces enfants restent près de leur parent (0,047). Comme un enfant du consensus est une copie de son parent, « amélioré » veut dire ici « meilleur que le parent » : c'est le cas d'un sur quatre seulement. Sans borne de coût, le changement imposé coûte souvent quelque chose. La sélection garde pourtant la moitié des enfants du consensus, autant que des enfants temporels. (Pour les enfants temporels, « amélioré » compare à l'enfant avant la recherche locale.)

Les croisements coûtent moins cher en moyenne (0,72 unité par appel contre 1,06). La série fait donc plus de générations dans le budget : 70 contre 51 à 400 unités (médianes).

## Résultats

| Budget | Sans croisement | Temporel | **Temporel + consensus** | Gagnées / égales / perdues contre le temporel | p (Wilcoxon) |
|---:|---:|---:|---:|---|---:|
| 100 | 15 | 18 | **13** | 15 / 0 / 6 | **0,024** |
| 200 | 13 | 10 | **11** | 4 / 9 / 8 | 0,5 |
| 300 | 12 | 10 | **10** | 3 / 11 / 7 | 0,46 |
| 400 | 12 | 10 | **10** | 4 / 14 / 3 | 0,77 |

Médianes sur 21 graines ; optimum 10. Contre la série sans croisement à 400 unités : 14 / 5 / 2, p = 0,003, comme le croisement temporel seul.

| Graines à l'optimum | 100 | 150 | 200 | 250 | 300 | 350 | 400 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Temporel | 2 | 8 | 12 | 14 | 16 | 16 | 16 |
| Temporel + consensus | 1 | 6 | 9 | 12 | 13 | 16 | 17 |

- **Départ plus rapide** : à 100 unités, médiane 13 contre 18 (15 graines gagnées sur 21, p = 0,024). Le coût 20 est atteint en 70 unités contre 82.
- **Optimum un peu plus tard** : le mélange atteint l'optimum dans moins de graines entre 150 et 300 unités. Un croisement sur quatre n'est plus un croisement temporel, et c'est le temporel qui fait le dernier pas.
- **Même fin** : 17 graines à l'optimum contre 16 à 400 unités, différence non significative (p = 0,77). Le consensus ne débloque pas les graines restées au-dessus de l'optimum.

## Interprétation

Le consensus ne fait pas sur bench_4 ce qu'EDX fait sur abz5. Ses enfants sont des mutants guidés : un petit sous-problème, centré là où les parents s'accordent. Ils accélèrent le début, comme la mutation seule et le raccord propre, mais ils n'aident pas à finir. La thèse du rapport tient : le gain du croisement temporel vient du grand sous-problème autour de la coupe, et un petit sous-problème, même bien placé, n'en tient pas lieu.

Le mélange ne nuit pas non plus : il garde la fin du croisement temporel et gagne au départ. Sur une instance où le départ compte (bench_5, où le croisement temporel démarre lentement), il pourrait valoir la peine.

## Compléments : plus de consensus sur bench_4, et bench_5

Deux séries lancées en parallèle sur le serveur (branche `etape-10i-serie-consensus-bench5`, commits `2b0f219` et `9292494`) :
- `bench4_croisement_consensus_moitie` : 21 graines, 400 unités, mélange `temporal_cut` 0,5 / `consensus` 0,5 (davantage de brassage) ;
- `bench5_croisement_consensus_1000` : 7 graines, 1 000 unités, plafond 800 générations, mélange 0,75 / 0,25, comparé à `bench5_croisement_temporel_1000`.

### bench_4 : plus de consensus, optimum plus tard

| Budget | Temporel | 0,75 / 0,25 | 0,5 / 0,5 | 0,5 / 0,5 contre le temporel : gagnées / égales / perdues | p |
|---:|---:|---:|---:|---|---:|
| 100 | 18 | 13 | 17 | 10 / 4 / 7 | 0,21 |
| 200 | 10 | 11 | 12 | 5 / 5 / 11 | 0,14 |
| 300 | 10 | 10 | 11 | 4 / 5 / 12 | 0,16 |
| 400 | 10 | 10 | 10 | 4 / 9 / 8 | 0,74 |

| Graines à l'optimum | 100 | 150 | 200 | 250 | 300 | 350 | 400 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Temporel | 2 | 8 | 12 | 14 | 16 | 16 | 16 |
| 0,75 / 0,25 | 1 | 6 | 9 | 12 | 13 | 16 | 17 |
| 0,5 / 0,5 | 3 | 6 | 6 | 8 | 9 | 10 | 13 |

Avec la moitié des croisements en consensus (5 644 enfants du consensus, 5 960 temporels), la série fait 93 générations contre 51, mais atteint l'optimum dans moins de graines à tous les budgets à partir de 150 unités : 13 graines contre 16 à 400 unités. Aucune différence n'est significative graine par graine, mais l'ordre est net : plus il y a de consensus, plus l'optimum arrive tard. Le gain au départ du mélange 0,75 / 0,25 ne se retrouve pas non plus (17 contre 18 à 100 unités, p = 0,21). Les enfants du consensus ont les mêmes caractéristiques qu'à 25 % (0,048 de leur parent après la recherche locale ; un sur quatre meilleur que lui ; la moitié gardés).

### bench_5 : pas d'effet

| Budget | Temporel | 0,75 / 0,25 | Gagnées / égales / perdues | p |
|---:|---:|---:|---|---:|
| 100 | 317 | 303 | 6 / 0 / 1 | 0,23 |
| 200 | 285 | 288 | 4 / 0 / 3 | 0,98 |
| 400 | 275 | 274 | 4 / 0 / 3 | 0,98 |
| 1 000 | 270 | 270 | 2 / 1 / 4 | 0,88 |

Médianes sur 7 graines ; optimum 267, atteint par aucune graine (meilleure : 269). Comme sur bench_4, le mélange part un peu mieux et fait plus de générations (77 contre 65), sans effet sur la suite. Les enfants du consensus finissent à 0,036 de leur parent.

### Conclusion

Le croisement par consensus n'améliore pas la recherche, ni sur bench_4 ni sur bench_5, ni à 25 % ni à 50 %. Plus il remplace de croisements temporels, plus l'optimum arrive tard. C'est un troisième contre-exemple, après le raccord propre et l'interpolation : un petit sous-problème, même placé là où la population a convergé, ne remplace pas le grand sous-problème autour de la coupe.

**Données** : 49 résultats dans `experiments/results/2026-12-03/` (21 + 21 + 7), entrées dans l'EXPLOG.
