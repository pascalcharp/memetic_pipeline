# Bench_4 - Recherche locale initiale

## Objectif

Evaluer l'interet d'appliquer la recherche locale
aux individus de la population initiale.

## Protocole

Les configurations economique et sans_ls sont
comparees sur les memes 21 graines.

Les parametres communs sont :

- Population : 18.
- Generations : 26.
- Recombinaisons : 3.
- Mutations : 12.
- Voisinage : 1.
- Budget deterministe : 5.
- Stagnation : 10.
- Croisement : uniform_gene.
- Mutation : shift_start.
- Tournoi : 2.
- Elite : 1.

Seule l'activation de la recherche locale initiale
differe entre les deux configurations.

## Resultats finaux

| Indicateur | Avec LS | Sans LS |
|---|---:|---:|
| Solutions faisables | 20/21 | 20/21 |
| Solutions propres | 20/21 | 20/21 |
| Cout minimal propre | 26 | 35 |
| Cout maximal propre | 55 | 102 |
| Cout moyen propre | 42.00 | 57.30 |
| Cout median propre | 43 | 56 |
| Cout median global | 44 | 59 |
| Ecart-type propre | 7.60 | 14.40 |
| SolveTime moyen (s) | 153.51 | 152.45 |
| Temps deterministe moyen | 150.48 | 150.14 |
| Propagations moyennes (millions) | 419.03 | 418.33 |
| Appels moyens | 486 | 468 |

Les moyennes propres sont calculees uniquement
sur les solutions faisables sans violation quasi dure.

Les mesures d'effort incluent toutes les executions.

La graine 9 est non faisable avec LS initiale.
La graine 0 est non faisable sans LS initiale.

## Comparaison appariee

L'activation de la recherche locale initiale donne :

- 18 ameliorations sur 21.
- Aucune egalite.
- 3 degradations.

Sur les 19 paires dont les deux solutions sont propres,
la difference moyenne est de -16.58 et la difference
mediane de -15.

Le test de Wilcoxon sur les couts globaux donne :

- p brute = 0.001037.
- p ajustee par Holm = 0.005183.

La difference est statistiquement significative.

Sur les seules paires propres, le test donne une
valeur p brute de 0.000042.

Ce dernier test est complementaire, car la selection
des paires depend des resultats observes.

## Convergence

| Indicateur | Avec LS | Sans LS |
|---|---:|---:|
| Premiere generation faisable mediane | 8 | 9 |
| Derniere amelioration mediane | 23 | 24 |

La premiere generation faisable est calculee parmi
les executions ayant atteint la faisabilite.

La recherche locale initiale ne produit pas
directement d'individus faisables sur bench_4.

Son interet semble donc resider dans l'amelioration
des individus servant de point de depart aux
generations suivantes.

## Comparaison a effort egal

### Temps deterministe cumule

| Budget | Mediane Sans LS | Faisables Sans LS | Mediane Avec LS | Faisables Avec LS | p brute |
|---|---:|---:|---:|---:|---:|
| 50 | 21000158 | 0/21 | 23000176 | 0/21 | 0.202917 |
| 75 | 7000139 | 3/21 | 10000125 | 2/21 | 0.137283 |
| 100 | 2000069 | 12/21 | 3000068 | 7/21 | 0.726955 |

### Propagations cumulees

| Budget | Mediane Sans LS | Faisables Sans LS | Mediane Avec LS | Faisables Avec LS | p brute |
|---|---:|---:|---:|---:|---:|
| 100000000 | 31000126 | 0/21 | 37000211 | 0/21 | 0.075980 |
| 200000000 | 7000192 | 2/21 | 11000084 | 2/21 | 0.038438 |
| 250000000 | 3000112 | 9/21 | 3000130 | 5/21 | 0.373725 |

Les comparaisons a faible effort ne montrent pas
d'avantage systematique de la recherche locale
initiale.

Sans recherche locale initiale, davantage de
generations peuvent etre realisees au debut pour
un meme budget d'effort du solveur.

Les valeurs p de ces comparaisons sont exploratoires
et non corrigees pour les comparaisons multiples.

## Conclusion

La recherche locale initiale est retenue pour la
configuration economique de bench_4 a 26 generations.

Elle ameliore significativement les couts finaux,
sans augmentation importante de l'effort total
moyen observe.

Son avantage ne peut toutefois pas etre generalise
aux budgets d'effort faibles.

L'effet de la recherche locale initiale avec un
voisinage de taille 2 n'a pas ete evalue.

## Reproductibilite

    python -m experiments.analysis.analyze_bench4
    python -m experiments.analysis.analyze_bench4_effort
