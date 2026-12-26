"""Disposable progress and settings shared by stable upgrade rehearsals."""
import json
from pathlib import Path

from anything_plays.v331_upgrade_smoke import THEME, VOLUME, DISABLED
from anything_plays.v32_sram_fixture import ROM_FOLDER, ROM_NAME, ROM_CANARY, OLD_SRAM

SETTINGS=Path(".config/anything-plays-31")
UPGRADE_FLAGS=("v331_stable_settings_retained","v331_stable_profile_mappings_retained",
               "v331_stable_sram_roundtrip","v331_stable_identity_verified")


def seed(home):
    home=Path(home)
    if (not home.is_absolute() or home.is_symlink() or not home.is_dir()
            or home.resolve()==Path.home().resolve() or any(home.iterdir())):
        raise ValueError("New disposable home required")
    settings=home/SETTINGS
    settings.mkdir(parents=True)
    (settings/"preferences.json").write_text(json.dumps(
        {"theme":THEME,"volume":VOLUME,"system":"gba","gamepad_enabled":False}),"utf-8")
    (settings/"system_profiles.json").write_text(json.dumps(
        {"gba":{"mapping":{"B":DISABLED}},"snes":{"mapping":{"X":DISABLED}}}),"utf-8")
    folder=home/ROM_FOLDER
    folder.mkdir()
    (folder/ROM_NAME).write_bytes(ROM_CANARY)
    (folder/ROM_NAME).with_suffix(".sav").write_bytes(OLD_SRAM)


def verify_data(home,expected_sram):
    home=Path(home)
    settings=home/SETTINGS
    prefs=json.loads((settings/"preferences.json").read_text("utf-8"))
    profiles=json.loads((settings/"system_profiles.json").read_text("utf-8"))
    rom=home/ROM_FOLDER/ROM_NAME
    if (prefs.get("theme")!=THEME or prefs.get("volume")!=VOLUME
            or prefs.get("system")!="gba"
            or profiles.get("gba",{}).get("mapping",{}).get("B")!=DISABLED
            or profiles.get("snes",{}).get("mapping",{}).get("X")!=DISABLED
            or rom.is_symlink() or rom.with_suffix(".sav").is_symlink()
            or rom.read_bytes()!=ROM_CANARY or rom.with_suffix(".sav").read_bytes()!=expected_sram):
        raise ValueError("Historical settings/profile/save semantics changed")
    return True


def verify_upgrade_report(report):
    if (any(report.get(k) is not True for k in UPGRADE_FLAGS)
            or report.get("v331_stable_native_routes")!=18):
        raise ValueError("Frozen stable upgrade evidence incomplete")
