# Croisement temporel à raccord propre sur bench_4 et bench_5 (étape 10i)

**Date** : 2026-12-02. **Séries** (serveur, commit `b8ffeb3`, lancées en même temps) :
- `bench4_croisement_raccord_propre` : 21 graines (0 à 20), 400 unités, plafond 600 générations ;
- `bench5_croisement_raccord_propre_1000` : 7 graines (0 à 6), 1 000 unités, plafond 800 générations.

**Réglages** : ceux des séries à raccord libre (`bench4_croisement_temporel`, `bench5_croisement_temporel_1000`), sauf le croisement : `temporal_cut` avec `junction` = `clean`. Quand le quart obtenu par le raccord libre est structurellement infaisable, il est remplacé par le découpage faisable le plus proche. Les enfants de parents faisables sont donc faisables.

**Question** : le croisement temporel démarre lentement, parce que chaque enfant coûte cher à réparer. Un raccord propre rend les enfants bon marché. Garde-t-il l'avantage du croisement temporel ?

**Prédiction** (avant la série, d'après le témoin `cut_break` et l'interpolation) : départ plus rapide, mais sans grand sous-problème autour de la coupe, l'avantage disparaît.

## Le raccord propre rend bien les enfants bon marché

| | bench_4 libre | bench_4 propre | bench_5 libre | bench_5 propre |
|---|---:|---:|---:|---:|
| Variables libérées par enfant (médiane par graine) | 19,8 | 13,0 | 21,0 | 12,7 |
| Effort par enfant | 1,06 | 0,077 | 1,87 | 0,30 |
| Part de l'effort dans les croisements | 83 % | 32 % | 74 % | 40 % |
| Générations dans le budget (médiane) | 51 | 272 | 66 | 226 |
| Enfants faisables après la recherche locale | 78 % | 62 % | 83 % | 65 % |
| Distance au parent le plus proche, après la recherche locale | 0,117 | 0,087 | 0,108 | 0,069 |

Un enfant coûte maintenant à peu près autant qu'un mutant (0,075 unité sur bench_4). La série fait autant de générations que la série sans croisement. En contrepartie, ses enfants restent plus près de leurs parents, et moins d'entre eux sont réparés.

## bench_4 : retour au niveau de la mutation seule

| Budget | Sans croisement | `uniform_gene` | Témoin `cut_break` | Raccord libre | **Raccord propre** |
|---:|---:|---:|---:|---:|---:|
| 100 | 15 | 15 | 19 | 18 | **15** |
| 200 | 13 | 14 | 14 | 10 | **13** |
| 300 | 12 | 14 | 13 | 10 | **12** |
| 400 | 12 | 14 | 12 | 10 | **12** |

Médianes sur 21 graines ; optimum 10.

| Raccord propre comparé à… | Budget | Gagnées / égales / perdues par le raccord propre | p (Wilcoxon) |
|---|---:|---|---:|
| raccord libre | 100 | 14 / 3 / 4 | 0,041 |
| raccord libre | 200 | 2 / 4 / 15 | **0,017** |
| raccord libre | 400 | 1 / 6 / 14 | **0,005** |
| sans croisement | 400 | 7 / 2 / 12 | 0,69 |
| témoin `cut_break` | 400 | 8 / 3 / 10 | 0,71 |
| `uniform_gene` | 400 | 14 / 2 / 5 | 0,10 |

- Graines à l'optimum à 400 unités : 5 (sans croisement : 6, raccord libre : 16).
- Le raccord propre démarre mieux que le raccord libre (15 contre 18 à 100 unités, p = 0,041). Il est ensuite rattrapé, puis nettement dépassé.
- Il fait exactement comme la mutation seule, à tout budget (p ≥ 0,69). Il est un peu meilleur que `uniform_gene`, sans écart significatif.

## bench_5 : départ rapide, mais fin de budget moins bonne

| Budget | Sans croisement | `uniform_gene` | Raccord libre | **Raccord propre** |
|---:|---:|---:|---:|---:|
| 200 | 277 | 276 | 285 | **277** |
| 400 | 277 | 273 | 275 | **273** |
| 600 | 276 | 273 | 272 | **272** |
| 800 | 274 | 273 | 271 | **272** |
| 1 000 | 274 | 273 | 270 | **272** |

Médianes sur 7 graines ; optimum 267.

| Raccord propre comparé à… | Budget | Gagnées / égales / perdues par le raccord propre | p (Wilcoxon) |
|---|---:|---|---:|
| raccord libre | 200 | 7 / 0 / 0 | **0,016** |
| raccord libre | 1 000 | 1 / 1 / 5 | 0,25 |
| sans croisement | 400 | 7 / 0 / 0 | **0,016** |
| sans croisement | 1 000 | 5 / 1 / 1 | 0,062 |
| `uniform_gene` | 1 000 | 3 / 0 / 4 | 1,0 |

**Coûts finaux, triés** :

| Série | Coûts finaux |
|---|---|
| raccord libre | 268, 269, 270, 270, 271, 271, 274 |
| raccord propre | 270, 271, 271, 272, 272, 273, 274 |

- Le départ lent est réglé : 277 contre 285 à 200 unités, 7 graines sur 7.
- Le raccord propre ne craque pas bench_5 : la meilleure graine finit à 270.
- À partir de 800 unités, le raccord libre repasse devant (5 graines sur 7 à 1 000 unités, sans écart significatif sur 7 graines). Le raccord propre finit au niveau de `uniform_gene`.

## Ce que ça dit

**La prédiction est confirmée.** Le raccord propre démarre plus vite, mais il perd l'avantage du croisement temporel :
- sur bench_4, il retombe exactement au niveau de la mutation seule ;
- sur bench_5, il finit au niveau du croisement uniforme.

La réparation coûteuse du raccord libre n'est donc pas un défaut à éliminer : **c'est le mécanisme**. Le grand sous-problème autour de la coupe permet à la recherche locale de raccorder les deux moitiés de journée, et de garder ce que l'autre parent apporte.

Le raccord propre fait ce raccord lui-même, sans regarder la couverture : il choisit le découpage faisable le plus proche, pas le meilleur. La recherche locale reçoit ensuite un sous-problème de mutant (13 variables), trop petit pour améliorer la jonction. L'enfant reste plus près de ses parents (0,087 contre 0,117 sur bench_4) et apporte moins.

Cette série complète la thèse du rapport (`bench4_temoin_coupe_cassante.md`). Le croisement temporel n'est utile que si les deux conditions sont réunies, et chacune a maintenant son contre-exemple :

| Variante | Recombinaison d'un autre parent | Grand sous-problème à la jonction | Résultat sur bench_4 |
|---|:---:|:---:|---|
| Témoin `cut_break` | non | oui | = mutation seule |
| Raccord propre | oui | non | = mutation seule |
| Interpolation | oui | non (sous-problème de mutant) | = `uniform_gene` |
| **Raccord libre** | **oui** | **oui** | **optimum sur 16 graines sur 21** |

## Limites et suite

- bench_5 : 7 graines seulement. Seuls les écarts larges sont détectés (le départ, la comparaison à la mutation seule à 400 et 600 unités).
- Le départ rapide et la fin forte ne s'obtiennent pas avec une seule variante. Une piste serait de passer du raccord propre au raccord libre en cours d'exécution. Une autre serait de garder le raccord libre en réduisant le nombre de croisements par génération. Rien de cela n'est décidé.
