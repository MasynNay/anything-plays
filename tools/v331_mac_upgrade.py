"""Actual read-only disk image installs and reversible swaps in a disposable home."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

from anything_plays.v32_sram_fixture import ROM_FOLDER, ROM_NAME, OLD_SRAM, NEW_SRAM
from tools.probe_v30_installed_desktop_window import run
from tools.v331_candidate_set import _digest
from tools.v331_full_inputs import BASELINES, verify_linkage, verify_notices
from tools.v331_mac_bundle import APP, ARCH, BIN, NEW, OLD, RES, ROOT, check_identity, manifest, require_ci
from tools.v331_native_save import NativeSaves
from tools.v331_upgrade_data import seed, verify_data, verify_upgrade_report


def verify(bundle, channel, target, expected=None):
    check_identity(bundle, channel)
    subprocess.run(["lipo", bundle/BIN, "-verify_arch", ARCH[target]], check=True, timeout=30)
    subprocess.run(["codesign", "--verify", "--verbose=2", bundle], check=True, timeout=90)
    actual = manifest(bundle)
    if expected is not None and expected != actual:
        raise ValueError("Mac application contents changed")
    return actual


def exchange(active, incoming, retained):
    """Keep the previous bundle intact if the second rename fails."""
    if (not active.is_dir() or active.is_symlink() or not incoming.is_dir()
            or incoming.is_symlink() or retained.exists() or retained.is_symlink()
            or len({active, incoming, retained}) != 3):
        raise ValueError("Unexpected bundle swap location")
    active.rename(retained)
    try:
        incoming.rename(active)
    except OSError:
        retained.rename(active)
        raise


def launch(target, app, home, phase, channel, expected):
    verify(app, channel, target, expected)
    env = dict(HOME=str(home), USERPROFILE=str(home), XDG_CONFIG_HOME=str(home/".config"),
               XDG_DATA_HOME=str(home/".local/share"), XDG_STATE_HOME=str(home/".local/state"),
               AP_V331_STABLE_GUI_CHECK="1" if channel == NEW else "0",
               AP_V31_STREAM_SMOKE_CHECK="0", AP_V33_GUI_SMOKE_CHECK="0",
               AP_V331_GUI_SMOKE_CHECK="0", AP_V32_GUI_SMOKE_CHECK="0",
               AP_V21_DEVELOPER_EXTERNAL="0", SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy")
    with patch.dict(os.environ, env):
        result = run(target, app/BIN, home.parent/(phase+".json"), timeout=110)
    if channel == NEW:
        verify_upgrade_report(result)
    verify(app, channel, target, expected)
    print("Verified frozen startup and unchanged bundle:", phase, flush=True)


def rehearse(root, target, revision, output):
    from tools.assemble_v31_full_macos import create_disk_image, mount
    from tools.stage_v331_full_macos import full_inventory, OMIT_OLD_RUNTIME_NOTICES
    from tools.stage_v32_full_linux import no_links

    name, pinned = BASELINES[target]
    baseline = ROOT/"baseline"/name
    if _digest(baseline)[1] != pinned:
        raise ValueError("Wrong baseline disk image")
    home = root/"Test Profile"
    home.mkdir()
    seed(home)
    active = root/"Applications"/APP
    retained = root/"Previous"/APP
    incoming = root/"Incoming"/APP
    for path in (active, retained, incoming):
        path.parent.mkdir()
    with mount(baseline, root/"stable") as volume:
        original = verify(volume/APP, OLD, target)
        shutil.copytree(volume/APP, active, symlinks=True)
    launch(target, active, home, "initial", OLD, original)
    saves = NativeSaves(root, target)
    saves.check(active/RES/"cores", "baseline")
    verify_data(home, OLD_SRAM)

    candidate = ROOT/"dist"/APP
    check_identity(candidate, NEW)
    inventory = full_inventory(active/RES/"cores")
    shutil.copytree(active/RES/"cores", candidate/RES/"cores")
    notices = candidate/RES/"licenses"
    no_links(notices)
    no_links(active/RES/"licenses")
    for item in (active/RES/"licenses").iterdir():
        if item.is_file() and item.name not in OMIT_OLD_RUNTIME_NOTICES:
            shutil.copy2(item, notices/item.name)
    verify_notices(active/RES/"licenses", notices)
    subprocess.run(["codesign", "--force", "--sign", "-", candidate], check=True, timeout=180)
    built = verify(candidate, NEW, target)
    if built[BIN.as_posix()] == original[BIN.as_posix()]:
        raise ValueError("Expected a new executable")
    image = root/f"AnythingPlays-3.3.1-{target}-PRIVATE-UPGRADE-QA.dmg"
    create_disk_image(candidate, image, volume_name="Anything Plays 3.3.1 Private Upgrade")
    digest = _digest(image)[1]
    with mount(image, root/"upgrade") as volume:
        verify(volume/APP, NEW, target, built)
        shutil.copytree(volume/APP, incoming, symlinks=True)
    verify(incoming, NEW, target, built)
    if full_inventory(incoming/RES/"cores") != inventory:
        raise ValueError("Mac core inventory changed")
    verify_notices(active/RES/"licenses", incoming/RES/"licenses")
    verify_linkage(incoming/RES/"cores", target, output)
    exchange(active, incoming, retained)
    verify_data(home, OLD_SRAM)
    launch(target, active, home, "upgraded", NEW, built)
    saves.check(active/RES/"cores", "upgrade")
    verify_data(home, NEW_SRAM)
    latest = bytes(b ^ 0x5a for b in NEW_SRAM)
    (home/ROM_FOLDER/ROM_NAME).with_suffix(".sav").write_bytes(latest)
    verify(retained, OLD, target, original)
    exchange(active, retained, incoming)
    verify_data(home, latest)
    launch(target, active, home, "rolled-back", OLD, original)
    saves.check(active/RES/"cores", "rollback")
    saves.check(active/RES/"cores", "restart")
    saves.finish(output, digest)
    verify_data(home, latest)
    if _digest(baseline)[1] != pinned or _digest(image)[1] != digest:
        raise ValueError("Disk image changed during rehearsal")
    return dict(format="ap-mac-upgrade-v1", target=target, source_sha=revision,
                baseline_sha256=pinned, candidate_sha256=digest,
                baseline_entries=len(original), candidate_entries=len(built),
                versions=["3.3.0", "3.3.1", "3.3.0"], launches=3,
                retained_bundle_verified=True, signature_checked=True, native_cores=11,
                console_routes=18, candidate_sram_roundtrip=True, latest_progress_preserved=True,
                old_emulator_read_verified=False, notarized=False, physical_hardware_certified=False,
                real_user_migration_verified=False, public_release_approved=False,
                redistribution_approved=False)


def main():
    target, revision = os.environ["TARGET"], os.environ["QA_SHA"]
    require_ci(target, revision)
    output = ROOT/"mac-evidence"
    output.mkdir()
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as temp:
        report = rehearse(Path(temp).resolve(), target, revision, output)
        data = json.dumps(report, indent=2)
        (output/"upgrade.json").write_text(data + "\n", "utf-8")
        print(data)


if __name__ == "__main__":
    main()
