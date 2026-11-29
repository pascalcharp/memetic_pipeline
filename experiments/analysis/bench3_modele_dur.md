# 10k — Modèle dur sur les individus faisables (bench_3)

Séries `bench3_base_budget` et `bench3_modele_dur`, 21 graines chacune, exécutées du 2026-11-28 au 2026-11-29 sur le serveur de Xavier (x86_64, Docker), 8 processus, commit `20be03e`, copie de travail propre. Analyse : `python -m experiments.analysis.compare_at_budget bench3_base_budget bench3_modele_dur`. Entrées : `experiments/EXPLOG.md`.

## 1. Le levier

`MiniZincLocalSolver` reçoit un second adaptateur, `feasible_adapter`, sur le modèle de référence (couverture dure). Il ré-optimise les entrées **faisables** ; les entrées infaisables restent au modèle assoupli, pour être réparées. Réglage : `AssemblySettings.hard_model_when_feasible`.

Pour une entrée faisable, le modèle assoupli a déjà la borne `cout_penalise ≤ coût de l'entrée`. Une violation de couverture coûte au moins 10⁶, donc cette borne exclut déjà toute violation : les deux modèles ont **les mêmes solutions**. Seule la propagation change (contrainte directe plutôt que pénalité réifiée). On attend donc une économie d'effort, pas de meilleurs sous-problèmes.

## 2. Protocole

- Configuration économique de Mély, avec ou sans le levier, arrêtée à **330 unités de temps déterministe** cumulé (`effort_budget`, plafond de 200 générations). Le budget de 100 unités se lit sur les mêmes trajectoires, dont il est un préfixe.
- Base et levier sur la même machine, mêmes graines (0 à 20) ; comparaison appariée par graine, test de Wilcoxon exact.
- **Cohérence :** la base du serveur reproduit exactement la base prolongée sur leur préfixe commun : coût et effort identiques pour les graines 17 à 20 (déjà sur le serveur) ; coût identique pour les graines du Mac, sauf la graine 12 (écart d'architecture connu, `bench3_base_prolongee.md`, section 3.1).

## 3. Micro-banc préalable

Sur les 21 meilleurs horaires de la base prolongée, tous faisables, avec les mêmes employés libérés pour les deux modèles (4 sous-problèmes par horaire) :

| Voisinage | Sous-problèmes | Coût : référence meilleure / égale / pire | Effort référence / assoupli (médiane par sous-problème) |
|---:|---:|---|---:|
| 1 | 84 | 0 / 84 / 0 | 0,86 |
| 2 | 84 | 0 / 84 / 0 | 0,89 |

Tous les sous-problèmes sont résolus à l'optimum par les deux modèles. Seuls **36 %** des appels de la base portent sur une entrée faisable (de 23 % à 46 % selon la graine) : on prévoyait environ 4 % d'économie au total.

## 4. Résultats

**Coût dans le budget :**

| Budget | Base : min / Q1 / médiane / Q3 / max | Modèle dur : min / Q1 / médiane / Q3 / max | Modèle dur meilleur / égal / pire | Wilcoxon (base − levier) |
|---:|---|---|---|---|
| 100 | 22 / 30 / 38 / 46 / 51 | 22 / 29 / 37 / 47 / 56 | 8 / 11 / 2 | W+ = 41, n = 10, p = 0,18 |
| 330 | 22 / 27 / 30 / 35 / 48 | 22 / 28 / 32 / 34 / 48 | 4 / 10 / 7 | W+ = 25, n = 11, p = 0,50 |

**Aucun effet significatif sur le coût**, à aucun des deux budgets. Le signe s'inverse même d'un budget à l'autre.

**Effort.** À génération égale, le modèle dur dépense un peu moins : effort cumulé médian de 0,97 fois celui de la base à la génération 10, de 0,94 à la génération 26, puis de 0,94 à 0,95. C'est un peu plus que les 4 % prévus, sans doute parce que les sous-problèmes faisables pendant la recherche sont moins faciles que ceux des horaires finaux du micro-banc. Le modèle dur atteint ainsi plus de générations dans le budget de 100 (médiane 29 contre 24), mais autant dans celui de 330 (80 contre 80).

**Effort pour atteindre un coût** (médiane parmi les graines qui l'atteignent) :

| Coût visé | Base : graines, effort | Modèle dur : graines, effort |
|---:|---|---|
| 40 | 19, 86 | 20, 83 |
| 35 | 17, 122 | 17, 88 |
| 30 | 13, 111 | 9, 82 |
| 25 | 4, 122 | 2, 92 |

Le modèle dur atteint les coûts visés un peu plus tôt, mais pas plus souvent : moins de graines atteignent 30 et 25.

**Les trajectoires divergent tôt :** les solutions des sous-problèmes sont de même coût, mais pas toujours les mêmes horaires (les égalités se départagent autrement), et une différence se propage ensuite à toute l'exécution. Divergence du coût en médiane à la génération 10 ; 4 graines ne divergent jamais. Les écarts graine par graine (de −16 à +12 au budget 330) mesurent donc surtout la **sensibilité** de l'algorithme à de petites perturbations, pas un effet du levier.

## 5. Conclusions

1. **Le modèle dur ne rapproche pas de l'optimum :** aucun effet significatif sur le coût à budget égal (p = 0,18 à 100 unités, p = 0,50 à 330).
2. **Il économise environ 5 % d'effort**, ce qui donne quelques générations de plus à petit budget, sans effet mesurable.
3. Il n'agit que sur les entrées faisables, un tiers des appels, dont les sous-problèmes (voisinage 1) sont déjà résolus à l'optimum. Ce n'est pas là que la recherche locale perd.
4. **Où elle perd : la réparation.** Après la recherche locale, 40 à 45 % des enfants restent infaisables, et les individus d'un restart le restent presque tous (0,1 % de faisables). Le levier suivant devrait viser la réparation des infaisables (voisinage plus grand ou guidé par la couverture pour eux), plutôt que l'optimisation des faisables.
5. **Variabilité :** une perturbation minime change le coût final d'une graine de ±10 points. Les comparaisons à 21 graines ne détectent que des effets francs ; c'est à garder en tête pour les leviers suivants.

L'option reste disponible (désactivée par défaut). `bench3_base_budget` sert désormais de base, sur le serveur, à budget égal, pour les leviers suivants.
