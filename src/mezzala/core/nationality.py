from mezzala.core.players import Player

WORK_PERMIT_FREE_NATIONS = frozenset({"England", "Scotland", "Wales", "Northern Ireland", "Republic of Ireland"})
UNKNOWN_NATIONALITY = "unknown"
UK_NATIONS = frozenset({"England", "Scotland", "Wales", "Northern Ireland"})
EU_EEA_NATIONS = frozenset({
    "Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czech Republic", "Denmark", "Estonia", "Finland",
    "France", "Germany", "Greece", "Hungary", "Republic of Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg",
    "Malta", "Netherlands", "Poland", "Portugal", "Romania", "Slovakia", "Slovenia", "Spain", "Sweden",
    "Iceland", "Liechtenstein", "Norway",
})  # fmt: skip


def nationality_label(player: Player) -> str:
    return ", ".join(player.nationalities) or UNKNOWN_NATIONALITY


def needs_no_work_permit(player: Player) -> bool:
    return any(nation in WORK_PERMIT_FREE_NATIONS for nation in player.nationalities)


def holds_nationality(player: Player, nation: str) -> bool:
    wanted = nation.strip().casefold()
    return any(held.casefold() == wanted for held in player.nationalities)


def is_compatriot(player: Player, country: str) -> bool:
    if country in UK_NATIONS:
        return any(nation in UK_NATIONS for nation in player.nationalities)
    return holds_nationality(player, country)


def holds_eu_eea_nationality(player: Player) -> bool:
    return any(nation in EU_EEA_NATIONS for nation in player.nationalities)
