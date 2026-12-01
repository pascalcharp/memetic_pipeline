# Mémoire de la récompense de l'ALNS sur bench_4 et bench_5 (étape 10k, série λ)

**Question.** La mémoire de la récompense (`reward_memory`, λ ; `bench3_alns.md`, point 3) améliore-t-elle l'ALNS sur bench_4 et bench_5, à effort égal ? Quelle valeur prendre par défaut, et comme base de l'étude des croisements (10i) ?

**Rappel.** À chaque génération, le gain et l'effort de chaque voisinage sont cumulés avec escompte : `mémoire ← λ × mémoire + totaux de la génération`. Le score d'un voisinage est le rapport du gain cumulé à l'effort cumulé, normalisé par le meilleur score de son contexte. Avec λ = 0, seule la génération compte : c'est l'ALNS de `bench3_alns.md`, où la fenêtre d'amélioration de 24 gardait la plus grande probabilité alors qu'elle rapporte 6 fois moins par unité d'effort que celle de 16.

**Séries** : 7 graines chacune, recherche libre, configuration économique de Mély, arrêt à 1 000 unités de temps déterministe cumulé (plafond 800 générations, jamais atteint).

| Série | Voisinage | λ |
|---|---|---:|
| `bench4_fenetre_k24` (référence) | réparation par 1 employé entier, amélioration par fenêtre d'au plus 24 variables | — |
| `bench4_alns_m00` | ALNS, portefeuilles par défaut | 0 |
| `bench4_alns_m09` | ALNS, portefeuilles par défaut | 0,9 |
| `bench5_fenetre_k24_r1` (référence) | comme `bench4_fenetre_k24` (`bench45_fenetre.md`) | — |
| `bench5_alns_m00` | ALNS, portefeuilles par défaut | 0 |
| `bench5_alns_m09` | ALNS, portefeuilles par défaut | 0,9 |

Portefeuilles par défaut : réparation par fenêtres ciblées de cibles 8 et 16 et par 1 employé entier ; amélioration par fenêtres de cibles 16 et 24. Plancher de probabilité 0,2, réaction 0,3.

**Conditions**
- Serveur `xavier-l.dev`, image Docker du projet (Python 3.13.18, MiniZinc 2.10.0), copie propre au commit `b3ba741`, le 1ᵉʳ décembre 2026. Les références datent du même jour (commit `45840ed`, `bench45_fenetre.md`).
- 7 graines : avec si peu de graines, un test de Wilcoxon n'est significatif qu'au prix d'un écart presque unanime. Les conclusions portent donc autant sur les tendances que sur les p-valeurs.
- **Optima prouvés** : 10 (bench_4) et 267 (bench_5).

**Outils**
- `python -m experiments.analysis.compare_at_budget bench4_alns_m00 bench4_alns_m09 --seeds 7 --budgets 100 300 600 1000`, de même pour bench_5 et contre les références ;
- les probabilités, appels et efforts par voisinage : clé `adaptive_weights`, agrégée comme dans `bench3_alns.md` (section « Reproduire ») ;
- l'effort pour atteindre les coûts de bench_5 : `effort_to_reach` de `compare_at_budget`, avec des cibles de 300 à 270 (les cibles par défaut, de 40 à 20, valent pour bench_3 et bench_4).

## Conclusions

1. **λ = 0,9 corrige l'allocation de l'effort en amélioration, comme prévu.** La fenêtre de 16, qui rapporte 3,5 à 5 fois plus par unité d'effort, passe d'environ la moitié des appels d'amélioration à près des trois quarts. La réparation change peu : elle était déjà bien apprise, parce que ses appels sont nombreux à chaque génération.

   | Voisinage | bench_4 : appels, λ = 0 → 0,9 | bench_4 : effort | bench_5 : appels | bench_5 : effort | Effort par appel (bench_4 / bench_5) |
   |---|---:|---:|---:|---:|---:|
   | `repair_window_8` | 54 % → 54 % | 21 % → 21 % | 66 % → **71 %** | 13 % → 17 % | 0,027 / 0,040 |
   | `repair_window_16` | 32 % → 32 % | 31 % → 31 % | 20 % → 16 % | 50 % → 42 % | 0,068 / 0,46 |
   | `repair_employees_1` | 14 % → 14 % | 48 % → 48 % | 13 % → 13 % | 37 % → 42 % | 0,24 / 0,54 |
   | `improve_window_16` | 43 % → **73 %** | 9 % → 25 % | 48 % → **71 %** | 11 % → 23 % | 0,034 / 0,14 |
   | `improve_window_24` | 57 % → 27 % | 91 % → 75 % | 52 % → 29 % | 90 % → 77 % | 0,26 / 1,2 |

   (Parts des appels et de l'effort au sein de chaque portefeuille, 7 graines cumulées.) En gain par unité d'effort, la fenêtre d'amélioration de 16 rapporte 44 contre 9 pour celle de 24 sur bench_4, et 9 contre 2 à 2,5 sur bench_5, quelle que soit λ : c'est bien l'allocation qui change, pas l'efficacité des voisinages.

   Conséquence directe : **6 à 30 % de générations en plus** dans le même budget (à 1 000 unités : 688 contre 649 sur bench_4, 267 contre 212 sur bench_5, en médiane).

2. **λ = 0,9 descend plus vite, puis rejoint λ = 0 ; aucun écart n'est significatif.**

   | Budget | bench_4 : λ = 0 / λ = 0,9 (médiane) | 0,9 meilleur / égal / pire | Wilcoxon | bench_5 : λ = 0 / λ = 0,9 | 0,9 meilleur / égal / pire | Wilcoxon |
   |---:|---|---|---|---|---|---|
   | 100 | 18 / **16** | 5 / 0 / 2 | p = 0,19 | 288 / 291 | 3 / 0 / 4 | p = 1 |
   | 300 | 13 / 14 | 4 / 1 / 2 | p = 0,47 | 275 / **274** | 6 / 0 / 1 | p = 0,078 |
   | 600 | **11** / 14 | 2 / 1 / 4 | p = 0,34 | 272 / 273 | 3 / 0 / 4 | p = 0,94 |
   | 1000 | **11** / 12 | 2 / 2 / 3 | p = 0,44 | 272 / 273 | 3 / 1 / 3 | p = 1 |

   Effort médian pour atteindre un coût (graines qui l'atteignent, effort) :

   | bench_4 | λ = 0 | λ = 0,9 | | bench_5 | λ = 0 | λ = 0,9 |
   |---:|---|---|---|---:|---|---|
   | 30 | 7, 24 | 7, 26 | | 290 | 7, 94 | 7, 101 |
   | 25 | 7, 29 | 7, 30 | | 280 | 7, 164 | 7, **131** |
   | 20 | 7, 57 | 7, **35** | | 275 | 6, 280 | **7**, **226** |
   | | | | | 272 | 4, 338 | 3, 240 |
   | | | | | 270 | 3, 421 | 3, 339 |

   - Les premiers coûts (30 sur bench_4, 290 sur bench_5) viennent de la réparation, que λ change peu : même effort.
   - Ensuite, l'amélioration prend le relais et λ = 0,9 va plus vite : coût 20 en 35 unités au lieu de 57 sur bench_4 ; coût 275 en 226 au lieu de 280 sur bench_5, et par les 7 graines au lieu de 6.
   - En fin de budget sur bench_4, λ = 0 est légèrement devant (médiane 11 contre 12 ; 3 graines meilleures, 2 pires). Les coûts finaux : λ = 0 atteint l'optimum sur 1 graine (10, 11, 11, 11, 13, 13, 13) ; λ = 0,9 sur 2 graines, mais a une queue plus haute (10, 10, 11, 12, 13, 14, 15). Avec 7 graines, ce n'est pas distinguable du hasard (p = 0,44).
   - Hypothèse non vérifiée : la fenêtre de 24 servirait à sortir des plateaux en fin de recherche, et λ = 0,9 la sollicite moins. Une mémoire plus courte (λ = 0,5) ou un plancher plus haut en amélioration la garderait davantage ; ce n'est pas prioritaire tant que l'écart n'est pas établi.

3. **Contre la fenêtre seule, l'ALNS confirme le constat de bench_3 : il converge plus vite, pour le même coût final.**

   | Budget | bench_4 : `fenetre_k24` / λ = 0 / λ = 0,9 (médiane) | Wilcoxon (référence contre 0,9) | bench_5 : `fenetre_k24_r1` / λ = 0 / λ = 0,9 | Wilcoxon (référence contre 0,9) |
   |---:|---|---|---|---|
   | 100 | 22 / 18 / **16** | p = 0,062 | infaisable / 288 / 291 | p = 0,016 (7 / 0 / 0) |
   | 300 | 13 / 13 / 14 | p = 0,34 | 281 / 275 / **274** | p = 0,031 (6 / 0 / 1) |
   | 600 | 13 / 11 / 14 | p = 0,31 | 274 / 272 / 273 | p = 0,38 |
   | 1000 | 11 / 11 / 12 | p = 0,62 | 271 / 272 / 273 | p = 1 |

   - **bench_4** : l'ALNS atteint le coût 20 en 35 à 57 unités, contre **119** pour la fenêtre seule ; le coût 30 en 24 à 26 unités, contre 82. Le gain vient, comme sur bench_3, des fenêtres de réparation de cible 8 : 3 fois plus de générations dans le budget (688 contre 212).
   - **bench_5** : à 100 unités, l'ALNS est faisable sur les 7 graines, la fenêtre seule sur aucune (elle n'a fait que 6 générations). Coût 280 en 131 à 164 unités contre 364 ; coût 275 en 226 à 280 contre 551.
   - À 1 000 unités, les trois séries se rejoignent sur les deux instances : la fin du budget sert peu, comme sur bench_3.

4. **Décision (Pascal, 2026-12-01) : λ = 0,9 par défaut** (`AdaptiveDefaults.REWARD_MEMORY`), et c'est la base de l'étude des croisements (10i).
   - C'est un choix sur l'allocation de l'effort et la vitesse de descente, pas une victoire statistique sur le coût final.
   - L'étude des croisements se fait à budget fixe, sur bench_3 et bench_4 : une base qui descend vite laisse plus de budget, et plus de générations, pour voir l'effet des opérateurs.
   - λ = 0 reste disponible (`"reward_memory": 0.0`). La configuration `bench3_alns` le fixe désormais, pour reproduire `bench3_alns.md` à l'identique.

## Tableaux

### Par graine, bench_4 (λ = 0 / λ = 0,9)

| Graine | à 100 | à 300 | à 600 | à 1000 |
|---:|---|---|---|---|
| 0 | 22 / 19 | 17 / 15 | 10 / 14 | 10 / 10 |
| 1 | 20 / 17 | 17 / 13 | 14 / 12 | 13 / 12 |
| 2 | 16 / 10 | 11 / 10 | 11 / 10 | 11 / 10 |
| 3 | 18 / 15 | 17 / 14 | 11 / 14 | 11 / 13 |
| 4 | 13 / 16 | 13 / 16 | 13 / 15 | 13 / 15 |
| 5 | 11 / 12 | 11 / 11 | 11 / 11 | 11 / 11 |
| 6 | 20 / 17 | 13 / 14 | 13 / 14 | 13 / 14 |

### Par graine, bench_5 (λ = 0 / λ = 0,9)

| Graine | à 100 | à 300 | à 600 | à 1000 |
|---:|---|---|---|---|
| 0 | 288 / 286 | 281 / 278 | 270 / 275 | 270 / 273 |
| 1 | 297 / 299 | 277 / 276 | 276 / 273 | 275 / 273 |
| 2 | 287 / 275 | 272 / 271 | 269 / 271 | 269 / 270 |
| 3 | 279 / 291 | 279 / 273 | 279 / 270 | 276 / 270 |
| 4 | 304 / 297 | 272 / 269 | 269 / 268 | 269 / 268 |
| 5 | 283 / 285 | 275 / 274 | 272 / 274 | 272 / 274 |
| 6 | 292 / 294 | 275 / 276 | 274 / 276 | 274 / 274 |

### Générations dans le budget (médiane, min–max)

| Budget | `bench4_fenetre_k24` | `bench4_alns_m00` | `bench4_alns_m09` | `bench5_fenetre_k24_r1` | `bench5_alns_m00` | `bench5_alns_m09` |
|---:|---:|---:|---:|---:|---:|---:|
| 100 | 21 (19–26) | 60 (53–69) | 70 (65–72) | 6 (5–6) | 24 (16–28) | 24 (20–31) |
| 300 | 65 (62–74) | 173 (159–197) | 208 (193–219) | 30 (26–32) | 61 (48–79) | 79 (58–89) |
| 600 | 126 (125–141) | 367 (334–411) | 417 (380–441) | 54 (50–66) | 127 (97–150) | 160 (126–168) |
| 1000 | 212 (207–224) | 649 (566–675) | 688 (648–740) | 90 (80–100) | 212 (174–237) | 267 (202–289) |

### Probabilité moyenne sur l'exécution

| Voisinage | bench_4, λ = 0 | bench_4, λ = 0,9 | bench_5, λ = 0 | bench_5, λ = 0,9 |
|---|---:|---:|---:|---:|
| `repair_window_8` | 0,54 | 0,54 | 0,66 | 0,71 |
| `repair_window_16` | 0,32 | 0,32 | 0,21 | 0,16 |
| `repair_employees_1` | 0,14 | 0,14 | 0,13 | 0,13 |
| `improve_window_16` | 0,44 | **0,73** | 0,48 | **0,70** |
| `improve_window_24` | 0,56 | 0,27 | 0,52 | 0,30 |
