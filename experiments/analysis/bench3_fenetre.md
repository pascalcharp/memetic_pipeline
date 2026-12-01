# Recherche libre et fenêtre temporelle sur bench_3 (étape 10k)

**Question.** La recherche libre de CP-SAT et le voisinage par fenêtre temporelle (`time_window`) améliorent-ils la configuration économique de Mély sur bench_3, à effort égal ?

**Séries** : 21 graines chacune, arrêtées à 330 unités de temps déterministe cumulé.

| Série | Recherche | Voisinage d'amélioration | Réparation |
|---|---|---|---|
| `bench3_base_budget` (base) | fixe | 1 employé entier | 1 employé entier |
| `bench3_libre_k1` | libre | 1 employé entier | 1 employé entier |
| `bench3_libre_k3` | libre | 3 employés entiers | 3 employés entiers |
| `bench3_fenetre_k24` | libre | fenêtre d'au plus 24 variables | 1 employé entier |

**Conditions**
- Même serveur (`xavier-l.dev`, 32 cœurs), même image Docker : Python 3.13.18, MiniZinc 2.10.0, CP-SAT 9.15, minizinc 0.10.0, numpy 2.5.5.
- Copies propres (`git_dirty` faux). La base a été produite au commit `20be03e`, les trois nouvelles séries au commit `d437c39`. Le code de la base n'a pas changé entre les deux, et la base garde ses trajectoires avec l'option de recherche libre désactivée.
- Pendant les nouvelles séries, Xavier occupait environ 20 cœurs avec ses propres exécutions. Ça allonge le temps réel, mais pas l'effort mesuré.

**Optimum prouvé** : 16.

**Outils** :
- `python -m experiments.analysis.compare_at_budget BASE LEVIER --budgets 100 200 330` : le coût d'une exécution dans un budget est le meilleur coût à la fin de la dernière génération qui tient dans ce budget ;
- `python -m experiments.analysis.analyze_subproblem_sizes SÉRIE`.

## Conclusions

1. **La recherche libre seule aide peu** (`libre_k1` contre la base). Les appels sont moins chers, ce qui donne 129 générations au lieu de 80 dans le budget. Mais avec un seul employé libéré, les horaires ne deviennent pas meilleurs :

   | Budget | Base | `libre_k1` | Wilcoxon |
   |---:|---:|---:|---:|
   | 100 | 38 | 32 | p = 0,03 |
   | 330 | 30 | 29 | p = 0,28 |

2. **La fenêtre est le vrai levier** (`fenetre_k24` contre `libre_k1` ; seul le voisinage d'amélioration change). Elle gagne sur les 21 graines à 100, à 200 et à 330 unités (p = 9,5·10⁻⁷, la plus petite valeur possible avec 21 graines) :

   | Budget | `libre_k1` | `fenetre_k24` |
   |---:|---:|---:|
   | 100 | 32 | **18** |
   | 330 | 29 | **17** |

   - À 330 unités, **toutes les graines finissent à 16 ou 17**, et 4 atteignent l'optimum prouvé. La base finit entre 22 et 48, et aucune graine de `libre_k1` ne descend sous 23.
   - La fenêtre va aussi beaucoup plus vite. Les 21 graines atteignent un coût de 25 en 41 unités médianes (`libre_k1` : 7 graines, en 228 unités), et un coût de 20 en 59 unités (aucune graine de la base ni de `libre_k1` n'y arrive).

3. **Trois employés entiers en recherche libre font presque aussi bien, mais sans évolution** (`libre_k3`).
   - À 330 unités, la médiane est de 18, contre 30 pour la base (20 graines gagnées sur 21, p = 1,9·10⁻⁶).
   - Mais chaque appel coûte 3,5 unités, si bien que l'exécution ne fait que **4 générations**. À 100 unités, aucune exécution n'a terminé sa première génération, et le meilleur individu a encore une cellule découverte. C'est presque de la recherche à grand voisinage pure par CP-SAT : l'algorithme génétique n'y joue plus de rôle.
   - La fenêtre reste meilleure à 330 unités : médiane 17 contre 18, 17 graines gagnées, 3 égales et 1 perdue (p = 6,1·10⁻⁵). Elle garde aussi 75 générations d'évolution.

4. **La division du travail fonctionne** (`analyze_subproblem_sizes bench3_fenetre_k24`).

   | Famille | Part des appels (médiane par graine) | Part de l'effort | Effort par appel | Appels qui améliorent |
   |---|---|---|---|---|
   | Réparations (1 employé, 9 variables) | 83 % | 57 % | 0,16 unité | 87 % |
   | Fenêtres (21 à 24 variables surtout) | 17 % | 42 % | 0,58 unité | 30 % |

   Les réparations améliorent presque toujours, parce qu'elles partent d'enfants et de mutants avec des cellules découvertes. Les fenêtres partent d'horaires déjà réparés, et en améliorent encore 30 %.

   Le classement se fait par la taille : une fenêtre de 9 ou 18 variables exactement serait comptée parmi les réparations. Aucune fenêtre de moins de 19 variables n'a été observée, donc l'erreur est nulle ici.

## Effort pour atteindre un coût

Médiane parmi les graines qui l'atteignent ; entre parenthèses, le nombre de graines sur 21 qui y arrivent.

| Coût visé | Base | `libre_k1` | `libre_k3` | `fenetre_k24` |
|---:|---|---|---|---|
| 40 | 86 (19) | 44 (20) | 134 (21) | **33 (21)** |
| 30 | 111 (13) | 89 (14) | 165 (21) | **39 (21)** |
| 25 | 122 (4) | 228 (7) | 207 (21) | **41 (21)** |
| 20 | — (0) | — (0) | 270 (18) | **59 (21)** |

## Coût dans le budget, quartiles

Quartiles min / Q1 / médiane / Q3 / max. « infaisable » : le meilleur individu a encore une cellule découverte.

| Budget | Base | `libre_k1` | `libre_k3` | `fenetre_k24` |
|---:|---|---|---|---|
| 100 | 22 / 30 / 38 / 46 / 51 | 25 / 29 / 32 / 37 / 45 | infaisable (aucune génération terminée) | 16 / 17 / 18 / 19 / 20 |
| 200 | 22 / 28 / 35 / 38 / 50 | 24 / 28 / 31 / 34 / 44 | 17 / 21 / 26 / 30 / infaisable | 16 / 17 / 17 / 17 / 18 |
| 330 | 22 / 27 / 30 / 35 / 48 | 23 / 25 / 29 / 32 / 43 | 16 / 18 / 18 / 20 / 26 | 16 / 17 / 17 / 17 / 17 |

**Générations dans le budget de 330** (médiane) : base 80, `libre_k1` 129, `libre_k3` 4, `fenetre_k24` 75.

## Limites et suites

- **Une seule instance.** L'essai exploratoire sur bench_4 et bench_5 est en cours (TASKS.md). Au Mac, la fumée de la graine 0 a atteint l'optimum de bench_4 (10) avec la fenêtre. Sur bench_5, en revanche, une réparation par 1 employé ne suffit pas à couvrir une cellule sans personne, et la fenêtre ne s'active jamais. D'où les variantes de réparation par 2 et 3 employés dans la série exploratoire.
- **Un seul réglage de la fenêtre** (K = 24, venu de la calibration). K = 16 et K = 28 restent à essayer.
- **Le témoin fort** (CP-SAT avec son portefeuille, 10j) n'est pas encore mesuré. Le témoin de 10g (CP-SAT sur un thread) a tourné en recherche fixe.
- **Effort.** Tout est mesuré en temps déterministe de CP-SAT. Le temps réel est indicatif et a été perturbé par les autres exécutions du serveur.
