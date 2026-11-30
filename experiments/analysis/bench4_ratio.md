# Bench_4 - Ratio recombinaisons / mutations

## Objectif

Verifier si le ratio NR3/NM12, retenu lors des
experimentations sur bench_2 et bench_3, demeure
pertinent avec un voisinage de taille 2 et un budget
deterministe de 10 sur bench_4.

## Protocole

Les deux configurations sont comparees sur 21 graines
identiques, de 0 a 20.

| Parametre | Candidate | Qualite |
|---|---:|---:|
| Population | 18 | 18 |
| Generations | 26 | 26 |
| Recombinaisons | 3 | 6 |
| Mutations | 12 | 6 |
| Voisinage | 2 | 2 |
| Budget deterministe | 10 | 10 |
| Stagnation | 10 | 10 |
| Recherche locale initiale | Oui | Oui |

Les strategies de croisement et de mutation sont
respectivement uniform_gene et shift_start.
Le tournoi est de taille 2 et une elite est conservee.

## Resultats finaux

| Indicateur | Candidate | Qualite |
|---|---:|---:|
| Solutions faisables | 21/21 | 21/21 |
| Solutions propres | 21/21 | 21/21 |
| Cout minimal | 22 | 24 |
| Cout maximal | 36 | 43 |
| Cout moyen | 28.81 | 32.05 |
| Cout median | 28 | 31 |
| Ecart-type du cout | 3.74 | 5.63 |
| SolveTime moyen (s) | 2919.19 | 3147.96 |
| Temps deterministe moyen | 3158.21 | 3622.29 |
| Propagations moyennes (millions) | 7083.65 | 8151.76 |
| Appels moyens | 486 | 486 |

La candidate reduit le cout moyen d'environ 10.1 %,
le temps deterministe moyen de 12.8 % et les propagations
moyennes de 13.1 %.

Elle presente egalement une dispersion plus faible
des couts finaux.

## Comparaison appariee

Le passage de la configuration qualite a la candidate
donne les resultats suivants :

- 12 ameliorations.
- 3 egalites.
- 6 degradations.
- Difference moyenne : -3.24.
- Difference mediane : -1.
- Test de Wilcoxon bilateral : p = 0.064064.
- Valeur p ajustee par Holm : 0.128128.

La difference finale n'est pas statistiquement
significative au seuil de 5 %.

La candidate ne domine donc pas systematiquement
la configuration qualite pour toutes les graines.

## Comparaison a effort egal

Le meilleur cout observe a la fin de la derniere
generation respectant le budget est retenu.

Les comparaisons suivantes comprennent 21 paires
observables.

### Temps deterministe cumule

| Budget | Mediane Qualite | Faisables Qualite | Mediane Candidate | Faisables Candidate | p brute |
|---|---:|---:|---:|---:|---:|
| 2000 | 1000072 | 11/21 | 52 | 20/21 | 0.006281 |
| 2500 | 46 | 20/21 | 36 | 21/21 | 0.039313 |
| 2800 | 39 | 21/21 | 32 | 21/21 | 0.004746 |

A un budget de 2800, la candidate ameliore 17 graines
sur 21. Elle atteint une generation mediane de 21,
contre 17 pour la configuration qualite.

### Propagations cumulees

| Budget | Mediane Qualite | Faisables Qualite | Mediane Candidate | Faisables Candidate | p brute |
|---|---:|---:|---:|---:|---:|
| 4000000000 | 2000066 | 9/21 | 90 | 14/21 | 0.017547 |
| 6000000000 | 43 | 21/21 | 35 | 21/21 | 0.006087 |

Ces resultats renforcent l'interet du ratio NR3/NM12
lorsque l'effort total est limite.

Les tests aux differents budgets sont exploratoires.
Leurs valeurs p ne sont pas corrigees pour les
comparaisons multiples.

## Conclusion

Parmi les deux ratios compares avec un voisinage de taille 2,
NR3/NM12 est retenu en raison
de son compromis entre qualite, dispersion des
resultats et effort du solveur.

Cette recommandation repose sur l'ensemble des
indicateurs et non sur une difference finale
statistiquement significative.

Les deux ratios seulement ont ete compares.
Aucune conclusion d'optimalite generale du ratio
NR3/NM12 ne peut etre tiree.

## Reproductibilite

    python -m experiments.analysis.analyze_bench4
    python -m experiments.analysis.analyze_bench4_effort

## Complement : allocation de l'effort

La campagne economique prolongee confirme l'interet
du ratio NR3/NM12 dans une configuration utilisant
un petit voisinage et davantage de generations.

Cette campagne ne constitue toutefois pas une nouvelle
comparaison directe des ratios NR3/NM12 et NR6/NM6.

Les conclusions de la comparaison initiale des ratios
restent limitees au protocole a 26 generations.

Voir [bench4_economique_effort.md](bench4_economique_effort.md).
