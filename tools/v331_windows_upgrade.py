"""Exact-source Inno upgrade, newer progress and clean reinstall rollback on hosted CI."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

from anything_plays.v32_sram_fixture import ROM_FOLDER, ROM_NAME, OLD_SRAM, NEW_SRAM
from tools import v331_inno as inno
from tools.probe_v30_installed_desktop_window import run
from tools.v331_candidate_set import _digest
from tools.v331_full_inputs import BASELINES, verify_linkage, verify_notices
from tools.v331_upgrade_data import seed, verify_data, verify_upgrade_report
from tools.verify_v31_rc import validate_staged_identity
from tools.write_v31_identity import choose_channel

TARGET = "windows-x64"
OLD = "v33_stable_candidate"
NEW = "v331_stable_candidate"
SETUP = "AnythingPlaysSetup-3.3.1-PRIVATE-UPGRADE-QA.exe"
ROOT = Path(__file__).resolve().parents[1]


def require_runner(revision):
    if (sys.platform != "win32" or os.environ.get("RUNNER_OS") != "Windows"
            or os.environ.get("AP_V331_INNO_QA") != "1" or choose_channel(os.environ) != NEW
            or not re.fullmatch("[0-9a-f]{40}", revision)
            or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                       text=True, timeout=20).strip() != revision):
        raise ValueError("Exact Windows upgrade QA checkout required")


def launch(app, home, label, channel):
    validate_staged_identity(app, channel=channel)
    env = dict(HOME=str(home), USERPROFILE=str(home), APPDATA=str(home/"AppData/Roaming"),
               LOCALAPPDATA=str(home/"AppData/Local"), XDG_CONFIG_HOME=str(home/".config"),
               XDG_STATE_HOME=str(home/".local/state"), XDG_DATA_HOME=str(home/".local/share"),
               SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy", AP_V21_DEVELOPER_EXTERNAL="0",
               AP_V31_STREAM_SMOKE_CHECK="0", AP_V32_GUI_SMOKE_CHECK="0",
               AP_V33_GUI_SMOKE_CHECK="0", AP_V331_GUI_SMOKE_CHECK="0",
               AP_V331_STABLE_GUI_CHECK="1" if channel == NEW else "0")
    with patch.dict(os.environ, env):
        report = run(TARGET, app/inno.EXE, home.parent/(label+".json"), timeout=110)
    if channel == NEW:
        verify_upgrade_report(report)


def assemble(original, shell, setup):
    from tools.assemble_v31_full_windows import iscc
    validate_staged_identity(shell, channel=NEW)
    inno.manifest(shell)
    if sorted(p.name for p in (shell/"cores").glob("*.dll")) != ["mgba_libretro.dll"]:
        raise ValueError("Expected a fresh mGBA-only build")
    if setup.exists() or setup.is_symlink():
        raise ValueError("Refuse to reuse an installer")
    # Close native library handles before invoking Inno against the same directory.
    subprocess.run([sys.executable, "-c",
                    "from tools.stage_v331_full_windows import full_inventory; "
                    "from pathlib import Path; import sys; full_inventory(Path(sys.argv[1]))",
                    str(original/"cores")], check=True, timeout=120, cwd=ROOT)
    shutil.rmtree(shell/"cores")
    shutil.copytree(original/"cores", shell/"cores")
    for item in (original/"licenses").iterdir():
        if item.is_file() and item.name not in {
                "PYTHON_DISTRIBUTIONS.json", "THIRD_PARTY_NOTICES.md", "THIRD_PARTY_COMPONENTS.md"}:
            shutil.copy2(item, shell/"licenses"/item.name)
    verify_notices(original/"licenses", shell/"licenses")
    setup.parent.mkdir(exist_ok=True)
    subprocess.run([iscc(), "/DV33StableQABuild=1", "/DAppVersion=3.3.1",
                    str(ROOT/"packaging/installer.iss")], check=True, timeout=600, cwd=ROOT)
    return _digest(setup)[1]


def rehearse(root, baseline, digest, shell, setup, evidence):
    home = root/"Test Profile"
    home.mkdir()
    seed(home)
    app = root/"Anything Plays 3.1"
    inno.install(baseline, digest, app, root/"initial.log", "3.3.0")
    original = inno.manifest(app, installed=True)
    verify_data(home, OLD_SRAM)
    launch(app, home, "baseline", OLD)
    verify_data(home, OLD_SRAM)
    inno.compare(inno.manifest(app, installed=True), original)

    candidate_digest = assemble(app, shell, setup)
    candidate = inno.manifest(shell)
    if original[inno.EXE] == candidate[inno.EXE]:
        raise ValueError("Application was not rebuilt")
    original_cores = {k: v for k, v in original.items() if k.startswith("cores/")}
    inno.compare({k: v for k, v in candidate.items() if k.startswith("cores/")}, original_cores)
    remove_digest = inno.install(setup, candidate_digest, app, root/"upgrade.log",
                                 "3.3.1", previous="3.3.0")
    inno.compare(inno.manifest(app, installed=True), candidate)
    verify_data(home, OLD_SRAM)
    verify_linkage(app/"cores", TARGET, evidence)
    launch(app, home, "candidate", NEW)
    verify_data(home, NEW_SRAM)

    # A unique third value catches accidental restoration of either earlier snapshot.
    latest = bytes(b ^ 0x5a for b in NEW_SRAM)
    (home/ROM_FOLDER/ROM_NAME).with_suffix(".sav").write_bytes(latest)
    inno.uninstall(app, "3.3.1", remove_digest)
    verify_data(home, latest)
    # Some uninstaller versions leave the empty destination directory.
    if app.exists():
        app.rmdir()
    remove_digest = inno.install(baseline, digest, app, root/"rollback.log", "3.3.0")
    inno.compare(inno.manifest(app, installed=True), original)
    verify_data(home, latest)
    launch(app, home, "rollback", OLD)
    verify_data(home, latest)
    inno.uninstall(app, "3.3.0", remove_digest)
    verify_data(home, latest)
    if _digest(baseline)[1] != digest or _digest(setup)[1] != candidate_digest:
        raise ValueError("Changed installer after rehearsal")
    return {
        "baseline_sha256": digest, "candidate_sha256": candidate_digest,
        "baseline_files": len(original), "candidate_files": len(candidate),
        "installed_versions": ["3.3.0", "3.3.1", "3.3.0"],
        "rollback_method": "uninstall-and-reinstall",
        "same_directory_upgrade": True, "registration_verified": True,
        "complete_payload_matched": True, "frozen_startups": 3,
        "native_core_count": 11, "console_routes": 18, "candidate_sram_roundtrip": True,
        "latest_progress_preserved": True, "final_uninstall_verified": True,
        "in_place_downgrade_tested": False, "old_emulator_read_verified": False,
        "real_user_migration_verified": False, "physical_hardware_certified": False,
        "redistribution_approved": False, "public_release_approved": False,
    }


def main():
    revision = os.environ.get("QA_SHA", "")
    require_runner(revision)
    name, digest = BASELINES[TARGET]
    temp = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    evidence = ROOT/"windows-evidence"
    evidence.mkdir()
    with tempfile.TemporaryDirectory(prefix="ap331-", dir=temp) as directory:
        result = rehearse(Path(directory), ROOT/"baseline"/name, digest, ROOT/"dist/AnythingPlays",
                          ROOT/"release"/SETUP, evidence)
    result.update(format="ap-331-inno-upgrade-v1", target=TARGET, source_sha=revision)
    data = json.dumps(result, indent=2, sort_keys=True)
    (evidence/"inno.json").write_text(data+"\n", encoding="utf-8")
    print(data)


if __name__ == "__main__":
    main()
