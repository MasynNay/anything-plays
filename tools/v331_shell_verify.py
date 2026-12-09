"""Verify a distinct 3.3.1 mGBA-only shell build, never full native QA."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

from anything_plays.build_identity import make_identity, validate_identity
from tools.write_v31_identity import choose_channel

SHELL_TARGETS = {
    "linux-x64": "anything-plays-331-candidate_3.3.1~shellqa1_amd64.deb",
    "windows-x64": "AnythingPlaysSetup-3.3.1-shellqa1.exe",
    "macos-arm64": "AnythingPlays-3.3.1-shellqa1-macos-arm64.dmg",
    "macos-x64": "AnythingPlays-3.3.1-shellqa1-macos-x64.dmg",
}


def check_flags(env):
    if choose_channel(env) != "v331_candidate":
        raise ValueError("3.3.1 private shell requires its own build flag")
    for flag in ("AP_V31_FULL_TEST_CORES", "AP_V21_DEVELOPER_EXTERNAL",
                 "AP_V21_MINIMAL_CORE_BUILD", "AP_V31_NEXT_QA"):
        if env.get(flag) == "1":
            raise ValueError("Conflicting legacy/full native build flag")
    return True


def verify_shell(target, bundle, installer, sha):
    if target not in SHELL_TARGETS or not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Invalid target or source SHA")
    bundle, installer = Path(bundle), Path(installer)
    if (installer.name != SHELL_TARGETS[target] or installer.is_symlink()
            or not installer.is_file() or installer.stat().st_size <= 10000):
        raise ValueError("Incorrect or incomplete shell installer")
    markers = list(bundle.rglob("v31_build_identity.json"))
    if len(markers) != 1:
        raise ValueError("Expected one frozen identity marker")
    identity = validate_identity(json.loads(markers[0].read_text("utf-8")))
    if identity != make_identity("v331_candidate"):
        raise ValueError("Wrong private runtime identity")
    mac = target.startswith("macos")
    root = bundle / "Contents/Resources/cores" if mac else bundle / "cores"
    suffix = ".dylib" if mac else ".dll" if target.startswith("windows") else ".so"
    natives = sorted(p.name for p in root.iterdir()
                     if p.is_file() and p.name.endswith((".so", ".dll", ".dylib")))
    if natives != ["mgba_libretro"+suffix] or (root/"dolphin-emu").exists():
        raise ValueError("Shell stage must contain only mGBA")
    with installer.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"format":"anything-plays-v331-mgba-shell-only",
            "source_sha":sha,"target":target,"installer_filename":installer.name,
            "installer_sha256":digest,"identity":identity,"bundled_core_count":1,
            "full_native_candidate":False,"installed_gui_verified":False,
            "physical_hardware_certified":False,"public_release_approved":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check-flags",action="store_true")
    p.add_argument("--target",choices=SHELL_TARGETS)
    p.add_argument("--bundle",type=Path)
    p.add_argument("--installer",type=Path)
    p.add_argument("--source-sha")
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.check_flags:
        check_flags(os.environ)
        return
    if None in (a.target,a.bundle,a.installer,a.source_sha,a.output):
        p.error("All shell verification arguments required")
    result=verify_shell(a.target,a.bundle,a.installer,a.source_sha)
    a.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
