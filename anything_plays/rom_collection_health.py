"""Read-only collection audit over an existing bounded ROM scan.

Title similarity is lexical, not proof of duplicate contents. No disk reads,
file hashes, deletion, network calls, or changes to preferences are needed.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
import unicodedata

from anything_plays.rom_library import MAX_GAMES


def title_key(title):
    normalized = unicodedata.normalize("NFKC", title).casefold()
    return " ".join(normalized.replace("_", " ").replace("-", " ").split())


@dataclass(frozen=True)
class TitleGroup:
    key: str
    games: tuple


@dataclass(frozen=True)
class CollectionHealth:
    total: int
    favorite_count: int
    favorites_outside_scan: int
    extensions: tuple
    similar_titles: tuple
    at_game_limit: bool

    @property
    def similar_game_count(self):
        return sum(len(group.games) for group in self.similar_titles)


def inspect_collection(games, ids, favorites):
    """Inspect the discovered paths and already calculated favorite identifiers.

    An absent favorite might be outside the selected folder, beyond a scan
    limit, or on unavailable storage. Never describe it as a deleted file.
    """
    paths = tuple(dict.fromkeys(games))
    if len(paths) > MAX_GAMES:
        raise ValueError("Collection exceeds the supported scan limit.")
    favorite_keys = set(favorites)
    discovered_ids = {ids[game] for game in paths}
    groups = defaultdict(list)
    extensions = Counter()
    for game in paths:
        extensions[game.suffix.casefold() or "(none)"] += 1
        key = title_key(game.stem)
        if key:
            groups[key].append(game)
    similar = tuple(
        TitleGroup(key, tuple(sorted(members, key=lambda p: (str(p).casefold(), str(p)))))
        for key, members in sorted(groups.items())
        if len(members) > 1
    )
    return CollectionHealth(
        total=len(paths),
        favorite_count=len(favorite_keys & discovered_ids),
        favorites_outside_scan=len(favorite_keys - discovered_ids),
        extensions=tuple(sorted(extensions.items())),
        similar_titles=similar,
        at_game_limit=len(paths) >= MAX_GAMES,
    )
