"""Opt-in, in-memory recency for successfully displayed embedded games.

Only console keys and the existing local path-derived favorite identifiers
are retained. No titles, raw paths, timestamps, playtime, or disk writes.
"""
from collections import OrderedDict

from anything_plays.rom_favorites import favorite_id

MAX_RECENT_GAMES = 128


class RecentRomHistory:
    def __init__(self):
        self.enabled = False
        self._entries = OrderedDict()
        self._last_generation = None

    def set_enabled(self, enabled):
        if type(enabled) is not bool:
            raise ValueError("Invalid recent games setting.")
        self.enabled = enabled
        if not enabled:
            self.clear()
            self._last_generation = None

    def clear(self):
        # Keep the last observed generation so clearing during an active
        # session does not immediately repopulate the history.
        self._entries.clear()

    def order(self, system):
        return tuple(key for console, key in reversed(self._entries)
                     if console == system)

    def record(self, system, rom, generation):
        if (not self.enabled or type(generation) is not int
                or generation < 0 or generation == self._last_generation):
            return False
        key = (system, favorite_id(system, rom))
        self._entries[key] = None
        self._entries.move_to_end(key)
        while len(self._entries) > MAX_RECENT_GAMES:
            self._entries.popitem(last=False)
        self._last_generation = generation
        return True


def record_displayed_game(app, generation):
    """Record only a current, running embedded session after canvas publication.

    Optional history must never interrupt gameplay or start a filesystem scan.
    A delayed render from a stopped/replaced session cannot register its ROM.
    """
    history = getattr(app, "_recent_rom_history", None)
    if (history is None or not history.enabled
            or generation == history._last_generation):
        return False
    try:
        if getattr(app, "_closing", False):
            return False
        emu = app.emu
        system = app.system_key.get()
        rom = app.current_rom
        if not rom or not app.uses_embedded_emulator():
            return False
        with emu.lock:
            if (emu.session_generation != generation or emu.running is not True
                    or emu.stop_event.is_set() or emu.frame is None
                    or emu.system != system or emu.rom != rom):
                return False
        return history.record(system, rom, generation)
    except Exception:
        # History is an optional convenience, not part of the native pipeline.
        return False
