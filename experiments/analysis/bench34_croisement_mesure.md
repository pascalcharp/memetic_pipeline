# Mesure du croisement sur bench_3 et bench_4 (étape 10i, série de référence)

**Questions.**
1. Le croisement `uniform_gene` apporte-t-il quelque chose à la base ALNS (λ = 0,9), à effort égal ?
2. Où se situent ses enfants sur l'axe distance–réparabilité, comparés aux mutants (thèse du rapport : le croisement est un compromis entre la distance aux parents et la réparabilité) ?

**Séries** : 21 graines chacune, ALNS (portefeuilles par défaut, mémoire de la récompense 0,9), recherche libre, configuration économique de Mély, 18 enfants par génération dans les deux variantes.

| Série | NR / NM | Budget | Plafond |
|---|---|---:|---:|
| `bench3_croisement_uniforme` | 3 / 12 (2 enfants par croisement) | 330 unités | 800 générations |
| `bench3_sans_croisement` | 0 / 18 | 330 unités | 800 générations |
| `bench4_croisement_uniforme` | 3 / 12 | 1 000 unités | 1 500 générations |
| `bench4_sans_croisement` | 0 / 18 | 1 000 unités | 1 500 générations |

**Conditions**
- Serveur `xavier-l.dev`, image Docker du projet, copie propre au commit `30d89db` ; du 1ᵉʳ décembre 2026, 22:52 UTC, au 2 décembre, 04:18 UTC, 21 exécutions en parallèle.
- Aucune exécution n'atteint son plafond (au plus 290 générations sur bench_3, 757 sur bench_4) : l'arrêt vient du budget d'effort.
- **Optima prouvés** : 16 (bench_3) et 10 (bench_4).
- Distances normalisées : part des cellules employé × période qui diffèrent, après le meilleur appariement des employés (`src/model/distance.py`). « Faisables après » : faisables après la recherche locale ; « gardés » : présents dans la population après la sélection des survivants de leur génération.

**Outils**
- `python -m experiments.analysis.compare_at_budget bench4_sans_croisement bench4_croisement_uniforme --seeds 21 --budgets 100 300 600 1000` (bench_3 : budgets 50 100 200 330) ;
- `python -m experiments.analysis.analyze_offspring_distances bench3_croisement_uniforme bench3_sans_croisement bench4_croisement_uniforme bench4_sans_croisement` ;
- effort par origine : clé `subproblem_sizes`, champs `origin` et `deterministic_time`, agrégée à la main ;
- nombre de graines à l'optimum : test exact de Fisher, bilatéral.

## Conclusions

1. **Sur bench_3, le croisement n'apporte rien.** Mêmes coûts à tous les budgets, même effort pour atteindre chaque coût.

   | Budget | sans croisement : médiane (min–max) | `uniform_gene` | croisement meilleur / égal / pire | Wilcoxon |
   |---:|---|---|---|---|
   | 50 | 17 (16–20) | 18 (16–21) | 7 / 6 / 8 | p = 0,42 |
   | 100 | 17 (16–19) | 17 (16–20) | 5 / 12 / 4 | p = 0,73 |
   | 200 | 17 (16–18) | 17 (16–19) | 5 / 11 / 5 | p = 1 |
   | 330 | 17 (16–18) | 17 (16–17) | 4 / 13 / 4 | p = 1 |

   Optimum atteint : 5 graines sans croisement, 4 avec (p = 1). Coût 20 en 22 et 23 unités.

2. **Sur bench_4, la série sans croisement fait mieux.** C'est le premier résultat défavorable à `uniform_gene` sur la base ALNS.

   | Budget | sans croisement : médiane (min–max) | `uniform_gene` | croisement meilleur / égal / pire | Wilcoxon |
   |---:|---|---|---|---|
   | 100 | 15 (10–20) | 15 (10–22) | 10 / 1 / 10 | p = 0,56 |
   | 300 | **12** (10–18) | 14 (10–21) | 7 / 2 / 12 | p = 0,046 |
   | 600 | **11** (10–18) | 13 (10–20) | 6 / 3 / 12 | p = 0,035 |
   | 1000 | **11** (10–18) | 12 (10–20) | 7 / 3 / 11 | p = 0,082 |

   - **Optimum atteint par 10 graines sur 21 sans croisement, contre 4 avec** (p = 0,10). Coûts finaux : sans croisement, 10 graines à 10, 3 à 11 ; avec, 4 à 10, 3 à 11, et une queue jusqu'à 20 (trois graines à 18 ou plus).
   - La différence n'est pas un effet de vitesse : l'effort pour atteindre les coûts 40 à 20 est le même (coût 20 en 42 et 45 unités), et les deux séries font à peu près le même nombre de générations (688 et 702 à 1 000 unités). Elle apparaît après 100 unités, quand la population est près des bons horaires.
   - Les deux p-valeurs sous 0,05 (300 et 600 unités) sont à prendre avec les 4 budgets testés : l'écart est constant, mais modeste.

3. **La courbe distance–réparabilité explique le résultat : la moitié des enfants du croisement sont trop loin de leurs parents pour être réparés, et un tiers sont des quasi-copies d'un parent.**

   | Distance au parent le plus proche | bench_3 : part des enfants | faisables après | gardés | bench_4 : part | faisables après | gardés |
   |---|---:|---:|---:|---:|---:|---:|
   | moins de 0,05 (quasi-copie) | 41 % | 86,6 % | 54,6 % | 35 % | 70,3 % | 53,5 % |
   | 0,05 à 0,10 | 17 % | 60,0 % | 32,9 % | 16 % | 33,2 % | 27,8 % |
   | 0,10 et plus | 42 % | 15,2 % | 28,9 % | **49 %** | **2,5 %** | 21,6 % |

   Détail par classe de 0,05 sur bench_4 : 70 %, 33 %, 10 %, 1,3 %, 0,2 %, puis 0 % de faisables après la recherche locale.
   - **La réparabilité s'effondre avec la distance.** Au-delà de 0,15 sur bench_4 (un peu plus de 7 cellules sur 48 de chaque ligne, en moyenne), la recherche locale ne répare presque plus rien.
   - **Ces enfants coûtent autant que les autres** (0,072 unité par appel, contre 0,073 pour les mutants) : sur bench_4, environ 15 % de l'effort de la série (49 % des enfants du croisement, qui prennent 30 % de l'effort) va à des enfants qui ne seront presque jamais faisables. Un sur cinq survit pourtant à la sélection, infaisable, et occupe une place de la population.
   - **À l'autre bout, 35 à 41 % des enfants sont à moins de 0,05 d'un parent** : réparables et gardés, mais ce sont presque des mutants sans mutation. Ils ne font pas mieux que les vrais mutants de la série sans croisement (gardés : 46 % sur bench_4).
   - **La « bonne » classe, 0,05 à 0,10, ne reçoit que 16 à 17 % des enfants.** C'est le compromis de la thèse : assez loin pour explorer, assez près pour être réparé. `uniform_gene` le rate par construction.
   - Sur bench_3, plus petit (6 employés, 3 activités), la recherche locale répare encore 15 % des enfants lointains : le croisement y est neutre plutôt que nuisible.

4. **Les mutants sont dans la zone réparable, mais réparés moins souvent qu'on ne le croirait.** `shift_start` place ses enfants à 0,025 (bench_4) et 0,035 (bench_3) de leur parent. La recherche locale les déplace ensuite davantage (0,06 à 0,07) qu'elle ne les rapproche. Ils sont faisables après la recherche locale dans 30 % (bench_4) et 47 % (bench_3) des cas, et gardés dans 42 à 46 %. Sans croisement, le mémétique est une LNS avec population et petites perturbations ; avec l'ALNS, c'est ce qui marche le mieux sur bench_4.

5. **Le défaut d'alignement (D3) est visible dans les vraies exécutions, et il pousse les enfants vers la zone lointaine.**
   - Un enfant « entre » ses parents vérifie `plus proche + plus éloigné = distance des parents`. Pour `uniform_gene`, la somme dépasse : 0,119 + 0,211 = 0,330 contre 0,302 sur bench_4 ; 0,096 + 0,188 = 0,284 contre 0,257 sur bench_3.
   - Pour un enfant « entre » ses parents, la distance au plus proche ne peut pas dépasser la moitié de la distance des parents (0,15 en moyenne sur bench_4). Or 38 % des enfants de `uniform_gene` sont au-delà de 0,15 sur bench_4.
   - **Prédiction pour `aligned_uniform`** (PR #41) : la masse au-delà de 0,15 doit se reporter sous 0,15, donc vers la zone où la réparation fonctionne encore. Si la thèse tient, la part des enfants faisables après la recherche locale doit monter, et le coût sur bench_4 doit rejoindre au moins celui de la série sans croisement.

6. **Référence pour la suite de 10i.** `bench4_sans_croisement` est la barre à franchir : un croisement n'est utile que s'il fait mieux que la même base sans croisement, à effort égal. bench_3 discrimine peu (tous les cas plafonnent à 16–17) ; bench_4 est l'instance qui tranche.

## Remarques

- **Redémarrages fréquents** : 57 à 59 redémarrages médians par exécution sur bench_4 (stagnation de 10 générations), soit environ un toutes les 12 générations. La population est souvent réinitialisée, ce qui limite ce qu'un croisement peut exploiter. Hors du champ de cette série ; à garder en tête si un croisement « doux » ne suffit pas.
- Effort par origine : sur bench_4, le croisement prend 30 % de l'effort, les mutations 61 %, les redémarrages 8 %. Sans croisement : mutations 92 %, redémarrages 8 %.

## Tableaux

### Générations dans le budget (médiane, min–max)

| Budget | `bench3_sans_croisement` | `bench3_croisement_uniforme` | | Budget | `bench4_sans_croisement` | `bench4_croisement_uniforme` |
|---:|---:|---:|---|---:|---:|---:|
| 50 | 29 (20–43) | 33 (22–42) | | 100 | 63 (54–75) | 67 (57–79) |
| 100 | 62 (46–83) | 72 (49–80) | | 300 | 199 (175–225) | 207 (182–219) |
| 200 | 134 (107–175) | 143 (112–177) | | 600 | 410 (370–454) | 426 (374–447) |
| 330 | 233 (180–287) | 242 (195–289) | | 1000 | 688 (624–756) | 702 (627–751) |

### Effort médian pour atteindre un coût (21 graines sur 21 l'atteignent dans chaque série)

| Coût visé | bench_3 sans croisement | bench_3 `uniform_gene` | bench_4 sans croisement | bench_4 `uniform_gene` |
|---:|---:|---:|---:|---:|
| 40 | 10 | 10 | 18 | 19 |
| 30 | 13 | 13 | 24 | 25 |
| 25 | 16 | 16 | 30 | 30 |
| 20 | 22 | 23 | 42 | 45 |

### Par opérateur (toutes graines)

| Série | Opérateur | Enfants | Plus proche avant | Plus éloigné avant | Plus proche après | Déplacement | Faisables avant | Faisables après | Améliorés | Gardés | Distance des parents | Équilibre |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bench3, `uniform_gene` | croisement | 30 342 | 0,096 | 0,188 | 0,135 | 0,075 | 34,7 % | 52,0 % | 79,7 % | 40,1 % | 0,257 | 0,303 |
| bench3, `uniform_gene` | `shift_start` | 60 684 | 0,034 | 0,034 | 0,094 | 0,067 | 30,0 % | 45,5 % | 81,2 % | 37,1 % | — | — |
| bench3, sans croisement | `shift_start` | 88 272 | 0,035 | 0,035 | 0,095 | 0,067 | 31,5 % | 46,5 % | 80,4 % | 39,5 % | — | — |
| bench4, `uniform_gene` | croisement | 88 428 | 0,119 | 0,211 | 0,158 | 0,074 | 17,9 % | 31,2 % | 88,5 % | 33,7 % | 0,302 | 0,328 |
| bench4, `uniform_gene` | `shift_start` | 176 856 | 0,025 | 0,025 | 0,085 | 0,065 | 18,3 % | 24,9 % | 82,7 % | 44,5 % | — | — |
| bench4, sans croisement | `shift_start` | 260 082 | 0,025 | 0,025 | 0,081 | 0,061 | 22,8 % | 29,9 % | 79,4 % | 41,9 % | — | — |

### Croisement par classe de distance au parent le plus proche, bench_4

| Classe | Enfants | Faisables après | Gardés |
|---:|---:|---:|---:|
| 0,00 | 30 806 | 70,3 % | 53,5 % |
| 0,05 | 14 550 | 33,2 % | 27,8 % |
| 0,10 | 8 838 | 10,5 % | 21,6 % |
| 0,15 | 10 314 | 1,3 % | 22,0 % |
| 0,20 | 11 560 | 0,2 % | 22,3 % |
| 0,25 | 9 860 | 0,0 % | 21,0 % |
| 0,30 | 2 490 | 0,0 % | 18,7 % |
| 0,35 | 10 | 0,0 % | 0,0 % |

### Coûts finaux

| Série | Coûts finaux des 21 graines | À l'optimum |
|---|---|---:|
| `bench3_sans_croisement` | 16 ×5, 17 ×15, 18 | 5 |
| `bench3_croisement_uniforme` | 16 ×4, 17 ×17 | 4 |
| `bench4_sans_croisement` | 10 ×10, 11 ×3, 12 ×3, 13, 14, 16 ×2, 18 | 10 |
| `bench4_croisement_uniforme` | 10 ×4, 11 ×3, 12 ×4, 13 ×4, 14 ×2, 15, 18, 20 ×2 | 4 |
