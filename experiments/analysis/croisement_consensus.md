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

**Données** : 21 résultats dans `experiments/results/2026-12-03/`, entrées dans l'EXPLOG.
