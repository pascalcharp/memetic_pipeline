# bench_4 : interdiction de l'inceste, couples de parents distants (étape 10i)

## 1. Question

Avec le croisement temporel, une part des enfants sont des quasi-copies d'un parent : 37 % sont à moins de 0,05 de leur parent le plus proche sans appariement des employés, 57 % avec (`bench4_croisement_sans_appariement.md`). Refuser les couples de parents trop proches (`distant_pairs`, seuil 0,10) évite-t-il cet effort perdu ?

Demande de Pascal, 2026-12-04.

## 2. Protocole

- Deux séries de 21 graines (0 à 20), serveur, commit `fb77787`, en parallèle (11 processus chacune) :
  - `bench4_parents_distants` : distance des parents **sans** appariement des employés (`align = false`, comme le croisement) ;
  - `bench4_parents_distants_apparies` : distance des parents **avec** appariement (`align = true`). Le croisement, lui, reste sans appariement.
- Réglages de `bench4_croisement_sans_appariement`, qui sert de base, plus le sélecteur `distant_pairs` (`min_distance` 0,10, `max_tries` 10) autour du tournoi de taille 2.
- Comparaison graine par graine (`compare_at_budget`, test de Wilcoxon apparié, loi exacte).

## 3. Résultats

### Graines à l'optimum (10)

| Budget | Avec appariement (`bench4_croisement_temporel`) | Sans appariement (base) | Parents distants | Parents distants, distance appariée |
|---:|---:|---:|---:|---:|
| 100 | 2 | 6 | 6 | 6 |
| 150 | 8 | 9 | 13 | 13 |
| 200 | 12 | 15 | 17 | 17 |
| 300 | 16 | 18 | 18 | 19 |
| 400 | 16 | 19 | **21** | **21** |

Effort médian pour atteindre l'optimum : 129 unités, contre 152 pour la base. Sur les 19 graines que les deux atteignent, l'écart n'est pas significatif (9 graines moins chères, 7 plus chères ; p = 0,94). Le gain tient surtout aux deux graines difficiles de la base (13 et 15, bloquées à 12), que les deux séries résolvent. Test des signes sur l'optimum à 400 unités : 2 graines gagnées, aucune perdue (p = 0,5).

### Coût dans le budget (médiane ; graines où le levier fait mieux / égal / pire)

| Budget | Base | Parents distants | Mieux / égal / pire | p |
|---:|---:|---:|---|---:|
| 50 | 14 | 16 | 2 / 15 / 4 | 0,56 |
| 100 | 11 | 11 | 7 / 8 / 6 | 0,63 |
| 150 | 11 | 10 | 8 / 10 / 3 | 0,066 |
| 200 | 10 | 10 | 5 / 13 / 3 | 0,34 |
| 400 | 10 | 10 | 2 / 19 / 0 | 0,5 |

La série à distance appariée donne les mêmes chiffres, à une graine près à 300 unités.

### Le sélecteur et les enfants

| | Base | Parents distants | Distance appariée |
|---|---:|---:|---:|
| Couples formés | — | 1 209 | 1 224 |
| Tirages refusés par couple | — | 0,19 | 0,24 |
| Replis (aucun candidat assez loin) | — | 0 % | 0,1 % |
| Distance moyenne des couples retenus | — | 0,611 (sans appariement) | 0,418 (appariée) |
| Enfants de croisement | 3 246 | 2 418 | 2 448 |
| Distance au parent le plus proche, avant la recherche locale | 0,118 | 0,158 | 0,159 |
| Faisables avant la recherche locale | 27 % | 7 % | 8 % |
| Faisables après | 81 % | 80 % | 79 % |
| Améliorés par la recherche locale | 76 % | 93 % | 92 % |
| Gardés par la sélection | 48 % | 50 % | 49 % |
| Générations à 400 unités (médiane) | 23 | 18 | 18 |

## 4. Interprétation

Le sélecteur refuse peu : environ un tirage sur cinq couples, et presque jamais de repli. Les deux distances donnent presque les mêmes séries : 8 graines ont exactement la même trajectoire. Le seuil n'écarte donc presque que les couples formés d'un individu avec lui-même. Le tournoi tire avec remise dans une population de 18, et la sélection des survivants n'y laisse pas de doublons ; la distance 0 vient surtout d'un même individu tiré deux fois. Dans la base, ces couples donnent deux copies exactes du parent, que la recherche locale ne fait que retoucher.

Une fois ces couples retirés, tous les enfants sont de vrais croisements. Ils sont plus loin de leurs parents (0,158 contre 0,118) et presque jamais faisables avant la réparation (7 %). Pourtant, ils sont aussi souvent réparés (80 %) et plus souvent améliorés (93 % contre 76 %). Chaque génération coûte plus cher (18 générations contre 23), mais la recherche finit mieux : 21 graines sur 21 à l'optimum, contre 19.

Le gain va dans le même sens que celui de l'abandon de l'appariement, sans être significatif à lui seul (p = 0,5 sur l'optimum, p = 0,066 à 150 unités). Il confirme la lecture de `bench4_croisement_sans_appariement.md` : sur bench_4, les enfants proches de leurs parents sont de l'effort perdu, et le croisement temporel gagne à s'éloigner tant que la recherche locale répare. Les deux changements réunis (sans appariement, parents distants) font passer la configuration retenue de 16 à 21 graines sur 21 à l'optimum, en 400 unités.

L'effort reste bien plus élevé que celui du témoin CP-SAT monothread : environ 130 unités médianes pour l'optimum de bench_4, contre 10 au plus (`rapport/results.tex`).

## 5. Données

42 résultats dans `experiments/results/2026-12-04/` (`bench4_parents_distants_s*`, `bench4_parents_distants_apparies_s*`), entrées dans l'EXPLOG. Commandes :

    python -m experiments.analysis.compare_at_budget bench4_croisement_sans_appariement bench4_parents_distants --budgets 50 100 150 200 300 400
    python -m experiments.analysis.compare_at_budget bench4_croisement_sans_appariement bench4_parents_distants_apparies --budgets 50 100 150 200 300 400
    python -m experiments.analysis.analyze_offspring_distances bench4_croisement_sans_appariement bench4_parents_distants bench4_parents_distants_apparies

Les totaux du sélecteur viennent du champ `parent_pairing` des fichiers de résultats.
