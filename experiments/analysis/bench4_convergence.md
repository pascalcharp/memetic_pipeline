# Bench_4 - Convergence, faisabilite et diversite

## Objectif

Analyser l'evolution des populations au cours des
26 generations et determiner si les executions
semblent avoir atteint un plateau.

Les six configurations de bench_4 sont analysees
sur 21 graines chacune.

## Premiere generation faisable

| Configuration | Executions ayant atteint la faisabilite | Minimum | Mediane | Maximum |
|---|---:|---:|---:|---:|
| Economique | 20/21 | 5 | 8 | 15 |
| Budget | 20/21 | 5 | 8 | 15 |
| Voisinage | 21/21 | 9 | 15 | 20 |
| Candidate | 21/21 | 4 | 9 | 12 |
| Qualite | 21/21 | 6 | 11 | 15 |
| Sans LS | 20/21 | 4 | 9 | 21 |

Les statistiques excluent les executions n'ayant
jamais atteint la faisabilite.

Le voisinage de taille 2 avec un budget de 5
atteint la faisabilite plus tard en nombre de
generations que la configuration economique.

Augmenter le budget deterministe de 5 a 10 pour
ce voisinage reduit la generation mediane de
premiere faisabilite de 15 a 9.

## Evolution du meilleur cout de la population

| Generation | Economique | Budget | Voisinage | Candidate | Qualite | Sans LS |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 42000135 | 42000135 | 45000152 | 38000160 | 38000160 | 70000240 |
| 5 | 5000122 | 5000122 | 24000129 | 8000062 | 12000110 | 7000130 |
| 10 | 1000084 | 1000104 | 9000106 | 90 | 2000035 | 1000127 |
| 15 | 65 | 62 | 1000054 | 42 | 47 | 88 |
| 20 | 50 | 53 | 45 | 34 | 37 | 63 |
| 26 | 44 | 43 | 33 | 28 | 31 | 59 |

Chaque valeur est la mediane des meilleurs couts
des populations a la generation indiquee.

Les couts incluent les penalites. Les reductions
importantes observees au debut correspondent
principalement a la reparation des violations.

Les comparaisons par generation ne constituent
pas des comparaisons a effort egal.

## Derniere amelioration

| Configuration | Mediane | Minimum | Maximum | Derniere amelioration a G24 ou apres |
|---|---:|---:|---:|---:|
| Economique | 23 | 18 | 26 | 9/21 |
| Budget | 23 | 18 | 26 | 10/21 |
| Voisinage | 25 | 20 | 26 | 16/21 |
| Candidate | 24 | 21 | 26 | 14/21 |
| Qualite | 24 | 17 | 26 | 12/21 |
| Sans LS | 24 | 10 | 26 | 12/21 |

La derniere amelioration correspond a la derniere
generation ayant etabli un nouveau record de cout.

Au total, 73 executions sur 126 ameliorent encore
leur meilleur cout a la generation 24 ou apres.

La limite de 26 generations semble donc tronquer
une partie importante des trajectoires.

Cela ne prouve toutefois pas que les executions
prolongees produiraient de meilleures solutions.

## Diversite genotypique et phenotypique

| Configuration | Diversite genotypique initiale | Diversite genotypique finale moyenne |
|---|---:|---:|
| Economique | 1.00 | 1.00 |
| Budget | 1.00 | 1.00 |
| Voisinage | 1.00 | 0.8175 |
| Candidate | 1.00 | 0.7222 |
| Qualite | 1.00 | 0.7487 |
| Sans LS | 1.00 | 1.00 |

La diversite genotypique diminue davantage avec
les voisinages de taille 2.

La diversite phenotypique reste maximale aux
points initial et final observes. Cette mesure
distingue donc peu les configurations.

## Diversite des couts

| Generation | Economique | Budget | Voisinage | Candidate | Qualite | Sans LS |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 18 | 18 | 18 | 18 | 18 | 18 |
| 5 | 18 | 18 | 18 | 18 | 18 | 18 |
| 10 | 17 | 17 | 18 | 17 | 18 | 17 |
| 15 | 16 | 16 | 17 | 14 | 16 | 15 |
| 20 | 14 | 14 | 15 | 11 | 12 | 14 |
| 26 | 12 | 11 | 9 | 8 | 7 | 12 |

Les valeurs correspondent au nombre median de
couts distincts dans une population de 18 individus.

Les configurations avec un voisinage de taille 2
presentent une concentration plus importante des
couts au cours des dernieres generations.

Deux individus de meme cout ne correspondent pas
necessairement au meme horaire.

## Effet de la recherche locale sur la faisabilite

Les taux suivants sont calcules en regroupant
les individus observes dans les 21 executions.

Les gains sont exprimes en points de pourcentage.

| Configuration | Croisement avant | Apres | Gain | Mutation avant | Apres | Gain |
|---|---:|---:|---:|---:|---:|---:|
| Economique | 30.43 % | 35.84 % | 5.40 | 18.30 % | 24.44 % | 6.14 |
| Budget | 30.98 % | 36.26 % | 5.28 | 17.96 % | 23.75 % | 5.78 |
| Voisinage | 6.38 % | 8.42 % | 2.05 | 7.91 % | 11.63 % | 3.72 |
| Candidate | 12.33 % | 17.12 % | 4.79 | 16.61 % | 24.50 % | 7.89 |
| Qualite | 11.54 % | 16.21 % | 4.67 | 13.74 % | 21.25 % | 7.51 |
| Sans LS | 23.08 % | 27.11 % | 4.03 | 14.30 % | 18.77 % | 4.47 |

Les ecarts mineurs entre les gains et la difference
des taux affiches proviennent des arrondis.

La recherche locale ameliore les taux agreges
de faisabilite apres croisement et mutation.

Les taux avant recherche locale dependent toutefois
de l'etat des populations et des operateurs.
Ils ne permettent pas d'isoler un effet causal
entre configurations.

## Redemarrages

Aucun redemarrage n'est observe dans les cinq
configurations utilisant la recherche locale
initiale.

La configuration sans_ls presente une moyenne
de 0.1429 redemarrage par execution.

L'absence de redemarrages ne permet pas de conclure
que le seuil de stagnation est optimal.

## Conclusion

Les resultats indiquent que :

- La convergence demeure active en fin d'execution.
- Les voisinages de taille 2 reduisent davantage
  la diversite genotypique et la diversite des couts.
- La recherche locale ameliore les taux agreges
  de faisabilite apres les operateurs genetiques.
- Une prolongation des executions constitue une
  piste pertinente pour les travaux futurs.

La comparaison a effort egal reste necessaire
pour distinguer vitesse de convergence en
generations et efficacite du solveur.

## Reproductibilite

    python -m experiments.analysis.analyze_bench4
    python -m experiments.analysis.analyze_bench4_effort

## Complement : executions prolongees

La campagne economique prolongee a permis d'effectuer
377,43 generations en moyenne, avec un budget global
de 3000 unites de temps deterministe.

Le cout moyen des solutions sans violations passe
de 42,00 dans la campagne economique initiale
a 29,19 dans la campagne prolongee.

Cette comparaison descriptive porte sur 20 solutions
sans violations dans la campagne initiale et 21 dans
la campagne prolongee.

Le meilleur cout observe passe de 26 a 14.

Ces observations confirment l'interet d'explorer
des executions au-dela de 26 generations, sans
demontrer que toutes les configurations beneficieraient
de la meme maniere d'une prolongation.

Voir [bench4_economique_effort.md](bench4_economique_effort.md).
