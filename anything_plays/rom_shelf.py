"""Bounded in-memory navigation of an already discovered local ROM library.

Search only filenames; do not open games or art, resolve paths, or scan disks.
The scanner retains its existing directory/game limits.
"""
from dataclasses import dataclass
import unicodedata

ROM_PAGE_SIZE = 48
MAX_QUERY_CHARS = 256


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
    return tuple(game for game in games
                 if all(word in _search_text(game.stem) for word in words))


def select_rom_page(games, query="", index=0):
    """Keep discovery order and make every discovered game reachable.

    Multiple whitespace-separated terms all match the normalized title.
    No regex, paths, filesystem access, or new background worker.
    """
    matches = matching_roms(games, query)
    total = len(matches)
    pages = max(1, (total + ROM_PAGE_SIZE - 1) // ROM_PAGE_SIZE)
    index = min(max(0, index), pages - 1)
    start = index * ROM_PAGE_SIZE
    return RomPage(matches[start:start + ROM_PAGE_SIZE], total, index, pages)
