# Croisement temporel sur bench_5 à 1 000 unités (étape 10i, complément)

**Date** : 2026-12-02. **Séries** : `bench5_croisement_temporel_1000` (`temporal_cut`, une coupe) et `bench5_sans_croisement_1000` (NR = 0, NM = 18), 7 graines (0 à 6), 1 000 unités, plafond 800 générations ; serveur, commit `e916273`. **Référence `uniform_gene`** : `bench5_alns_m09`, mêmes réglages champ par champ, mêmes graines.

**Pourquoi** : à 400 unités (`bench5_croisement_temporel.md`), le croisement temporel était encore dans sa première époque et descendait toujours. Ce complément le laisse aller au bout du budget habituel.

**Vérification de reproductibilité** : jusqu'à 400 unités, les deux séries reproduisent exactement les séries à 400 unités de la même journée (mêmes coûts à 200 et 400 unités, graine par graine). Une série arrêtée plus tard prolonge bien la même trajectoire.

## Coût dans le budget (médiane sur 7 graines ; optimum prouvé : 267)

| Budget | `uniform_gene` | Sans croisement | `temporal_cut` |
|---:|---:|---:|---:|
| 200 | **276** | 277 | 285 |
| 400 | **273** | 277 | 275 |
| 600 | 273 | 276 | **272** |
| 800 | 273 | 274 | **271** |
| 1 000 | 273 | 274 | **270** |

| Comparaison | 600 | 800 | 1 000 |
|---|---:|---:|---:|
| sans croisement → temporel : graines gagnées / égales / perdues | 6 / 1 / 0 | 7 / 0 / 0 | 7 / 0 / 0 |
| p (Wilcoxon) | 0,031 | **0,016** | **0,016** |
| `uniform_gene` → temporel : graines gagnées / égales / perdues | 4 / 0 / 3 | 3 / 2 / 2 | 4 / 1 / 2 |
| p (Wilcoxon) | 0,80 | 0,69 | 0,25 |

**Coûts finaux, graine par graine (triés)** :

| Série | Coûts finaux | Générations (médiane) | Restarts (médiane) |
|---|---|---:|---:|
| `temporal_cut` | 268, 269, 270, 270, 271, 271, 274 | 66 | 3 |
| `uniform_gene` | 268, 270, 270, 273, 273, 274, 274 | 268 | 18 |
| sans croisement | 272, 273, 274, 274, 275, 278, 279 | 270 | 18 |

## Ce que ça dit

1. **Le croisement temporel ne craque pas bench_5.** Aucune graine n'atteint 267 ; la meilleure finit à 268, comme la meilleure de `uniform_gene`.
2. **Il bat nettement la série sans croisement** à partir de 600 unités : les 7 graines sur 7 à 800 et 1 000 unités (p = 0,016). Sur bench_5 comme sur bench_4, le croisement temporel fait mieux que la mutation seule.
3. **Il passe devant `uniform_gene` en médiane** à partir de 600 unités (270 contre 273 à 1 000 unités), sans écart significatif sur 7 graines. `uniform_gene` est arrêté à 273 depuis 400 unités ; le croisement temporel améliore encore entre 800 et 1 000 unités sur 2 graines.
4. **Il démarre lentement** : derrière les deux autres jusqu'à 400 unités, parce que chaque enfant coûte cher en réparation (66 générations en 1 000 unités, contre 268 à 270). Son avantage est en fin de budget.

## Limites et suite

- 7 graines par série : seuls des écarts larges sont détectés ; l'écart avec `uniform_gene` demanderait 21 graines.
- Pour craquer bench_5, il faudrait sans doute plus de budget, ou un départ plus rapide. Un croisement temporel moins coûteux par enfant (la variante qui raccorde proprement les quarts, ou moins de croisements par génération) attaquerait le départ lent.
