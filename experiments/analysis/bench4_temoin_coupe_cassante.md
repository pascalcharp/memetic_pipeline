# Témoin du croisement temporel sur bench_4 : la coupe sans la recombinaison (étape 10i)

**Date** : 2026-12-02. **Série** : `bench4_temoin_coupe_cassante`, 21 graines (0 à 20), serveur, commit `c875bd1`, 18 minutes par exécution (médiane).

**Réglages** : ceux de `bench4_croisement_temporel`, sauf le croisement : `cut_break` (`break_count` = 1). Chaque enfant copie son parent et casse un quart qui chevauche une coupe tirée comme dans `temporal_cut` ; rien ne vient de l'autre parent.

**Question** : le croisement temporel fait deux choses. Il recombine deux moitiés de journée, et il casse des quarts à la coupe, ce qui donne à la recherche locale un grand sous-problème (D11). D'où vient son gain ?

## Le témoin reproduit bien le sous-problème

| | `temporal_cut` | `cut_break` (témoin) |
|---|---:|---:|
| Variables libérées par enfant | 19,6 | 18,0 |
| Effort par enfant | 1,05 | 0,76 |
| Part de l'effort dans les croisements | 83 % | 77 % |
| Enfants faisables après la recherche locale | 78 % | 83 % |
| Générations dans 400 unités (médiane) | 51 | 67 |

La calibration tient : le témoin donne à la recherche locale des sous-problèmes de même taille, et ils sont aussi bien réparés.

## Mais il ne fait pas mieux que la mutation seule

| Budget | Sans croisement (médiane) | `cut_break` | `temporal_cut` |
|---:|---:|---:|---:|
| 100 | 15 | 19 | 18 |
| 200 | 13 | 14 | **10** |
| 300 | 12 | 13 | **10** |
| 400 | 12 | 12 | **10** |

| Comparaison | 200 | 300 | 400 |
|---|---:|---:|---:|
| `temporal_cut` → témoin : graines gagnées / égales / perdues par le témoin | 3 / 2 / 16 | 2 / 4 / 15 | 2 / 5 / 14 |
| p (Wilcoxon) | **0,00043** | **0,007** | **0,019** |
| sans croisement → témoin, p | 0,12 | 0,73 | 0,99 |

- Graines à l'optimum (10) à 400 unités : 6 pour le témoin, comme la série sans croisement ; 16 pour `temporal_cut`.
- À la fin de la première époque, meilleur coût médian 14 pour le témoin, contre 10 pour `temporal_cut`.

## Pourquoi : la recherche locale ramène l'enfant du témoin chez son parent

| | `temporal_cut` | `cut_break` |
|---|---:|---:|
| Distance au parent le plus proche, avant la recherche locale | 0,061 | 0,025 |
| **Distance au parent le plus proche, après** | **0,117** | **0,026** |

Après la réparation, l'enfant du témoin est presque revenu à son parent (0,026) : le grand sous-problème sert à reconstruire le quart cassé, à peu près comme il était. L'enfant temporel, lui, reste dans une région nouvelle (0,117) : la moitié de journée venue de l'autre parent apporte une information que la recherche locale garde.

## Conclusion

**Le gain du croisement temporel vient de la combinaison des deux effets :**
- **la recombinaison** apporte du nouveau : une moitié d'horaire d'un autre bon individu ;
- **le grand sous-problème autour de la coupe** permet de raccorder les deux moitiés.

Seul, le grand sous-problème ne fait que reconstruire le parent (le témoin = la mutation seule). Seule, la recombinaison sans grand sous-problème ne se répare pas (l'interpolation, dont les enfants faisables reçoivent un sous-problème de mutant, = le croisement uniforme). Le croisement temporel réunit les deux.

C'est la forme finale de la thèse du rapport : un croisement utile apporte de l'information d'un autre parent **et** donne à la recherche locale un sous-problème à la mesure de la jonction.

## Limites

- bench_4 seulement, 400 unités, `break_count` = 1.
- Le témoin coûte un peu moins par enfant (0,76 contre 1,05 unité) et fait plus de générations (67 contre 51) : l'écart de coût ne joue pas en sa défaveur.
