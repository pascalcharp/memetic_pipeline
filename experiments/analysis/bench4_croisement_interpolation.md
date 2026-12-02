# Croisement par interpolation sur bench_4 (étape 10i, série allégée)

**Date** : 2026-12-02. **Série** : `bench4_croisement_interpolation`, 21 graines (0 à 20), serveur, commit `59152d0` (branche partie de la PR #48, lancée avant sa fusion, pendant la panne de GitHub Actions ; suite complète verte dans l'image Docker du serveur), 45 minutes par exécution (médiane).

**Réglages** : protocole allégé (`bench4_croisement_aligne.md`) : population 18, NR = 3, NM = 12, mutation `shift_start`, ALNS à λ = 0,9, recherche libre, arrêt à 400 unités. Seul le croisement change : `linear_interpolation`, `max_weight` = 0,5, activités interpolées de façon probabiliste.

**Comparaison** : `bench4_sans_croisement` et `bench4_croisement_uniforme` (tronqués à 400 unités), `bench4_croisement_aligne`, `bench4_croisement_glouton` et `bench4_croisement_temporel`, mêmes graines, même machine (`compare_at_budget`).

## Prédiction écrite avant la série

Les enfants de l'interpolation sont structurellement faisables. La recherche locale ne recevrait donc que de petits sous-problèmes, comme pour les croisements uniformes, et non les grands sous-problèmes qui font marcher le croisement temporel. L'interpolation devrait se comporter comme les croisements uniformes. Pascal anticipait aussi une série peu performante.

**La prédiction est confirmée.**

## Coût dans le budget

| Budget | Sans croisement (médiane) | `uniform_gene` | `aligned_uniform` | `greedy_coverage` | `temporal_cut` | **`linear_interpolation`** |
|---:|---:|---:|---:|---:|---:|---:|
| 100 | 15 | 15 | 17 | 14 | 18 | 17 |
| 200 | 13 | 14 | 17 | 14 | 10 | 15 |
| 300 | 12 | 14 | 17 | 12 | 10 | 15 |
| 400 | 12 | 14 | 17 | 12 | 10 | 15 |

| Budget | p, sans vs interpolation | p, uniforme vs interpolation | p, glouton vs interpolation | p, temporel vs interpolation |
|---:|---:|---:|---:|---:|
| 200 | 0,010 | 0,41 | 0,021 | 3,8 × 10⁻⁶ |
| 300 | 0,009 | 0,75 | 0,051 | 1,1 × 10⁻⁵ |
| 400 | 0,033 | 0,82 | 0,077 | 0,001 |

- **Moins bon que la série sans croisement** (p = 0,01 à 0,03), **comme `uniform_gene`** (aucun écart, p ≥ 0,41).
- Nettement moins bon que `temporal_cut`, et moins bon que `greedy_coverage` jusqu'à 200 unités.
- Graines à l'optimum à 400 unités : 4, contre 6 sans croisement et 16 avec `temporal_cut`.
- Descente un peu plus rapide au tout début (coût 20 en 38 unités, contre 42 sans croisement), puis l'écart s'inverse.

## Distance, réparabilité et taille des sous-problèmes

| | `uniform_gene` | `temporal_cut` | **`linear_interpolation`** |
|---|---:|---:|---:|
| Distance au parent le plus proche | 0,119 | 0,061 | 0,084 |
| Distance au parent le plus éloigné | 0,211 | 0,235 | 0,238 |
| Variables libérées par recherche locale (enfant) | — | 21 | **11,5** (mutant : 11,5) |
| Effort par recherche locale (enfant) | — | 1,30 | **0,076** (mutant : 0,075) |
| Faisables après la recherche locale | 31,2 % | 77,8 % | 40,9 % |

| Distance au parent le plus proche | Faisables après, uniforme | temporel | **interpolation** |
|---|---:|---:|---:|
| moins de 0,05 | 70 % | 87 % | **69 %** |
| 0,05 à 0,10 | 33 % | 74 % | **27 %** |
| 0,10 à 0,15 | 10 % | 69 % | **7 %** |
| 0,15 à 0,20 | 1,3 % | 57 % | **1,6 %** |
| 0,20 à 0,25 | 0,2 % | 57 % | **0,6 %** |

**C'est l'expérience qui manquait pour le croisement temporel.** `temporal_cut` et `linear_interpolation` placent leurs enfants à des distances comparables de leurs parents : le parent le plus éloigné est à 0,235 et 0,238. Pourtant, entre 0,15 et 0,25 du parent le plus proche, le croisement temporel fait réparer 57 % de ses enfants, l'interpolation moins de 2 %. La différence est le sous-problème que reçoit la recherche locale :
- enfant temporel : des quarts cassés, tous libérés (D11), soit 21 variables autour de la coupe ;
- enfant interpolé : structurellement faisable, donc un sous-problème ordinaire de 11,5 variables, exactement celui d'un mutant.

À distance égale, la réparabilité de l'interpolation est celle des croisements uniformes, classe par classe.

## Ce que ça change pour la thèse du rapport

1. La garantie de faisabilité structurelle de l'interpolation, un atout sur le papier, est un handicap ici. Un enfant faisable mais mal couvert reçoit un petit sous-problème, insuffisant pour le rapprocher d'un bon horaire.
2. La série renforce l'explication du croisement temporel par la taille et la place du sous-problème de réparation. Elle ne lève pas complètement la confusion avec la recombinaison : le témoin « mutation qui casse les quarts autour d'une période » reste le test direct.
3. Le classement des croisements sur bench_4, à 400 unités : `temporal_cut` (10) ≫ `greedy_coverage` ≈ sans croisement (12) > `uniform_gene` ≈ `linear_interpolation` (14 à 15) > `aligned_uniform` (17).

## Pistes

- `max_weight` plus petit (0,1 ou 0,2) : des enfants plus proches, dans la zone où la réparation ordinaire marche. Ça testerait le bouton de distance, mais au mieux on retrouverait la série sans croisement.
- Combiner l'interpolation avec une libération forcée autour des jalons interpolés ressemblerait au croisement temporel. Il vaut mieux tester directement le témoin de la mutation cassante.

## Limites

- 21 graines, 400 unités, bench_4 seulement, `max_weight` = 0,5 seulement.
- Les distances des témoins `uniform_gene` et `sans_croisement` couvrent leurs 1 000 unités.
