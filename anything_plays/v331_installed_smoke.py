"""Explicit frozen private 3.3.1 acceptance checks with synthetic fixtures only."""
import ctypes
from pathlib import Path
import sys

from anything_plays.build_identity import current_identity, make_identity
from anything_plays.libretro_save import SaveRAM
from anything_plays.core_locator import find_core

FIXTURE_DIR="AP331-SYNTHETIC-QA"
ROM_NAME="not-a-real-game.gba"
ROM_BYTES=b"Anything Plays synthetic storage fixture, not a runnable game"
OLD_SAVE=b"stable-canary"
PRIVATE_SAVE=b"private-bytes"
EMPTY_SAVE=b"new-test-data"


def exercise_private_install(app, root, systems):
    """Verify actual running private GUI, native routing and private SRAM isolation."""
    identity=make_identity("v331_candidate")
    if (not getattr(sys,"frozen",False) or current_identity()!=identity
            or root.title()!=identity["title"]
            or app.preferences_path!=Path.home()/".config"/identity["settings_namespace"]/"preferences.json"):
        raise RuntimeError("Incorrect frozen private identity")
    def inert():
        return (app.armed is False and app.cap is None
                and app._gamepad.api is None and app.emu.running is False
                and not getattr(app,"current_rom",None))
    if not inert():
        raise RuntimeError("Private QA started live input or gameplay")
    if len(systems)!=18 or any(not find_core(key) for key in systems):
        raise RuntimeError("Installed full native console routing unavailable")
    folder=Path.home()/FIXTURE_DIR
    rom=folder/ROM_NAME
    legacy=rom.with_suffix(".sav")
    if (folder.is_symlink() or rom.is_symlink() or legacy.is_symlink()
            or rom.read_bytes()!=ROM_BYTES or legacy.read_bytes()!=OLD_SAVE):
        raise RuntimeError("Synthetic save isolation fixture missing")
    memory=ctypes.create_string_buffer(EMPTY_SAVE,len(EMPTY_SAVE))
    save=SaveRAM(rom,lambda _:ctypes.addressof(memory),lambda _:len(EMPTY_SAVE))
    if save.path==legacy or save.path.exists():
        raise RuntimeError("Private QA save path is not new and isolated")
    save.restore()
    if memory.raw!=EMPTY_SAVE:
        raise RuntimeError("Private QA read stable SRAM")
    memory.raw=PRIVATE_SAVE
    if not save.persist() or save.persist():
        raise RuntimeError("Private SRAM write/unchanged-write behavior failed")
    cold=ctypes.create_string_buffer(len(PRIVATE_SAVE))
    restored=SaveRAM(rom,lambda _:ctypes.addressof(cold),lambda _:len(PRIVATE_SAVE))
    restored.restore()
    if cold.raw!=PRIVATE_SAVE or legacy.read_bytes()!=OLD_SAVE or rom.read_bytes()!=ROM_BYTES:
        raise RuntimeError("Private SRAM cold restore or stable isolation failed")
    # Real frozen playground, not a mocked source import or an emulator session.
    from anything_plays.ui_control_playground import show_control_playground
    window=show_control_playground(app)
    root.update_idletasks()
    if window is None or not window.winfo_exists():
        raise RuntimeError("Frozen control playground did not open")
    window.destroy()
    app._control_playground_window=None
    if not inert():
        raise RuntimeError("Synthetic QA activated live input")
    return {"v331_frozen_identity_verified":True,
            "v331_input_disarmed":True,
            "v331_native_console_routes":18,
            "v331_private_sram_roundtrip":True,
            "v331_stable_sram_unchanged":True,
            "v331_control_playground_opened":True}
