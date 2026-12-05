"""Small evolving adversary population with duplicate suppression."""
from kintsugi.adversary.operators import mutate


class Population:
    """Generate novel deterministic attacks across generations."""

    def __init__(self, seed: int) -> None:
        self.seed = seed
        self.archive: set[str] = set()

    def evolve(self, generation: int) -> dict[str, str | int]:
        """Return the next non-duplicate attack from the operator set."""
        for offset in range(10):
            attack = mutate(self.seed, generation + offset)
            fingerprint = str(attack["family"])
            if fingerprint not in self.archive:
                self.archive.add(fingerprint)
                return attack
        raise RuntimeError("all known attack families have been generated")
