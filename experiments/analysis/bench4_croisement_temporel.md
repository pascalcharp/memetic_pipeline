# Croisement temporel sur bench_4 (étape 10i, série allégée)

**Date** : 2026-12-02. **Série** : `bench4_croisement_temporel`, 21 graines (0 à 20), serveur, commit `2d52c75`, 17 minutes par exécution (médiane).

**Réglages** : protocole allégé (`bench4_croisement_aligne.md`) : population 18, NR = 3, NM = 12, mutation `shift_start`, ALNS à λ = 0,9, recherche libre, arrêt à 400 unités. Seul le croisement change : `temporal_cut`, tel qu'il est spécifié (option a de Pascal), malgré sa réparation coûteuse constatée au premier essai.

**Comparaison** : `bench4_sans_croisement` et `bench4_croisement_uniforme` (tronqués à 400 unités), `bench4_croisement_aligne` et `bench4_croisement_glouton`, mêmes graines, même machine (`compare_at_budget`).

## Ce qu'on attendait

Au premier essai, un enfant coûtait 3,2 unités de recherche locale, contre 0,07 pour un mutant. On s'attendait à ce que la série parte très désavantagée à effort égal, avec environ dix fois moins de générations. Le nombre de générations est bien plus faible (51 contre 269), mais le résultat est l'inverse de l'attente.

## Coût dans le budget

| Budget | Sans croisement (médiane) | `uniform_gene` | `aligned_uniform` | `greedy_coverage` | **`temporal_cut`** |
|---:|---:|---:|---:|---:|---:|
| 100 | 15 | 15 | 17 | 14 | 18 |
| 200 | 13 | 14 | 17 | 14 | **10** |
| 300 | 12 | 14 | 17 | 12 | **10** |
| 400 | 12 | 14 | 17 | 12 | **10** |

10 est l'optimum prouvé de bench_4.

| Budget | p, sans vs temporel | p, glouton vs temporel | p, uniforme vs temporel |
|---:|---:|---:|---:|
| 100 | 0,064 (temporel moins bon) | 0,048 (temporel moins bon) | 0,29 |
| 200 | 0,0079 | 0,001 | 0,0041 |
| 300 | 0,011 | 0,0005 | 0,00066 |
| 400 | 0,024 | 0,007 | 0,00068 |

**Graines à l'optimum :**

| Budget | Sans croisement | `temporal_cut` |
|---:|---:|---:|
| 100 | 2 | 2 |
| 200 | 3 | **12** |
| 300 | 5 | **16** |
| 400 | 6 | **16** |

- **Premier croisement qui bat nettement la série sans croisement.** Il bat aussi tous les autres croisements à partir de 200 unités.
- **Il démarre lentement.** Le coût 20 est atteint en 82 unités, contre 42 sans croisement. À 100 unités, il est encore derrière. Puis il atteint l'optimum dans la première époque : meilleur coût médian à la fin de la première époque égal à 10, en 25 générations. Les autres séries finissent leur première époque entre 15 et 19.
- **Il fait très peu de restarts** (médiane 3, contre 20), parce que la première époque suffit le plus souvent.

## Distance et réparabilité

| | `uniform_gene` | `greedy_coverage` | **`temporal_cut`** |
|---|---:|---:|---:|
| Distance au parent le plus proche (moyenne) | 0,119 | 0,081 | 0,061 |
| Distance au parent le plus éloigné | 0,211 | 0,195 | 0,235 |
| Équilibre (0 : copie, 0,5 : mi-chemin) | 0,33 | 0,27 | 0,18 |
| Faisables avant la recherche locale | 17,9 % | 39,2 % | 47,3 % |
| Faisables après | 31,2 % | 53,9 % | **77,8 %** |

| Distance au parent le plus proche | Faisables après, uniforme | glouton | **temporel** |
|---|---:|---:|---:|
| moins de 0,05 | 70 % | 83 % | **87 %** |
| 0,05 à 0,10 | 33 % | 52 % | **74 %** |
| 0,10 à 0,15 | 10 % | 30 % | **69 %** |
| 0,15 à 0,20 | 1,3 % | 14 % | **57 %** |
| 0,20 à 0,25 | 0,2 % | 4 % | **57 %** |

La réparabilité ne s'effondre presque plus avec la distance : 57 % des enfants entre 0,15 et 0,25 sont réparés, contre moins de 2 % pour le croisement uniforme.

**Pourquoi.** Les quarts cassés à la coupe sont tous libérés pour la réparation (règle D11). La recherche locale d'un enfant temporel travaille donc sur un sous-problème beaucoup plus gros : 21 variables libérées en moyenne (graine 0), contre 12 pour un mutant. Ce sous-problème est aussi bien placé : les variables libérées sont celles des quarts coupés, autour de la coupe. Ailleurs, l'horaire est celui d'un parent. Chaque enfant coûte 1,3 unité, contre 0,10 pour un mutant, et les croisements prennent 86 % de l'effort de la série. Cet effort est rentable.

## Ce que ça change pour la thèse du rapport

1. Le « coût de réparation élevé » du croisement temporel n'était pas un défaut. C'est ce qui le fait marcher : un enfant éloigné de ses parents, réparé par un grand sous-problème placé au bon endroit.
2. Le rayon de réparation n'est pas une constante. Il dépend :
   - de la qualité de départ de l'enfant (`greedy_coverage`) ;
   - de la taille et de la place du sous-problème que la recherche locale reçoit (`temporal_cut`).
3. La thèse se précise : un croisement utile produit des enfants loin de leurs parents **et** donne à la recherche locale un sous-problème à la mesure de cet éloignement.

## Confusion à lever

Le gain peut venir du croisement lui-même (recombiner deux bonnes moitiés d'horaire) ou seulement des grands sous-problèmes qu'il impose à la recherche locale. Un témoin les séparerait : une mutation qui casse les quarts autour d'une période tirée au hasard, sans second parent. Ça forcerait les mêmes grands sous-problèmes sans recombinaison.

## Limites

- 21 graines, 400 unités, bench_4 seulement.
- Le croisement est arrivé à l'optimum : sur bench_4, la série ne distingue plus les variantes au-delà de 300 unités. bench_5 (optimum 267) départagerait mieux.
- Les distances des témoins `uniform_gene` et `sans_croisement` couvrent leurs 1 000 unités.
