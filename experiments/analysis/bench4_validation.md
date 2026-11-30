# Bench_4 - Synthese et validation experimentale

## Objectif

Evaluer la transferabilite des configurations
retenues sur bench_2 et bench_3 vers une instance
de plus grande taille.

Bench_4 comprend 8 employes, 4 activites et
44 periodes.

## Campagne experimentale

La campagne comprend 126 executions reparties
en six configurations de 21 graines.

Deux executions de calibration sont reutilisees
dans les series finales afin d'eviter leur duplication.

Les 124 autres executions ont ete realisees avec
le lanceur parallele, configure avec quatre workers.

Les parametres communs sont :

- Population : 18.
- Generations : 26.
- Stagnation : 10.
- Tournoi : 2.
- Elite : 1.
- Croisement : uniform_gene.
- Mutation : shift_start.

| Configuration | NR | NM | Voisinage | Budget deterministe | LS initiale |
|---|---:|---:|---:|---:|---|
| Economique | 3 | 12 | 1 | 5 | Oui |
| Budget | 3 | 12 | 1 | 10 | Oui |
| Voisinage | 3 | 12 | 2 | 5 | Oui |
| Candidate | 3 | 12 | 2 | 10 | Oui |
| Qualite | 6 | 6 | 2 | 10 | Oui |
| Sans LS | 3 | 12 | 1 | 5 | Non |

## Integrite et reproductibilite

Les verifications effectuees confirment :

- 126 fichiers de resultats.
- 126 configurations correspondantes.
- Six series de 21 graines distinctes, de 0 a 20.
- Instance bench_4 pour toutes les executions.
- Parametres experimentaux conformes au protocole.
- 26 generations realisees par execution.
- Presence des mesures de cout, de diversite,
  de faisabilite et d'effort par generation.
- Git dirty false pour toutes les executions.
- Python 3.13.18 pour toutes les executions.

Les commits de provenance sont :

- 93be4ed : calibration economique.
- 544e132 : calibration candidate.
- b48bb2b : 124 executions complementaires.

Les mesures ont ete obtenues sur le meme serveur.
La charge concurrente du serveur peut influencer
les temps de resolution et les durees murales.

Les propagations et le temps deterministe sont
privilegies pour comparer l'effort du solveur.

## Resultats globaux

Une solution propre est une solution faisable
sans violation quasi dure.

| Configuration | Faisables | Propres | Min propre | Mediane globale | Moyenne propre | Ecart-type propre |
|---|---:|---:|---:|---:|---:|---:|
| Economique | 20/21 | 20/21 | 26 | 44 | 42.00 | 7.60 |
| Budget | 20/21 | 20/21 | 30 | 43 | 42.60 | 6.74 |
| Voisinage | 21/21 | 21/21 | 22 | 33 | 34.67 | 8.52 |
| Candidate | 21/21 | 21/21 | 22 | 28 | 28.81 | 3.74 |
| Qualite | 21/21 | 21/21 | 24 | 31 | 32.05 | 5.63 |
| Sans LS | 20/21 | 20/21 | 35 | 59 | 57.30 | 14.40 |

Au total, 123 executions sur 126 produisent
une solution propre.

Le meilleur cout observe dans la campagne initiale
est 22, atteint par
la configuration voisinage avec la graine 13
et la configuration candidate avec la graine 9.

L'optimum de bench_4 est prouve a 10
(voir docs/PROBLEME.md). Le meilleur cout de la campagne initiale
presente donc un ecart absolu de 12 et un ecart
relatif de 120 % par rapport a l'optimum.

## Effort moyen du solveur

| Configuration | Appels | Propagations (millions) | Temps deterministe | SolveTime (s) | Duree murale (s) |
|---|---:|---:|---:|---:|---:|
| Economique | 486 | 419.03 | 150.48 | 153.51 | 303.94 |
| Budget | 486 | 418.45 | 150.52 | 154.45 | 305.79 |
| Voisinage | 486 | 4651.04 | 1978.95 | 1868.76 | 2021.65 |
| Candidate | 486 | 7083.65 | 3158.21 | 2919.19 | 3082.75 |
| Qualite | 486 | 8151.76 | 3622.29 | 3147.96 | 3301.00 |
| Sans LS | 468 | 418.33 | 150.14 | 152.45 | 296.21 |

Toutes les executions sont incluses dans les
statistiques d'effort.

SolveTime et la duree murale sont fournis a titre
indicatif uniquement. Les comparaisons d'effort
reposent sur le temps deterministe et les propagations.

Les temps deterministes medians sont d'environ
148 pour l'economique, le budget et sans_ls,
1988 pour le voisinage, 3180 pour la candidate
et 3649 pour la qualite.

Un nombre identique d'appels au solveur ne
correspond pas necessairement a un effort identique.

## Validation statistique

Les comparaisons sont appariees par graine.
Le test de Wilcoxon bilateral exact est applique
aux differences de couts globaux.

Les differences nulles sont exclues du test.

La correction de Holm porte sur les six
comparaisons principales.

| Comparaison | Ameliorations | Egalites | Degradations | p brute | p Holm |
|---|---:|---:|---:|---:|---:|
| Economique vers Budget | 2 | 17 | 2 | 0.500000 | 0.500000 |
| Voisinage vers Candidate | 14 | 2 | 5 | 0.014462 | 0.043385 |
| Economique vers Voisinage | 17 | 0 | 4 | 0.001652 | 0.006607 |
| Budget vers Candidate | 21 | 0 | 0 | 0.000000954 | 0.000005722 |
| Qualite vers Candidate | 12 | 3 | 6 | 0.064064 | 0.128128 |
| Sans LS vers Economique | 18 | 0 | 3 | 0.001037 | 0.005183 |

Quatre comparaisons demeurent significatives
au seuil de 5 % apres correction de Holm.

## Comparaison a effort egal

Les trajectoires sont construites a partir
des mesures par generation.

Pour chaque budget, le meilleur cout observe
jusqu'a la derniere generation terminee dans
ce budget est retenu.

Les comparaisons completes comprennent 21
paires observables et aucune extrapolation.

Les principales observations sont :

- A faible effort, le voisinage de taille 1
  est preferable au voisinage de taille 2
  avec un budget deterministe de 5.
- Pour le voisinage de taille 2, le budget
  deterministe de 5 peut etre preferable
  au budget de 10 sous un plafond intermediaire.
- Le ratio NR3/NM12 presente un compromis
  favorable par rapport au ratio NR6/NM6
  aux budgets eleves observes.
- L'avantage de la recherche locale initiale
  n'est pas etabli aux faibles budgets.

La granularite des generations limite la
precision des comparaisons.

Les valeurs p associees aux differents budgets
sont exploratoires et non corrigees.

Aucun budget commun permettant une comparaison
complete entre budget et candidate n'a ete
observe dans les seuils testes.

## Faisabilite aux budgets communs

| Budget deterministe | Configuration A | Faisables A | Configuration B | Faisables B |
|---:|---|---:|---|---:|
| 100 | Economique | 7/21 | Voisinage | 0/21 |
| 1000 | Voisinage | 2/21 | Candidate | 1/21 |
| 1500 | Voisinage | 12/21 | Candidate | 6/21 |
| 2000 | Qualite | 11/21 | Candidate | 20/21 |
| 2500 | Qualite | 20/21 | Candidate | 21/21 |
| 2800 | Qualite | 21/21 | Candidate | 21/21 |

Les proportions correspondent aux graines ayant
atteint au moins une solution faisable avant le
budget considere. Les couts de l'ordre du million
incluent des penalites d'infaisabilite.

## Configurations de reference a 26 generations

| Parametre | Economique | Intermediaire | Haute qualite |
|---|---:|---:|---:|
| Population | 18 | 18 | 18 |
| Generations | 26 | 26 | 26 |
| NR | 3 | 3 | 3 |
| NM | 12 | 12 | 12 |
| Voisinage | 1 | 2 | 2 |
| Budget deterministe | 5 | 5 | 10 |
| Stagnation | 10 | 10 | 10 |
| LS initiale | Oui | Oui | Oui |
| Cout median global | 44 | 33 | 28 |
| Solutions propres | 20/21 | 21/21 | 21/21 |

La configuration haute qualite correspond a
la serie candidate.

Ces configurations de reference decrivent les
resultats a nombre de generations egal.

La candidate consomme environ 21 fois plus
d'effort deterministe median que l'economique.
Elle ne constitue donc pas un meilleur compromis
demontre a effort egal.

La troncature des trajectoires economiques empeche
une comparaison complete aux budgets eleves.

## Limites

- Une seule instance est etudiee dans ce rapport.
- Les parametres maintenus constants ne sont
  pas revalides individuellement sur bench_4.
- Aucune execution de cette campagne n'atteint l'optimum prouve de 10.
- Les moyennes propres peuvent porter sur
  des sous-ensembles de graines differents.
- Les graines communes permettent un appariement,
  mais ne garantissent pas des trajectoires identiques.
- Les ameliorations tardives suggerent une
  troncature possible a 26 generations.
- Les comparaisons a effort egal sont limitees
  par les trajectoires effectivement observees.
- Les temps de resolution et les durees murales
  peuvent etre influences par la charge du serveur.
- Les temoins CP-SAT seul et portefeuille
  ne sont pas encore integres a cette analyse.

## Travaux complementaires

La comparaison avec CP-SAT seul devra etre
completee avec les resultats des temoins.

Une campagne economique prolongee a ete realisee
pour etudier l'effet d'un budget d'effort plus
important. Voir la section complementaire.

Les recommandations devront egalement etre
confrontees aux resultats de bench_5.

## Rapports detailles

- bench4_neighborhood_budget.md
- bench4_ratio.md
- bench4_initial_ls.md
- bench4_convergence.md
- bench4_economique_effort.md

## Reproductibilite

Depuis la racine du depot :

    python -m experiments.analysis.analyze_bench4
    python -m experiments.analysis.analyze_bench4_effort

Les configurations et resultats sont conserves
dans experiments/config/ et experiments/results/.

## Campagne complementaire a effort egal (2026-11-30)

Une nouvelle serie de 21 graines a ete realisee avec la
configuration economique, prolongee jusqu'a un budget de
3000 unites de temps deterministe.

Les 21 executions produisent une solution sans violations.
Le cout minimal est de 14, le cout moyen de 29,19 et
le cout median de 30.

Le meilleur cout observe sur l'ensemble des campagnes
memetiques de bench_4 est maintenant de 14, contre un
optimum connu de 10, soit un ecart relatif de 40 %.

A effort egal, la configuration economique prolongee
obtient des couts significativement inferieurs a ceux
de la candidate aux budgets etudies de 250 a 2000 unites,
apres correction de Holm.

A 2500 et 2800 unites, aucune difference significative
n'est detectee.

La candidate conserve son interet pour la comparaison
initiale a 26 generations, mais ne constitue pas une
recommandation generale a effort egal.

Voir [bench4_economique_effort.md](bench4_economique_effort.md)
pour le protocole, les resultats et les limites.
