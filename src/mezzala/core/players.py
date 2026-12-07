from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum

ATTRIBUTE_NAMES: tuple[str, ...] = (
    "crossing", "dribbling", "finishing", "heading", "long_shots", "marking", "off_the_ball", "passing",
    "penalty_taking", "tackling", "vision", "handling", "aerial_reach", "command_of_area", "communication",
    "kicking", "throwing", "anticipation", "decisions", "one_on_ones", "positioning", "reflexes",
    "first_touch", "technique", "flair", "corners", "teamwork", "work_rate", "long_throws", "eccentricity",
    "rushing_out", "punching", "acceleration", "free_kick_taking", "strength", "stamina", "pace",
    "jumping_reach", "leadership", "dirtiness", "balance", "bravery", "consistency", "aggression", "agility",
    "important_matches", "injury_proneness", "versatility", "natural_fitness", "determination", "composure",
    "concentration",
)  # fmt: skip

POSITION_CODES: tuple[str, ...] = (
    "gk", "sw", "dl", "dc", "dr", "wbl", "wbr", "dm", "ml", "mc", "mr", "aml", "amc", "amr", "stc",
)  # fmt: skip


class ReleaseScope(StrEnum):
    ANY = "any"
    DOMESTIC = "domestic"
    FOREIGN = "foreign"


@dataclass(frozen=True)
class ReleaseClause:
    scope: ReleaseScope
    fee: int
    expires: date | None


class DealStage(StrEnum):
    SIGNED = "signed"
    FEE_AGREED = "fee agreed"
    BID_SUBMITTED = "bid submitted"
    OFFERED = "offered"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class PendingDeal:
    club_uid: int | None
    club_name: str | None
    starts: date | None
    ends: date | None
    wage: int | None
    stage: DealStage = DealStage.UNKNOWN
    fee: int | None = None


@dataclass(frozen=True)
class Injury:
    day: date
    severity: str | None
    cause: str | None


@dataclass(frozen=True)
class SeasonStats:
    minutes: int
    starts: int
    substitute_appearances: int
    average_rating: float | None
    goals: int
    assists: int
    expected_goals: float
    expected_assists: float
    shots: int
    key_passes: int
    progressive_passes: int
    dribbles: int
    tackles_completed: int
    interceptions: int
    headers_won: int | None
    player_of_the_match: int


@dataclass(frozen=True)
class Player:
    uid: int
    name: str
    age: int
    birth_date: date | None
    club_uid: int | None
    club_name: str | None
    position_ratings: Mapping[str, int]
    current_ability: int
    potential_ability: int
    value: int | None
    wage: int | None
    contract_end: date | None
    on_loan: bool
    loan_parent_club_uid: int | None
    loan_end: date | None
    attributes: Mapping[str, int]
    reputation: int
    professionalism: int
    ambition: int
    first_team: bool | None
    club_reputation: int | None
    club_nation_id: int | None
    league_id: int | None
    youth_contract: bool | None
    release_clauses: tuple[ReleaseClause, ...]
    loan_wage: int | None
    adaptability: int | None = None
    loyalty: int | None = None
    pressure: int | None = None
    sportsmanship: int | None = None
    temperament: int | None = None
    controversy: int | None = None
    left_foot: int | None = None
    right_foot: int | None = None
    height_cm: int | None = None
    traits: tuple[str, ...] = ()
    condition: int | None = None
    match_sharpness: int | None = None
    banned_from: tuple[str, ...] = ()
    injury: str | None = None
    injured_until: date | None = None
    injuries: tuple[Injury, ...] = ()
    season: SeasonStats | None = None
    nationalities: tuple[str, ...] = ()
    club_country: str | None = None
    squad_status: str | None = None
    renewal_offer: PendingDeal | None = None
    moves_lined_up: tuple[PendingDeal, ...] = ()
    last_wage: int | None = None
    last_club_name: str | None = None
    last_club_country: str | None = None

    @property
    def headroom(self) -> int:
        return max(self.potential_ability - self.current_ability, 0)

    @property
    def is_free_agent(self) -> bool:
        return self.club_uid is None

    @property
    def costs_no_fee(self) -> bool:
        return self.is_free_agent or self.value == 0


@dataclass(frozen=True)
class Budget:
    transfer_remaining: int | None
    wage_budget_weekly: int | None
    wage_payroll_weekly: int | None
    month: date | None = None

    @property
    def wage_headroom_weekly(self) -> int | None:
        if self.wage_budget_weekly is None or self.wage_payroll_weekly is None:
            return None
        return self.wage_budget_weekly - self.wage_payroll_weekly


@dataclass(frozen=True)
class ClubFinances:
    balance: int
    transfer_budget: int
    wage_budget_weekly: int
    wage_payroll_weekly: int

    @property
    def needs_money(self) -> bool:
        return self.balance < 0 or self.wage_payroll_weekly > self.wage_budget_weekly


@dataclass(frozen=True)
class Vacancy:
    club_uid: int
    club_name: str
    club_reputation: int | None
    advertised: date | None
    balance: int | None
    transfer_budget: int | None


@dataclass(frozen=True)
class Match:
    day: date
    competition_id: int | None
    home_club_uid: int
    home_club_name: str
    away_club_uid: int
    away_club_name: str
    played: bool
    home_goals: int | None
    away_goals: int | None
    neutral: bool
    home_team_slot: int | None
    away_team_slot: int | None


@dataclass(frozen=True)
class StaffMember:
    name: str
    job: str
    age: int | None
    ratings: Mapping[str, int]


@dataclass(frozen=True)
class SlotRoles:
    in_possession: str | None
    out_of_possession: str | None


@dataclass(frozen=True)
class Tactic:
    name: str
    mentality: str
    positions: tuple[str | None, ...]
    roles: tuple[SlotRoles, ...] = ()


@dataclass(frozen=True)
class MentoringGroup:
    label: str
    member_uids: tuple[int, ...]


@dataclass(frozen=True)
class Snapshot:
    game_date: date
    club_uid: int
    club_name: str
    club_reputation: int
    club_nation_id: int | None
    budget: Budget
    players: tuple[Player, ...]
    vacancies: tuple[Vacancy, ...]
    matches: tuple[Match, ...]
    staff: tuple[StaffMember, ...] = ()
    tactics: tuple[Tactic, ...] = ()
    mentoring: tuple[MentoringGroup, ...] = ()
    club_finances: Mapping[int, ClubFinances] = field(default_factory=dict[int, ClubFinances])

    def by_uid(self) -> dict[int, Player]:
        return {player.uid: player for player in self.players}


@dataclass(frozen=True)
class WatchedPlayer:
    uid: int
    birth_date: date | None
    name: str
    added_on: date
    value: int | None
    current_ability: int
    club_name: str | None
    note: str


class RejectionReason(StrEnum):
    WAGE = "wage too high"
    WONT_MOVE = "won't move"
    FEE = "fee too high"
    LOAN_TERMS = "loan terms"
    OTHER = "other"


@dataclass(frozen=True)
class RejectedPlayer:
    uid: int
    birth_date: date | None
    name: str
    added_on: date
    note: str
    reason: RejectionReason = RejectionReason.OTHER


@dataclass(frozen=True)
class PastPlayers:
    game_date: date
    by_uid: Mapping[int, Player]


def is_same_person(earlier: Player, later: Player) -> bool:
    return earlier.uid == later.uid and earlier.birth_date == later.birth_date
