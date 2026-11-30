# Bench_4 — Configuration économique prolongée à effort égal

Tâche 10h — 2026-11-30

## 1. Objectif

Les premières expérimentations sur bench_4 comparaient les
configurations après 26 générations. Cependant, les configurations
ne consommaient pas le même effort de résolution.

La configuration économique consommait en moyenne 150,48 unités
de temps déterministe, contre 3158,21 pour la candidate.

L'objectif de cette campagne complémentaire est de déterminer si
la configuration économique demeure compétitive lorsqu'elle dispose
d'un budget d'effort comparable à celui de la candidate.

## 2. Protocole expérimental

Les deux configurations sont comparées sur les mêmes 21 graines
(0 à 20).

| Paramètre | Économique prolongée | Candidate |
|---|---:|---:|
| Population | 18 | 18 |
| NR | 3 | 3 |
| NM | 12 | 12 |
| Voisinage | 1 | 2 |
| Budget déterministe par appel | 5 | 10 |
| Maximum de générations | 1000 | 26 |
| Budget d'effort global | 3000 | Aucun |
| Stagnation | 10 | 10 |
| Taille du tournoi | 2 | 2 |
| Élitisme | 1 | 1 |
| Recherche locale initiale | Oui | Oui |
| Croisement | uniform_gene | uniform_gene |
| Mutation | shift_start | shift_start |

La configuration économique prolongée utilise le critère
effort_budget avec la métrique deterministic_time.
Le modèle dur sur les individus faisables est désactivé.

L'effort est mesuré en unités de temps déterministe cumulées,
et non en temps réel.

## 3. Résultats finaux

| Indicateur | Économique initiale | Économique prolongée | Candidate |
|---|---:|---:|---:|
| Solutions sans violations | 20/21 | 21/21 | 21/21 |
| Coût minimal sans violations | 26 | 14 | 22 |
| Coût maximal sans violations | 55 | 40 | 36 |
| Coût moyen sans violations | 42,00 | 29,19 | 28,81 |
| Coût médian sans violations | 43 | 30 | 28 |
| Effort déterministe moyen | 150,48 | 3005,78 | 3158,21 |
| Générations moyennes | 26 | 377,43 | 26 |

L'effort de la configuration économique prolongée varie entre
3000,24 et 3018,48 unités. Le léger dépassement du budget
s'explique par la vérification du critère d'arrêt entre les
itérations du moteur.

Le meilleur coût obtenu est de 14, contre 22 lors de la campagne
initiale. L'optimum connu de bench_4 est de 10, ce qui représente
un écart absolu de 4 et un écart relatif de 40 %.

Les résultats finaux sont descriptifs : les efforts consommés
ne sont pas strictement identiques.

## 4. Comparaison à effort égal

Pour chaque budget, on retient le meilleur coût historique parmi
les populations enregistrées aux générations dont l'effort cumulé
ne dépasse pas le budget.

Les comparaisons utilisent un test de Wilcoxon apparié sur les
graines, avec correction de Holm sur les sept budgets disposant
des 21 paires.

Les coûts globaux incluent les pénalités associées aux violations.

| Budget | Médiane économique | Médiane candidate | Victoires / égalités / défaites économique | p ajustée |
|---:|---:|---:|---:|---:|
| 250 | 37 | 38000160 | 21 / 0 / 0 | 6,68e-6 |
| 500 | 36 | 30000199 | 21 / 0 / 0 | 6,68e-6 |
| 1000 | 34 | 13000123 | 21 / 0 / 0 | 6,68e-6 |
| 1500 | 34 | 4000070 | 21 / 0 / 0 | 6,68e-6 |
| 2000 | 34 | 52 | 19 / 0 / 2 | 5,72e-5 |
| 2500 | 34 | 36 | 13 / 1 / 7 | 0,08976 |
| 2800 | 33 | 32 | 9 / 2 / 10 | 0,31670 |

À 100 unités, aucune paire complète de points n'est observable.
Aucun test statistique n'est effectué à ce budget.

À partir de 250 unités et jusqu'à 2000 unités, la configuration
économique prolongée présente des coûts significativement
inférieurs aux budgets étudiés.

À 2500 et 2800 unités, aucune différence significative n'est
détectée après correction de Holm. Cela ne démontre pas
l'équivalence des deux configurations.

## 5. Faisabilité et progression

La faisabilité correspond à la présence d'au moins un individu
faisable dans une population enregistrée au plus tard au point
observé.

| Budget | Faisabilité économique | Faisabilité candidate | Génération médiane économique | Génération médiane candidate |
|---:|---:|---:|---:|---:|
| 250 | 20/21 | 0/21 | 43 | 0 |
| 500 | 21/21 | 0/21 | 78 | 1 |
| 1000 | 21/21 | 1/21 | 140 | 4 |
| 1500 | 21/21 | 6/21 | 198 | 7 |
| 2000 | 21/21 | 20/21 | 256 | 12 |
| 2500 | 21/21 | 21/21 | 312 | 18 |
| 2800 | 21/21 | 21/21 | 350 | 21 |

La configuration économique atteint la faisabilité beaucoup
plus rapidement en termes d'effort déterministe.

Elle permet également d'effectuer davantage de générations
pour un même budget de résolution.

## 6. Anomalie de collecte et limites

Cinq exécutions présentent une différence entre l'effort global
et la somme des efforts enregistrés par génération.

| Graine | Effort terminal non enregistré |
|---:|---:|
| 10 | 16,975699 |
| 12 | 23,887738 |
| 16 | 20,835826 |
| 17 | 20,046930 |
| 19 | 21,134580 |

L'événement GenerationEnded est émis avant le restart.
Les recherches locales du restart alimentent les compteurs
globaux et par génération, mais le compteur par génération
n'est pas enregistré si l'exécution se termine immédiatement
après ce restart.

Les efforts des restarts intermédiaires sont enregistrés avec
la génération suivante. Les trajectoires représentent donc
les populations observées avant les restarts, et non tous
les individus produits au cours de l'exécution.

Le script d'analyse accepte explicitement les cinq écarts
terminaux identifiés, sans modifier les fichiers JSON ni
ajouter de points artificiels.

Les comparaisons sont limitées à 2800 unités, seuil couvert
par les trajectoires enregistrées des 42 exécutions.

Les conclusions portent sur les points observés. La granularité
des générations diffère entre les configurations, ce qui limite
la précision de la comparaison à effort égal.

## 7. Provenance et reproductibilité

La campagne économique prolongée a été lancée après le commit
0aace29, sur la branche etape-10h-experimentations-bench4.

Git n'étant pas accessible dans le conteneur Docker, les résultats
indiquent git_commit = inconnu et git_dirty = null.
Le commit exact du code exécuté ne peut donc pas être certifié
à partir des métadonnées des résultats.

Les résultats de la candidate proviennent des commits
544e132 et b48bb2b, avec git_dirty = false.

Les deux campagnes utilisent Python 3.13.18, mais proviennent
de versions différentes du code. Cette différence constitue
une limite expérimentale.

Configurations :
experiments/config/bench4_economique_effort/

Reproduction de l'analyse :

    python3 -m experiments.analysis.analyze_bench4_effort

## 8. Conclusion

La candidate ne constitue pas un meilleur compromis général
lorsque l'effort de résolution est pris en compte.

La configuration économique prolongée est préférable aux
budgets faibles et intermédiaires étudiés, notamment pour
atteindre rapidement la faisabilité.

Aux budgets de 2500 et 2800 unités, aucune supériorité
statistique n'est démontrée entre les deux configurations.

Prolonger les exécutions avec un petit voisinage constitue
donc une alternative pertinente à l'augmentation de la taille
du voisinage et du budget de recherche locale.

Ces conclusions concernent bench_4 et ne peuvent pas être
généralisées directement aux autres instances.

La comparaison avec CP-SAT seul reste à effectuer.
