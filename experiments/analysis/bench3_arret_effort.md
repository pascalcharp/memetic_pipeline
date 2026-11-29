# 10k — Arrêt à l'effort : validation sur bench_3

Série `bench3_arret_effort`, graines 17 à 20, exécutée le 2026-11-28 sur le serveur de Xavier (x86_64, Docker), commit `583233c`, copie de travail propre. Configurations : `experiments/config/bench3_arret_effort/`. Entrées : `experiments/EXPLOG.md`.

## 1. Le levier

`EffortBudget` (`src/memetic/termination.py`) arrête l'exécution à la **fin de la génération** où l'effort cumulé du solveur atteint un budget, au lieu d'un nombre fixe de générations. L'effort est le temps déterministe (par défaut) ou les propagations, cumulés sur tous les appels au `LocalSolver` : initialisation, enfants et restarts. Le temps déterministe est l'unité de `max_deterministic_time` des témoins « CP-SAT seul » : les budgets s'expriment comme les leurs.

Dans une configuration :

```json
"strategies": {"termination": {"name": "effort_budget", "parameters": {"budget": 200.0, "metric": "deterministic_time"}}}
```

`settings.generations` devient un plafond de sécurité.

## 2. Pourquoi une validation, et pas une série complète

Le moteur est déterministe à graine égale, et le critère d'arrêt ne fait que choisir le moment de s'arrêter. La configuration économique arrêtée à un budget suit donc **exactement** la trajectoire de la base prolongée (`bench3_base_prolongee`), et son résultat se lit déjà sur la courbe coût / effort de la base. Une série de 21 graines n'apprendrait rien de plus. Ce levier sert à comparer les **suivants** à budget égal (décision de Pascal, 2026-11-28).

La validation contrôle donc l'implémentation de bout en bout, avec une prédiction exacte : chaque exécution doit s'arrêter à la génération où la base de même graine franchit le budget, avec le même coût. Les graines 17 à 20 sont celles de la base qui ont tourné sur le serveur : même machine, donc mêmes compteurs (voir `bench3_base_prolongee.md`, section 3).

## 3. Résultats

Budget : 200 unités de temps déterministe ; plafond : 80 générations.

| Graine | Génération prédite | Génération obtenue | Coût prédit | Coût obtenu | Effort final | Effort avant la dernière génération | Dépassement |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 17 | 36 | 36 | 50 | 50 | 201,58 | 195,19 | 0,8 % |
| 18 | 50 | 50 | 22 | 22 | 201,83 | 198,85 | 0,9 % |
| 19 | 53 | 53 | 37 | 37 | 202,72 | 197,31 | 1,4 % |
| 20 | 37 | 37 | 38 | 38 | 200,19 | 193,77 | 0,1 % |

- **Les quatre prédictions sont exactes.** La génération et le coût sont ceux prédits.
- Les trajectoires du meilleur coût **et** de l'effort par génération sont identiques à celles de la base, génération par génération, jusqu'à l'arrêt.
- Chaque exécution s'arrête dès que le budget est atteint : l'effort avant la dernière génération est sous 200, l'effort final au-dessus. Le dépassement est d'au plus 1,4 %, soit une génération.
- La base a tourné au commit `7b80fb8`, la validation au commit `583233c`, qui ajoute `EffortBudget`, le rôle `termination` au catalogue et `ObservationHub.subscribe`. Les compteurs sont identiques : ces ajouts ne changent pas le comportement du moteur.

## 4. Conclusion et suite

L'arrêt à l'effort fonctionne comme prévu. Les leviers suivants de 10k se comparent à **budget de temps déterministe égal**, sur la même machine que leur base. Budgets de référence, tirés de la courbe de la base prolongée : environ 100 unités (l'effort médian de la base à 26 générations) et 330 unités (à 80 générations).
