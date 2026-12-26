"""Synthetic stable 3.3.0 -> 3.3.1 migration acceptance; never play a game."""
import ctypes
from pathlib import Path
import sys

from anything_plays.build_identity import current_identity, make_identity
from anything_plays.libretro_save import SaveRAM
from anything_plays.v32_sram_fixture import ROM_FOLDER, ROM_NAME, ROM_CANARY, OLD_SRAM, NEW_SRAM
from anything_plays.v331_installed_smoke import verify_native_routes

THEME = "Plum Dark"
VOLUME = 37
DISABLED = "(None)"


def exercise_upgrade(app, root, systems):
    identity = make_identity("v331_stable_candidate")
    home = Path.home()
    if (not getattr(sys, "frozen", False)
            or current_identity() != identity or root.title() != identity["title"]
            or app.preferences_path != home/".config/anything-plays-31/preferences.json"):
        raise RuntimeError("Wrong frozen stable upgrade identity")
    if (app.armed or app.cap is not None or app._gamepad.api is not None
            or app.emu.running or getattr(app,"current_rom",None)):
        raise RuntimeError("Upgrade smoke must never activate input or game")
    if (app.theme_name.get()!=THEME or app.volume_percent.get()!=VOLUME
            or app.system_key.get()!="gba"
            or app.profile_store.get("gba")["mapping"]["B"]!=DISABLED
            or app.profile_store.get("snes")["mapping"]["X"]!=DISABLED):
        raise RuntimeError("Existing stable settings or console mappings not retained")
    from anything_plays.gba_emulator import Emulator
    binary = Path(sys.executable).resolve()
    cores = (binary.parent.parent / "Resources" / "cores"
             if sys.platform == "darwin" else binary.parent / "cores")
    count = verify_native_routes(systems, Emulator(), cores)
    rom=home/ROM_FOLDER/ROM_NAME
    legacy=rom.with_suffix(".sav")
    if (rom.parent.is_symlink() or rom.is_symlink() or legacy.is_symlink()
            or rom.read_bytes()!=ROM_CANARY or legacy.read_bytes()!=OLD_SRAM):
        raise RuntimeError("Synthetic stable SRAM fixture invalid")
    memory=ctypes.create_string_buffer(len(OLD_SRAM))
    save=SaveRAM(rom,lambda _:ctypes.addressof(memory),lambda _:len(OLD_SRAM))
    if save.path!=legacy:
        raise RuntimeError("Stable upgrade redirected existing save")
    save.restore()
    if memory.raw!=OLD_SRAM:
        raise RuntimeError("Stable upgrade could not read old SRAM")
    memory.raw=NEW_SRAM
    if not save.persist() or save.persist():
        raise RuntimeError("Stable SRAM write/unchanged-write failed")
    restored=ctypes.create_string_buffer(len(NEW_SRAM))
    cold=SaveRAM(rom,lambda _:ctypes.addressof(restored),lambda _:len(NEW_SRAM))
    cold.restore()
    if (cold.path!=legacy or restored.raw!=NEW_SRAM or legacy.read_bytes()!=NEW_SRAM
            or rom.read_bytes()!=ROM_CANARY):
        raise RuntimeError("Stable SRAM cold restore failed")
    app.save_preferences(strict=True)
    return {"v331_stable_settings_retained":True,"v331_stable_profile_mappings_retained":True,
            "v331_stable_sram_roundtrip":True,"v331_stable_native_routes":count,
            "v331_stable_identity_verified":True}
