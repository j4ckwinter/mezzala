from dataclasses import dataclass
from enum import IntEnum

from mezzala.core.players import Player
from mezzala.core.squad import NOT_COUNTED_ON

ROTATION_BELOW_SQUAD_LEVEL = 10
COUNTED_ON = frozenset({"star player", "important player", "regular starter", "first choice goalkeeper"})
WANTS_REGULAR_FOOTBALL = frozenset({"breakthrough prospect", "b team regular"})


class PlayingTime(IntEnum):
    BACKUP = 0
    ROTATION = 1
    REGULAR_STARTER = 2


PLAYING_TIME_WORDS = {
    PlayingTime.BACKUP: "backup",
    PlayingTime.ROTATION: "rotation",
    PlayingTime.REGULAR_STARTER: "regular starter",
}


@dataclass(frozen=True)
class LoanTerms:
    available: bool
    promise_needed: str
    he_would_be_with_you: str
    realistic: bool

    def short(self) -> str:
        if not self.available:
            return "not available: his club counts on him"
        verdict = "realistic" if self.realistic else "unrealistic"
        return f"{verdict}: his club would want {self.promise_needed}, he would be {self.he_would_be_with_you} with you"


def demanded(player: Player) -> PlayingTime:
    if player.squad_status in WANTS_REGULAR_FOOTBALL:
        return PlayingTime.REGULAR_STARTER
    if player.squad_status in NOT_COUNTED_ON:
        return PlayingTime.BACKUP
    return PlayingTime.ROTATION


def place_with_you(player: Player, squad_level: float) -> PlayingTime:
    if player.current_ability >= squad_level:
        return PlayingTime.REGULAR_STARTER
    if player.current_ability >= squad_level - ROTATION_BELOW_SQUAD_LEVEL:
        return PlayingTime.ROTATION
    return PlayingTime.BACKUP


def loan_terms(player: Player, squad_level: float) -> LoanTerms:
    available = not (player.is_free_agent or player.on_loan or player.squad_status in COUNTED_ON)
    needed, place = demanded(player), place_with_you(player, squad_level)
    return LoanTerms(
        available,
        PLAYING_TIME_WORDS[needed],
        PLAYING_TIME_WORDS[place],
        available and place >= needed,
    )
