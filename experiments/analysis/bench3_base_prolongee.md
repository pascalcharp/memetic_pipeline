# 10k — Base prolongée : la configuration économique sur bench_3, de 26 à 80 générations

Série `bench3_base_prolongee`, 21 graines (0 à 20), exécutée le 2026-11-28. Script : `experiments/analysis/analyze_bench3_base_prolongee.py`. Configurations : `experiments/config/bench3_base_prolongee/`. Entrées : `experiments/EXPLOG.md`.

## 1. Question

Les séries de Mély sur bench_3 s'arrêtent à 26 générations, et la dernière amélioration y arrive en médiane aux générations 21 à 24. Les exécutions sont-elles **tronquées** ? Combien gagne-t-on à continuer, et à quel prix en effort ?

## 2. Protocole

- **Configuration :** la configuration économique validée par Mély (`bench3_validation`), sans autre changement que le nombre de générations : population 18, NR/NM 3/12, voisinage 1, budget déterministe 5 par appel, stagnation 10, élite 1, tournoi 2, `uniform_gene`, `shift_start`, recherche locale initiale. **80 générations** au lieu de 26.
- **Mesures :** l'effort du solveur, génération par génération (`solver_effort_by_generation`), et le meilleur coût de la population à chaque génération.
- **Métriques d'effort :** les **propagations** et le **temps déterministe** cumulés, qui ne dépendent ni de la machine ni de sa charge. Le temps de résolution (`solveTime`) n'est donné qu'à titre indicatif : les exécutions ont tourné 4 à la fois sur le Mac et 8 à la fois sur le serveur.
- **Comparaison :** le moteur ne consulte pas le nombre de générations avant la fin. La génération 26 d'une exécution prolongée **est** donc l'exécution de base de même graine. On compare graine par graine le coût aux générations 26 et 80, par un test de Wilcoxon apparié (rangs signés, loi exacte, bilatéral).
- **Machines :** graines 0 à 16 sur le Mac (Apple Silicon, arm64) ; graines 17 à 20 sur le serveur de Xavier (Ryzen 9 7950X3D, x86_64, Docker). Même commit `7b80fb8`, copie de travail propre, MiniZinc 2.10.0, CP-SAT 9.15.

## 3. Reproductibilité

**D'une architecture à l'autre.** Les graines 0 à 3 ont été refaites sur le serveur, en contre-épreuve (résultats hors de la série).
- La trajectoire du meilleur coût est **identique**, génération par génération, sur les quatre graines.
- Les compteurs d'effort, eux, diffèrent légèrement : de 0,1 % à 1,2 % sur les propagations totales, de 0,0 % à 1,4 % sur le temps déterministe, dès la génération 0.
- Le temps déterministe de CP-SAT n'est donc reproductible qu'à environ 1 % près d'une architecture à l'autre. Il l'est exactement sur une même machine. Mélanger les deux machines dans la série ajoute ce bruit sur l'effort des graines 17 à 20, et aucun sur leur coût.

**Le préfixe de 26 générations contre `bench3_validation`.** 20 graines sur 21 ont, à la génération 26, le même meilleur coût que la série de validation de Mély. La graine 12 diffère : 37 contre 29. La série de validation avait tourné sur le serveur (x86_64), notre graine 12 sur le Mac (voir 3.1).

### 3.1 La graine 12 : l'architecture peut changer la trajectoire

La graine 12 a été refaite sur le serveur, en contre-épreuve :
- sur le serveur, la trajectoire du meilleur coût est **identique** à celle de `bench3_validation`, génération par génération (29 à la génération 26), bien que cette série date d'un autre commit (`27f6efe`) ;
- sur le Mac, elle diverge dès la **génération 3** : 37 à la génération 26 et 32 à la génération 80, contre 29 et 27 sur le serveur.

Les petits écarts de compteurs entre les architectures suffisent donc, de temps en temps, à changer l'issue d'un sous-problème (probablement un appel qui atteint sa limite de temps déterministe à un moment légèrement différent), puis toute la suite de l'exécution. C'est arrivé pour 1 graine sur 5 refaites. Le résultat du Mac reste une exécution valide de la configuration ; la série garde donc ses 21 résultats tels quels.

**Conséquence pour 10k :** une comparaison appariée par graine (base contre levier) doit faire tourner les deux séries **sur la même architecture**. Sinon, une partie de la différence vient de la machine.

## 4. Résultats : 26 contre 80 générations

| | 26 générations | 80 générations |
|---|---:|---:|
| Coût : min / Q1 / médiane / Q3 / max | 22 / 30 / 38 / 46 / 51 | 22 / 28 / 30 / 35 / 38 |
| Coût moyen | 38,05 | 30,33 |
| Optimum (16) atteint | 0 | 0 |
| Propagations médianes (millions) | 278 | 915 |
| Temps déterministe médian | 102 | 327 |
| `solveTime` médian (s, indicatif) | 104 | 331 |
| Appels médians au `LocalSolver` | 486 | 1 526 |

- **16 graines sur 21** s'améliorent après la génération 26. Les 5 autres avaient déjà fini de s'améliorer (dernière amélioration aux générations 14 à 24).
- **Wilcoxon apparié** (coût à 26 moins coût à 80) : W+ = 136, n = 16 différences non nulles, **p = 3,1 × 10⁻⁵**.
- **Dernière amélioration :** médiane à la génération 65, Q1 à Q3 de 38 à 76, maximum 79. Même à 80 générations, la moitié des graines s'améliorait encore après la génération 65.
- **Les pires graines gagnent le plus :** le maximum passe de 51 à 38, la médiane de 38 à 30 ; le minimum reste à 22. Aucune graine n'atteint l'optimum 16 ; la meilleure finit à 22 (graines 14 et 18).

**La troncature est réelle.** Les exécutions de 26 générations n'ont pas convergé, et la base économique sous-estime ce que le mémétique atteint avec cette configuration.

## 5. Courbe coût / effort

Médianes sur les 21 graines. Avant la génération 10, la population médiane viole encore la couverture « au moins un employé » (coût ≥ 10⁶).

| Génération | Coût médian (Q1–Q3) | Propagations (M) | Temps déterministe | `solveTime` (s) | Appels |
|---:|---:|---:|---:|---:|---:|
| 0 | infaisable | 37 | 13 | 14 | 18 |
| 5 | infaisable | 136 | 50 | 52 | 108 |
| 10 | 54 (43–59) | 181 | 67 | 68 | 198 |
| 15 | 43 (38–50) | 216 | 78 | 83 | 288 |
| 20 | 40 (34–47) | 243 | 88 | 94 | 378 |
| 26 | 38 (30–46) | 278 | 102 | 104 | 486 |
| 35 | 37 (30–42) | 416 | 151 | 156 | 665 |
| 45 | 36 (30–41) | 501 | 181 | 183 | 862 |
| 55 | 35 (30–38) | 626 | 227 | 240 | 1 042 |
| 65 | 32 (28–37) | 776 | 283 | 282 | 1 239 |
| 80 | 30 (28–35) | 915 | 327 | 331 | 1 526 |

**Rendement de l'effort, par tranche :**

| Tranche | Baisse médiane du coût | Graines qui baissent | Propagations (M) | Temps déterministe |
|---|---:|---:|---:|---:|
| 10 → 26 | 11 | 18 | 94 | 33 |
| 26 → 53 | 1 | 13 | 323 | 116 |
| 53 → 80 | 4 | 14 | 323 | 115 |

**Effort pour atteindre un coût :**

| Coût visé | Graines qui l'atteignent | Propagations médianes (M) | Temps déterministe médian | Génération médiane |
|---:|---:|---:|---:|---:|
| 40 | 21 | 247 | 90 | 20 |
| 30 | 12 | 417 | 151 | 39,5 |
| 25 | 4 | 334 | 121 | 31 |
| 20 | 0 | — | — | — |

Le rendement chute après la génération 26. Entre les générations 10 et 26, la baisse médiane est de 11 points pour 33 unités de temps déterministe ; entre 26 et 80, elle est de 7 points pour 225 unités. C'est un rendement **environ 10 fois plus faible**. Une génération coûte aussi deux fois plus cher (4,2 unités en médiane contre 2,1), à cause des restarts (section 6). La courbe ne s'est pas aplatie pour autant : la baisse continue jusqu'à la fin.

## 6. Où va l'effort

**Les restarts.** Le critère de stagnation (10 générations) ne déclenche aucun restart avant la génération 26 ; il en déclenche 4 en médiane (2 à 6) entre 26 et 80.
- Une génération avec restart coûte en médiane **22,7 unités** de temps déterministe : les 17 nouveaux individus partent du hasard et passent tous par la recherche locale. Une génération normale en coûte 1,9 (générations 10 à 26) à 2,5 (après 26).
- Les générations à restart consomment ainsi **38 %** (médiane) de l'effort dépensé après la génération 26.
- Elles ne rapportent pas en proportion. Les cinq générations qui suivent un restart, restart compris, couvrent environ 44 % des générations après la 26ᵉ, mais ne portent que 11 des 58 améliorations (19 %) et 36 points de baisse sur 162 (22 %). C'est une corrélation, pas une preuve : la diversité apportée par un restart peut servir plus tard.

**Les sous-problèmes du `LocalSolver`.** Avec le voisinage 1, un appel normal consomme en moyenne environ 0,1 unité de temps déterministe, loin du budget de 5 par appel : le sous-problème (un employé libéré) est presque toujours résolu à l'optimum bien avant la limite. **Le budget de 5 n'est pas ce qui limite la recherche locale ; c'est la taille du voisinage.** Ça rejoint les séries de Mély : le passage au voisinage 2 est le facteur le plus fort, et les voisinages 3 et 4 s'effondrent parce que CP-SAT ne les résout plus dans le budget.

## 7. Diversité de la population

| Génération | 1 | 10 | 20 | 26 | 30 | 35 | 80 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Coûts distincts (sur 18), médiane | 18 | 15 | 8 | 6 | 6 | 16 | 17 |

- Le nombre de coûts distincts dans la population **s'effondre** de 18 à 6 vers la génération 26 : les individus se regroupent autour de quelques solutions voisines. Un restart le remonte à 18 (médiane de 8 juste avant un restart, de 18 juste après).
- C'est compatible avec l'interprétation de Pascal : **le ralentissement après la génération 26 vient d'une perte de diversité**, que nos stratégies de croisement, de mutation et de voisinage ne compensent pas.
- **Réserve :** les diversités génotypique et phénotypique de `DiversityCollector` valent 1,0 à chaque génération. `PlusSurvivorSelector` élimine les doublons exacts, donc ces mesures sont saturées et ne voient pas les quasi-doublons. Pour attribuer la perte de diversité à l'un des opérateurs, il faut une **distance moyenne** entre individus (la « mesure d'abord » de 10i, et 10b).

## 8. Par rapport aux témoins

**CP-SAT seul, 1 thread (10g), à propagations égales.** Avec 278 M de propagations (médiane du mémétique à 26 générations), comme avec 915 M (à 80 générations), CP-SAT seul n'a encore trouvé aucun horaire qui respecte la couverture, sur les deux modèles et les trois graines. Le mémétique bat nettement ce témoin, et l'écart grandit avec l'effort. La comparaison ne peut se faire qu'en propagations : le témoin 10g n'enregistre pas le temps déterministe solution par solution.

**CP-SAT avec son portefeuille (10j, mesure provisoire).** Le témoin fort n'est pas encore mesuré formellement (Priorité 1b). L'essai du 2026-11-27 donne l'optimum 16 vers 31 s de temps réel, pour 318 s de CPU en tout sur 8 threads. Le mémétique prolongé dépense environ 331 s de `solveTime` (monothread, donc à peu près du CPU) et finit à 30 en médiane. **À effort CPU comparable, le portefeuille trouve l'optimum, et le mémétique en reste loin.** Prolonger la base ne comble pas l'écart : il faut renforcer la recherche locale elle-même, ce qui est l'objet des leviers suivants.

## 9. Conclusions

1. **La troncature est réelle :** 16 graines sur 21 s'améliorent après la génération 26 (p = 3 × 10⁻⁵), la dernière amélioration arrive en médiane à la génération 65, et le coût médian passe de 38 à 30.
2. **Le prix est élevé :** il faut 3,3 fois plus d'effort pour ce gain, et le rendement après la génération 26 est environ 10 fois plus faible qu'entre les générations 10 et 26.
3. **Les restarts pèsent lourd :** 38 % de l'effort après la génération 26, pour une part moindre des améliorations.
4. **La recherche locale est limitée par son voisinage, pas par son budget :** les sous-problèmes du voisinage 1 sont résolus bien avant la limite de 5 unités.
5. **La diversité des coûts s'effondre** vers la génération 26 (18 coûts distincts, puis 6) : le ralentissement vient probablement d'une perte de diversité que les opérateurs et le voisinage ne compensent pas. Nos mesures génotypique et phénotypique, saturées, ne permettent pas encore de le confirmer.
6. **Le portefeuille de CP-SAT reste hors d'atteinte** à effort comparable (mesure 10j provisoire).

## 10. Suites pour 10k

- **Mesurer la diversité par une distance** entre individus, insensible à la permutation des employés, pour attribuer la perte de diversité au croisement, à la mutation ou au voisinage (10i, « mesure d'abord »).
- **Arrêt à l'effort** (levier suivant, code écrit : `EffortBudget`, `"termination": {"name": "effort_budget", ...}`). Les prochaines séries se comparent à **budget de temps déterministe égal**, celui des témoins. La courbe de la section 5 donne les budgets utiles : environ 100 unités (base de 26 générations) et 330 unités (80 générations).
- **Voisinages plus gros ou structurés :** le budget par appel est presque inutilisé avec le voisinage 1. Il y a de la marge pour des sous-problèmes plus gros (voisinage 2, fenêtre temporelle, guidé par la couverture), à budget total égal.
- **Restarts moins coûteux** (nouvelle piste, hors de la liste de 10k) : garder plus d'élites, ou ne pas faire passer tous les nouveaux individus par la recherche locale. À mesurer contre la diversité perdue.
- **Reproductibilité :** faire tourner une base et ses leviers sur la même architecture. Pour les prochains leviers sur le serveur, il faut refaire les graines 0 à 16 de la base sur le serveur (environ 40 min avec 8 processus), ou comparer seulement aux graines 17 à 20.
