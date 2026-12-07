from dataclasses import dataclass

from mezzala.core.players import SlotRoles, Tactic
from mezzala.core.positions import GROUP_OF_POSITION_CODE, PositionGroup
from mezzala.core.roles import Role, Side, UnknownRole, find_role

SLOT_SEPARATOR = ":"
CENTRAL_SLOT_PREFIXES = ("STC", "AMC", "DMC", "MC", "DC")
WIDE_SLOT_CODES = {
    "DL": "dl", "DR": "dr", "WBL": "wbl", "WBR": "wbr", "ML": "ml", "MR": "mr", "AML": "aml", "AMR": "amr",
}  # fmt: skip
CENTRAL_POSITION_CODES = {"STC": "stc", "AMC": "amc", "DMC": "dm", "MC": "mc", "DC": "dc"}
SINGLE_SLOT_CODES = {"GK": "gk", "DM": "dm", "ST": "stc"}
SIDE_LETTERS = {"L": Side.LEFT, "R": Side.RIGHT}
SIDE_OF_POSITION_CODE = {
    "dl": Side.LEFT, "wbl": Side.LEFT, "ml": Side.LEFT, "aml": Side.LEFT,
    "dr": Side.RIGHT, "wbr": Side.RIGHT, "mr": Side.RIGHT, "amr": Side.RIGHT,
}  # fmt: skip
STAND_IN_ROLES: dict[PositionGroup, str] = {
    PositionGroup.GOALKEEPER: "goalkeeper",
    PositionGroup.CENTRE_BACK: "centre-back",
    PositionGroup.LEFT_BACK: "full-back",
    PositionGroup.RIGHT_BACK: "full-back",
    PositionGroup.DEFENSIVE_MIDFIELD: "defensive midfielder",
    PositionGroup.CENTRAL_MIDFIELD: "central midfielder",
    PositionGroup.ATTACKING_MIDFIELD: "attacking midfielder",
    PositionGroup.LEFT_WING: "winger",
    PositionGroup.RIGHT_WING: "winger",
    PositionGroup.STRIKER: "advanced forward",
}


class BadSlot(ValueError):
    pass


@dataclass(frozen=True)
class Slot:
    label: str
    group: PositionGroup
    side: Side | None
    roles: tuple[Role, ...]


def position_of(label: str) -> tuple[str, Side | None]:
    if label in SINGLE_SLOT_CODES:
        return SINGLE_SLOT_CODES[label], None
    if label in WIDE_SLOT_CODES:
        return WIDE_SLOT_CODES[label], SIDE_LETTERS[label[-1]]
    for prefix in CENTRAL_SLOT_PREFIXES:
        rest = label.removeprefix(prefix)
        if rest != label and rest in ("", *SIDE_LETTERS):
            return CENTRAL_POSITION_CODES[prefix], SIDE_LETTERS.get(rest)
    raise BadSlot(
        f"'{label}' is not a slot mezzala knows. Use FM's position codes: GK, DL, DCL, DC, DCR, DR, WBL, WBR, "
        "DM, DMCL, DMCR, ML, MCL, MC, MCR, MR, AML, AMCL, AMC, AMCR, AMR, STCL, STC, STCR."
    )


def parse_slot(text: str) -> Slot:
    label, separator, role = text.partition(SLOT_SEPARATOR)
    if not separator or not role.strip():
        raise BadSlot(f"'{text}' needs a slot and a role, like 'AML: inside forward'.")
    code, side = position_of(label.strip().upper())
    return Slot(label.strip().upper(), GROUP_OF_POSITION_CODE[code], side, (find_role(role),))


@dataclass(frozen=True)
class SavedSlots:
    slots: list[Slot]
    notes: list[str]


def known_role(name: str | None) -> Role | None:
    if name is None:
        return None
    try:
        return find_role(name)
    except UnknownRole:
        return None


def saved_slot(code: str, named: SlotRoles) -> tuple[Slot, str | None]:
    group = GROUP_OF_POSITION_CODE[code]
    names = [name for name in (named.in_possession, named.out_of_possession) if name is not None]
    roles = tuple(role for name in names if (role := known_role(name)) is not None)
    label = code.upper()
    unknown = [name for name in names if known_role(name) is None]
    if roles:
        note = f"{label}: mezzala has no attributes for {', '.join(unknown)}, so it was left out" if unknown else None
        return Slot(label, group, SIDE_OF_POSITION_CODE.get(code), roles), note
    stand_in = find_role(STAND_IN_ROLES[group])
    read = f"the save's {' and '.join(unknown)}" if unknown else "no role the save names"
    note = f"{label}: scored as {stand_in.name}, standing in for {read}"
    return Slot(label, group, SIDE_OF_POSITION_CODE.get(code), (stand_in,)), note


def saved_slots(tactic: Tactic) -> SavedSlots:
    named = tactic.roles or tuple(SlotRoles(None, None) for _ in tactic.positions)
    slots: list[Slot] = []
    notes: list[str] = []
    for code, roles in zip(tactic.positions, named, strict=True):
        if code is None:
            continue
        slot, note = saved_slot(code, roles)
        slots.append(slot)
        notes.extend([note] if note else [])
    return SavedSlots(slots, notes)
