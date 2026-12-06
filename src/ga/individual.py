"""Individu de l'algorithme mémétique : un génome, son phénotype décodé et, une fois évalué, son coût."""

import dataclasses
from dataclasses import dataclass, field

from src.ga.chromosome import Encoding
from src.model.evaluation import CostBreakdown
from src.model.horaire import Horaire


@dataclass(frozen=True)
class Individu[G]:
    """Individu immuable (D7) : génome, horaire décodé une seule fois à la construction, coût optionnel.

    Construire un individu par ``from_genome``, qui garantit que ``horaire`` est bien le décodage de
    ``genome``. Les opérateurs ne modifient jamais un individu : ils en retournent un nouveau.

    ``cost`` vaut ``None`` tant que l'individu n'a pas été évalué. C'est une décomposition du coût (D8) ;
    le coût à minimiser est ``cost.total``.

    ``birth`` (étape 10i, structure par âge) est la génération de naissance de la **lignée** de l'individu : la
    génération de création pour un individu de l'initialisation, du restart ou de l'immigration, la plus ancienne de
    celles de ses parents pour un enfant. L'âge d'un individu à la génération ``g`` est ``g - birth``. ``birth`` ne
    compte pas dans l'égalité ni dans le hachage : deux individus de même génome et de même coût sont le même
    individu, quelle que soit leur lignée (dédoublonnage de ``SelectPop``).
    """

    genome: G
    horaire: Horaire
    cost: CostBreakdown | None = None
    birth: int = field(default=0, compare=False)

    @classmethod
    def from_genome(cls, genome: G, encoding: Encoding[G]) -> "Individu[G]":
        """Individu non évalué, dont l'horaire est le décodage de ``genome`` par ``encoding``."""
        return cls(genome=genome, horaire=encoding.decode(genome))

    def is_evaluated(self) -> bool:
        return self.cost is not None

    def with_cost(self, cost: CostBreakdown) -> "Individu[G]":
        """Copie de cet individu avec le coût ``cost`` ; l'individu d'origine n'est pas modifié."""
        return dataclasses.replace(self, cost=cost)

    def with_birth(self, birth: int) -> "Individu[G]":
        """Copie de cet individu avec la génération de naissance de lignée ``birth``."""
        return dataclasses.replace(self, birth=birth)
