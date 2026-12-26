"""Linux x64 stable-identity full-native extraction and isolated dpkg rollback.

No dpkg installation into the host, no user HOME, no real ROM or camera.
The original public package is read-only and pinned by SHA256. The candidate
has stable install identity but a deliberately non-public QA version/name.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from unittest.mock import patch

from anything_plays.v331_upgrade_smoke import THEME,VOLUME,DISABLED
from anything_plays.v32_sram_fixture import ROM_FOLDER,ROM_NAME,ROM_CANARY,OLD_SRAM,NEW_SRAM
from tools.v331_dpkg import DpkgRehearsal, dependency_snapshot
from tools.write_v31_identity import choose_channel
from tools.v331_full_inputs import BASELINES, verify_notices, verify_linkage
from tools.stage_v32_full_linux import full_inventory, no_links, sha256
from tools.verify_v31_rc import validate_staged_identity
from tools.probe_v30_installed_desktop_window import run

TARGET="linux-x64"
CHANNEL="v331_stable_candidate"
SHELL="anything-plays-31_3.3.1~upgradeshell1_amd64.deb"
FULL="anything-plays-31_3.3.1~upgradeqa1_amd64.deb"
STABLE_PATH=Path("opt/anything-plays-31")
SETTINGS=Path(".config/anything-plays-31")
UPGRADE_FLAGS=("v331_stable_settings_retained","v331_stable_profile_mappings_retained",
               "v331_stable_sram_roundtrip","v331_stable_identity_verified")


def require_ci():
    if choose_channel(os.environ)!=CHANNEL:
        raise ValueError("Disposable stable upgrade CI flag required")


def check_deb(package,version):
    for field,expected in (("Package","anything-plays-31"),("Version",version),("Architecture","amd64")):
        actual=subprocess.check_output(["dpkg-deb","-f",str(package),field],text=True,timeout=30).strip()
        if actual!=expected:
            raise ValueError("Stable Debian package identity mismatch: "+field)


def verify_baseline(path):
    path=Path(path)
    name,digest=BASELINES[TARGET]
    if path.name!=name or path.is_symlink() or not path.is_file() or sha256(path)!=digest:
        raise ValueError("Pinned public 3.3.0 baseline mismatch")
    check_deb(path,"3.3.0")
    return path.resolve()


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


def assemble_and_rehearse(baseline,shell,source_sha,output):
    require_ci()
    if not re.fullmatch("[0-9a-f]{40}",source_sha):
        raise ValueError("Exact source SHA required")
    baseline=verify_baseline(baseline)
    shell=Path(shell)
    output=Path(output)
    if (shell.name!=SHELL or not shell.is_file() or shell.is_symlink()
            or output.exists() or output.is_symlink()):
        raise ValueError("Invalid source shell or existing output")
    check_deb(shell,"3.3.1~upgradeshell1")
    if subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()!=source_sha:
        raise ValueError("Checkout source differs from requested SHA")
    output.mkdir(parents=True)
    shell_digest=sha256(shell)
    with tempfile.TemporaryDirectory(prefix="ap331-stable-upgrade-") as tmp:
        root=Path(tmp).resolve()
        original=root/"original"
        staged=root/"staged"
        subprocess.run(["dpkg-deb","-x",str(baseline),str(original)],check=True,timeout=180)
        subprocess.run(["dpkg-deb","-R",str(shell.resolve()),str(staged)],check=True,timeout=180)
        old=original/STABLE_PATH
        new=staged/STABLE_PATH
        validate_staged_identity(old,channel="v33_stable_candidate")
        validate_staged_identity(new,channel=CHANNEL)
        inventory=full_inventory(old/"cores")
        no_links(new/"cores")
        if sorted(p.name for p in (new/"cores").glob("*_libretro.so"))!=["mgba_libretro.so"]:
            raise ValueError("Expected isolated one-core stable source shell")
        shutil.rmtree(new/"cores")
        shutil.copytree(old/"cores",new/"cores")
        no_links(old/"licenses")
        no_links(new/"licenses")
        for f in (old/"licenses").iterdir():
            if f.is_file() and f.name not in {"PYTHON_DISTRIBUTIONS.json","THIRD_PARTY_NOTICES.md","THIRD_PARTY_COMPONENTS.md"}:
                shutil.copy2(f,new/"licenses"/f.name)
        verify_notices(old/"licenses",new/"licenses")
        if full_inventory(new/"cores")!=inventory:
            raise ValueError("Native inventory changed during assembly")
        control=staged/"DEBIAN/control"
        text=control.read_text("utf-8")
        if text.count("Version: 3.3.1~upgradeshell1\n")!=1:
            raise ValueError("Missing source-stage version")
        control.write_text(text.replace("Version: 3.3.1~upgradeshell1\n","Version: 3.3.1~upgradeqa1\n"),"utf-8")
        full=output/FULL
        subprocess.run(["dpkg-deb","--build","--root-owner-group",str(staged),str(full)],check=True,timeout=300)
        check_deb(full,"3.3.1~upgradeqa1")
        new_hash=sha256(full)
        # Extract into the same disposable application root each time.
        # This is not a dpkg package-manager or maintainer-script test.
        active=root/"active"
        home=root/"home"
        home.mkdir()
        seed(home)
        env={"HOME":str(home),"USERPROFILE":str(home),"XDG_CONFIG_HOME":str(home/".config"),
             "XDG_DATA_HOME":str(home/".local/share"),"XDG_STATE_HOME":str(home/".local/state"),
             "AP_V31_STREAM_SMOKE_CHECK":"0","AP_V33_GUI_SMOKE_CHECK":"0",
             "AP_V331_GUI_SMOKE_CHECK":"0","AP_V32_GUI_SMOKE_CHECK":"0",
             "AP_V21_DEVELOPER_EXTERNAL":"0","SDL_AUDIODRIVER":"dummy","SDL_VIDEODRIVER":"dummy"}
        def extract(package):
            if active.exists():
                shutil.rmtree(active)
            subprocess.run(["dpkg-deb","-x",str(package.resolve()),str(active)],check=True,timeout=180)
            return active/STABLE_PATH

        def launch(app,channel,phase,upgrade=False):
            validate_staged_identity(app,channel=channel)
            if full_inventory(app/"cores")!=inventory:
                raise ValueError("Installed core inventory changed")
            verify_notices(old/"licenses",app/"licenses")
            with patch.dict(os.environ,dict(env,AP_V331_STABLE_GUI_CHECK="1" if upgrade else "0")):
                result=run(TARGET,app/"AnythingPlays",root/(phase+".json"),timeout=110)
            if upgrade:
                verify_upgrade_report(result)
                verify_linkage(app/"cores",TARGET,output)
            return result
        launch(extract(baseline),"v33_stable_candidate","before")
        verify_data(home,OLD_SRAM)
        launch(extract(full),CHANNEL,"upgraded",True)
        verify_data(home,NEW_SRAM)
        launch(extract(baseline),"v33_stable_candidate","rolled-back")
        verify_data(home,NEW_SRAM)
        # A second, independent cycle. Do not remove or reset the dpkg root
        # between versions. Verify data before and after each real app startup.
        shutil.rmtree(active)
        home=root/"dpkg-home"
        home.mkdir()
        seed(home)
        env.update(HOME=str(home), USERPROFILE=str(home), XDG_CONFIG_HOME=str(home/".config"),
                   XDG_DATA_HOME=str(home/".local/share"), XDG_STATE_HOME=str(home/".local/state"))
        manager=DpkgRehearsal(root/"package-root", dependency_snapshot())
        app=manager.root/STABLE_PATH
        manager.install(baseline,original)
        verify_data(home,OLD_SRAM)
        launch(app,"v33_stable_candidate","dpkg-baseline")
        verify_data(home,OLD_SRAM)
        manager.install(full,staged)
        verify_data(home,OLD_SRAM)
        launch(app,CHANNEL,"dpkg-upgrade",True)
        verify_data(home,NEW_SRAM)
        # Distinguish a later write from simply restoring the upgrade snapshot.
        latest=bytes(b ^ 0x5a for b in NEW_SRAM)
        (home/ROM_FOLDER/ROM_NAME).with_suffix(".sav").write_bytes(latest)
        manager.install(baseline,original)
        verify_data(home,latest)
        launch(app,"v33_stable_candidate","dpkg-downgrade")
        verify_data(home,latest)
        manager.purge()
        verify_data(home,latest)
        if sha256(baseline)!=BASELINES[TARGET][1] or sha256(full)!=new_hash or sha256(shell)!=shell_digest:
            raise ValueError("Installer bytes changed during rehearsal")
        result={"format":"anything-plays-v331-linux-dpkg-upgrade-rehearsal",
                "target":TARGET,"source_sha":source_sha,"baseline_sha256":BASELINES[TARGET][1],
                "shell_sha256":shell_digest,"installer_sha256":new_hash,"installer":FULL,
                "native_core_count":11,"console_profile_count":18,
                "prior_frozen_app_started":True,"candidate_frozen_app_started":True,
                "rollback_frozen_app_started":True,"stable_settings_and_profiles_retained":True,
                "candidate_sram_read_write_restore_verified":True,"newest_sram_preserved_on_rollback":True,
                "old_app_sram_read_after_rollback_verified":False,
                "actual_package_manager_upgrade_verified":True,
                "dpkg_root":"disposable-unprivileged","configured_versions":manager.versions,
                "dpkg_payload_and_desktop_routes_verified":True,
                "dpkg_downgrade_and_purge_verified":True,
                "later_sram_preserved_after_purge":True,
                "host_installation_verified":False,"maintainer_scripts_tested":False,
                "real_user_migration_verified":False,
                "physical_hardware_certified":False,"redistribution_approved":False,
                "public_release_approved":False}
        (output/"UPGRADE-REHEARSAL-RECEIPT.json").write_text(json.dumps(result,indent=2)+"\n","utf-8")
        return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--shell",type=Path,required=True)
    p.add_argument("--source-sha",required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(assemble_and_rehearse(a.baseline,a.shell,a.source_sha,a.output),indent=2))

if __name__=="__main__":
    main()
