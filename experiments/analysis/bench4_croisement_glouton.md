# Croisement glouton guidé par la couverture sur bench_4 (étape 10i, série allégée)

**Date** : 2026-12-02. **Série** : `bench4_croisement_glouton`, 21 graines (0 à 20), serveur, commit `e7409ed`, 45 minutes par exécution (médiane).

**Réglages** : protocole allégé de `bench4_croisement_aligne.md` : population 18, NR = 3, NM = 12, mutation `shift_start`, ALNS à λ = 0,9, recherche libre, arrêt à 400 unités. Seul le croisement change : `greedy_coverage`, `candidate_count` = 2.

**Comparaison** : `bench4_sans_croisement`, `bench4_croisement_uniforme` (tronqués à 400 unités) et `bench4_croisement_aligne`, mêmes graines, même machine (`compare_at_budget`).

## Coût dans le budget

| Budget | Sans croisement (médiane) | `uniform_gene` | `aligned_uniform` | `greedy_coverage` | p, sans vs glouton | p, uniforme vs glouton | p, aligné vs glouton |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 15 | 15 | 17 | **14** | 0,34 | 0,32 | 0,037 |
| 200 | 13 | 14 | 17 | 14 | 0,46 | 0,35 | 0,027 |
| 300 | 12 | 14 | 17 | **12** | 0,18 | 0,19 | 0,0049 |
| 400 | 12 | 14 | 17 | **12** | 0,33 | 0,14 | 0,0038 |

- **Premier croisement qui égale la série sans croisement** : même médiane à 300 et 400 unités, aucun écart significatif. Les deux autres croisements perdaient (`uniform_gene` : p = 0,035 à 600 unités dans la série de mesure ; `aligned_uniform` : p = 0,0011).
- **Nettement meilleur que `aligned_uniform`** (p = 0,004 à 400 unités, 14 graines gagnées sur 21).
- Meilleur que `uniform_gene` en tendance (13 graines gagnées sur 21 à 400 unités), sans être significatif (p = 0,14).
- Graines à l'optimum (10) à 400 unités : 3, contre 6 sans croisement et 2 pour les deux autres croisements.

**Il descend plus vite au début.**

| Coût visé | Effort médian, sans croisement | Effort médian, glouton |
|---:|---:|---:|
| 30 | 24 | 21 |
| 25 | 30 | 26 |
| 20 | 42 | **33** |

À la fin de la première époque (avant tout restart), le meilleur coût médian vaut 15, contre 17 sans croisement, 16 avec `uniform_gene` et 19 avec `aligned_uniform`. Ensuite, le glouton améliore autant que les autres croisements (45 améliorations dans les 400 unités, contre 41 et 42) et moins que la série sans croisement (62). L'avance du départ se perd donc après les restarts.

## Distance et réparabilité

| | `uniform_gene` | `aligned_uniform` | `greedy_coverage` |
|---|---:|---:|---:|
| Distance au parent le plus proche (moyenne) | 0,119 | 0,102 | 0,081 |
| Enfants faisables avant la recherche locale | 17,9 % | 18,1 % | **39,2 %** |
| Enfants faisables après | 31,2 % | 31,7 % | **53,9 %** |
| Enfants gardés par la sélection | 33,7 % | 35,3 % | **48,2 %** |

Le glouton ne coûte pas plus cher : il fait autant de générations que la série sans croisement dans le budget (médiane 272 contre 269).

| Distance au parent le plus proche | Faisables après, uniforme | aligné | **glouton** |
|---|---:|---:|---:|
| moins de 0,05 | 70 % | 71 % | **83 %** |
| 0,05 à 0,10 | 33 % | 30 % | **52 %** |
| 0,10 à 0,15 | 10 % | 8 % | **30 %** |
| 0,15 à 0,20 | 1,3 % | 1,8 % | **14 %** |

**C'est le résultat principal de la série.** À distance égale, les enfants gloutons se réparent deux à dix fois plus souvent. Pour les deux croisements uniformes, la réparabilité ne dépendait que de la distance. Le glouton montre qu'elle dépend aussi de la **qualité de départ** de l'enfant : un enfant construit pour couvrir la demande part avec moins de cellules découvertes, et la recherche locale, guidée par la couverture, a moins à réparer.

## Ce que ça change pour la thèse du rapport

Le compromis n'est pas seulement « distance contre réparabilité ». Le rayon de réparation n'est pas une constante du problème : il s'élargit quand l'enfant est construit avec l'information du coût. Un croisement peut donc s'éloigner davantage de ses parents s'il construit des enfants qui couvrent bien la demande.

## Conséquences

1. `greedy_coverage` devient le croisement de référence : il égale la série sans croisement, et descend plus vite au début.
2. Son avance se perd après les restarts. Ça rejoint l'analyse des restarts mise de côté (seuil de stagnation de 10 générations, mémoire `restart-analysis-backburner`).
3. Pistes à tester plus tard :
   - `candidate_count` = 1 ou 3 (plus ou moins glouton) ;
   - glouton combiné à l'interpolation : prendre l'essentiel d'un parent et compléter par les quarts de l'autre qui couvrent le mieux.

## Limites

- 21 graines, 400 unités, bench_4 seulement.
- Les distances des témoins `uniform_gene` et `sans_croisement` couvrent leurs 1 000 unités.
- Aucun écart significatif avec la série sans croisement : « égale » veut dire « pas de différence détectée sur 21 graines ».
