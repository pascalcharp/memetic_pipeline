# Croisement uniforme avec alignement des employés sur bench_4 (étape 10i, série allégée)

**Date** : 2026-12-02. **Série** : `bench4_croisement_aligne`, 21 graines (0 à 20), serveur, commit `4de2ba3`.

**Réglages** : ceux de la série de mesure (`bench34_croisement_mesure.md`) : population 18, NR = 3, NM = 12, mutation `shift_start`, ALNS à λ = 0,9, recherche libre. Seul le croisement change (`aligned_uniform`). Arrêt à 400 unités de temps déterministe au lieu de 1 000, pour tenir en une heure.

**Comparaison** : avec `bench4_sans_croisement` et `bench4_croisement_uniforme`, mêmes graines et même machine, tronqués au même budget (`compare_at_budget`). Les distributions de distances des deux témoins couvrent leurs 1 000 unités.

## Prédiction écrite avant la série

L'alignement devait ramener sous 0,15 la masse des enfants trop éloignés de leur parent le plus proche, là où la recherche locale répare encore. On attendait plus d'enfants réparés et, sur bench_4, un coût au moins égal à celui de la série sans croisement.

**La prédiction est réfutée.**

## Coût dans le budget

| Budget | Sans croisement (médiane) | `uniform_gene` | `aligned_uniform` | p, sans vs aligné | p, uniforme vs aligné |
|---:|---:|---:|---:|---:|---:|
| 100 | 15 | 15 | 17 | 0,065 | 0,34 |
| 200 | 13 | 14 | 17 | 0,010 | 0,22 |
| 300 | **12** | 14 | 17 | **0,0011** | 0,14 |
| 400 | **12** | 14 | 17 | **0,0011** | 0,066 |

- Graines à l'optimum (10) à 400 unités : 6 sans croisement, 2 avec `uniform_gene`, 2 avec `aligned_uniform`.
- `aligned_uniform` est nettement moins bon que la série sans croisement (16 graines perdues sur 21 à 300 unités).
- Contre `uniform_gene`, l'écart penche du mauvais côté mais n'est pas significatif (p = 0,066 au mieux) : au mieux, l'alignement ne change rien.
- Même vitesse de descente au début : coût 20 atteint en 46 unités contre 42 et 45. Même nombre de générations.

## Pourquoi l'alignement n'aide pas

**Il ne rapproche les enfants que modestement.**

| | `uniform_gene` | `aligned_uniform` |
|---|---:|---:|
| Distance des parents (moyenne) | 0,302 | 0,297 |
| Plus proche + plus éloigné | 0,330 | 0,296 |
| Enfants à 0,15 ou plus de leur parent le plus proche | 38 % | 31 % |
| Enfants faisables après la recherche locale | 31,2 % | 31,7 % |

L'alignement corrige bien le défaut : la somme des distances retombe à la distance des parents. Mais la masse au-delà de 0,15 ne baisse que de 38 % à 31 %, et la part d'enfants réparés ne change pas.

**La cause principale est la distance entre les parents, pas le défaut d'alignement.** Les parents sont à 0,30 l'un de l'autre. Un enfant aligné qui prend la moitié de ses quarts de chaque parent se trouve donc à environ 0,15 de chacun. Or la recherche locale ne répare bien qu'en deçà de 0,05 :

| Distance au parent le plus proche | Faisables après la recherche locale (aligné) | (uniforme) |
|---|---:|---:|
| moins de 0,05 | 71 % | 70 % |
| 0,05 à 0,10 | 30 % | 33 % |
| 0,10 à 0,15 | 8 % | 10 % |
| 0,15 et plus | 1 % | 0,5 % |

Classe par classe, la réparabilité est la même : elle dépend de la distance, pas de l'alignement. Corriger l'alignement déplace un peu de masse d'une classe à l'autre, sans atteindre la zone où la réparation marche.

**Le retard se forme dans la première époque.** À la fin de la première époque (avant tout restart, environ 40 générations dans les trois séries), le meilleur coût médian vaut 19 avec l'alignement, contre 16 et 17. Après, les deux croisements produisent autant d'améliorations (41 et 42 au total dans les 400 unités), contre 62 sans croisement. Avec 21 graines, ce retard de départ peut être en partie du hasard.

## Conséquences pour les croisements suivants

1. **Le rayon de réparation est d'environ 0,05**, et les parents sont à 0,30. Un croisement qui mélange deux parents à parts comparables sort de ce rayon, aligné ou non.
2. **Deux leviers suivent directement :**
   - un croisement **déséquilibré**, qui prend l'essentiel d'un parent et un ou deux quarts de l'autre. C'est le croisement par interpolation de TASKS, un bouton de réglage de la distance ;
   - des **parents proches** (sélection des partenaires par distance), pour que le mélange reste dans le rayon.
3. Le croisement glouton (`greedy_coverage`, série en cours) ne place pas ses enfants « entre » les parents. Il vise la couverture plutôt que la proximité. Il dira si un enfant construit pour être bon, plutôt que proche, se répare mieux.

## Limites

- 21 graines, 400 unités ; les distances des témoins couvrent 1 000 unités, celles de la série alignée 400.
- Pas de série sur bench_3, où le croisement était neutre.
