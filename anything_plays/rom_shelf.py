"""Bounded in-memory navigation of an already discovered local ROM library.

Search only filenames; do not open games or art, resolve paths, or scan disks.
The scanner retains its existing directory/game limits.
"""
from dataclasses import dataclass
import unicodedata

ROM_PAGE_SIZE = 48
MAX_QUERY_CHARS = 256
ROM_SORT_MODES = ("Title A-Z", "Title Z-A", "Favorites first", "Recently played")


def _search_text(value):
    value = unicodedata.normalize("NFKC", value).casefold()
    return value.replace("_", " ").replace("-", " ")


@dataclass(frozen=True)
class RomPage:
    games: tuple
    total: int
    index: int
    pages: int


def matching_roms(games, query=""):
    """Filter already discovered titles without touching the filesystem."""
    words = _search_text(str(query)[:MAX_QUERY_CHARS]).split()
    if not words:
        return tuple(games)
    matches = []
    for game in games:
        title = _search_text(game.stem)
        if all(word in title for word in words):
            matches.append(game)
    return tuple(matches)


def _title_key(game):
    return (game.stem.casefold(), str(game).casefold(), str(game))


def select_rom_page(games, query="", index=0, *, sort_mode=None, favorites=(), recent=()):
    """Filter and optionally sort all discovered games before pagination.

    Multiple whitespace-separated terms all match the normalized title.
    No regex, paths, filesystem access, or new background worker.
    """
    matches = matching_roms(games, query)
    if sort_mode == ROM_SORT_MODES[0]:
        matches = sorted(matches, key=_title_key)
    elif sort_mode == ROM_SORT_MODES[1]:
        matches = sorted(matches, key=_title_key, reverse=True)
    elif sort_mode == ROM_SORT_MODES[2]:
        favorite_games = set(favorites)
        matches = sorted(matches, key=lambda game: (
            game not in favorite_games, _title_key(game)))
    elif sort_mode == ROM_SORT_MODES[3]:
        recent_ranks = {game: rank for rank, game in enumerate(recent)}
        matches = sorted(matches, key=lambda game: (
            recent_ranks.get(game, len(recent_ranks)), _title_key(game)))
    total = len(matches)
    pages = max(1, (total + ROM_PAGE_SIZE - 1) // ROM_PAGE_SIZE)
    index = min(max(0, index), pages - 1)
    start = index * ROM_PAGE_SIZE
    return RomPage(tuple(matches[start:start + ROM_PAGE_SIZE]), total, index, pages)
