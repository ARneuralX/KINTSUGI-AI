"""Apply matching antibody templates to an Armor model."""
from kintsugi.domain.models import Agent, Antibody, Armor
from kintsugi.memory.similarity import similarity


def matching_antibodies(
    antibodies: list[Antibody], attack: str, threshold: float = 0.25
) -> list[Antibody]:
    """Select antibodies whose stored signature resembles the attack."""
    return [
        antibody for antibody in antibodies
        if similarity(antibody.signature + " " + antibody.fingerprint, attack) >= threshold
    ]


def vaccinate(agent: Agent, antibodies: list[Antibody], attack: str) -> tuple[Armor, list[str]]:
    """Apply matching typed Armor fields and return matched antibody IDs."""
    armor = Armor(id=agent.armor_id or "vaccinated-armor")
    matched = matching_antibodies(antibodies, attack)
    for antibody in matched:
        allowed = set(Armor.model_fields)
        update = {key: value for key, value in antibody.patch_template.items() if key in allowed}
        armor = armor.model_copy(update=update)
    return armor, [antibody.id for antibody in matched]
