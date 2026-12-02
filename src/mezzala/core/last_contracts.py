from collections.abc import Iterable
from dataclasses import replace

from mezzala.core.players import Player, Snapshot, is_same_person


def has_last_contract(player: Player) -> bool:
    return player.last_wage is not None or player.last_club_name is not None


def needs_last_contract(player: Player) -> bool:
    return player.is_free_agent and not has_last_contract(player)


def carried_over(now: Player, before: Player) -> Player | None:
    if not before.is_free_agent:
        return replace(
            now, last_wage=before.wage, last_club_name=before.club_name, last_club_country=before.club_country
        )
    if has_last_contract(before):
        return replace(
            now,
            last_wage=before.last_wage,
            last_club_name=before.last_club_name,
            last_club_country=before.last_club_country,
        )
    return None


def with_last_contracts(snapshot: Snapshot, earlier_newest_first: Iterable[Snapshot]) -> Snapshot:
    players = list(snapshot.players)
    waiting = {player.uid: index for index, player in enumerate(players) if needs_last_contract(player)}
    for earlier in earlier_newest_first:
        if not waiting:
            break
        for before in earlier.players:
            index = waiting.get(before.uid)
            if index is None or not is_same_person(before, players[index]):
                continue
            found = carried_over(players[index], before)
            if found is not None:
                players[index] = found
                del waiting[before.uid]
    return replace(snapshot, players=tuple(players))
