"""Launch the actual full 3.3.1 QA installer in a disposable CI home."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

from anything_plays.v331_installed_smoke import FIXTURE_DIR, ROM_NAME, ROM_BYTES, OLD_SAVE
from tools.v331_candidate_set import TARGETS, FORMAT, VERSION, CHANNEL, NAMESPACE, _digest, _unique
from tools.verify_v31_rc import validate_staged_identity
from tools.assemble_v31_full_windows import unpack, source_app
from tools.assemble_v31_full_macos import mount
from tools.probe_v30_installed_desktop_window import run, validate_report

CANARIES={
    ".config/anything-plays-31/preferences.json":b'{"stable_canary":true}\n',
    ".config/anything-plays-31/system_profiles.json":b'{"stable_profiles_canary":true}\n',
    ".config/anything-plays-33-candidate/preferences.json":b'{"old_qa_canary":true}\n',
    FIXTURE_DIR+"/"+ROM_NAME:ROM_BYTES,
    FIXTURE_DIR+"/"+Path(ROM_NAME).with_suffix(".sav").name:OLD_SAVE,
}
PRIVATE=".config/"+NAMESPACE
TRUE_FIELDS=("v331_frozen_identity_verified","v331_input_disarmed",
             "v331_private_sram_roundtrip","v331_stable_sram_unchanged",
             "v331_control_playground_opened","stream_output_window_opened",
             "stream_settings_separate","stream_appearance_configured",
             "stream_camera_reference_rendered","stream_closed_cleanly")


def seed(home):
    home=Path(home)
    if home.is_symlink() or not home.is_dir() or any(home.iterdir()):
        raise ValueError("Disposable QA home must be new and empty")
    for rel,data in CANARIES.items():
        p=home/rel
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(data)


def validate_inputs(target,installer,receipt,source_sha):
    if target not in TARGETS or installer.name!=TARGETS[target] or receipt.name!="candidate-receipt.json":
        raise ValueError("Wrong full-native target or artifact")
    if receipt.is_symlink() or not receipt.is_file() or not 0<receipt.stat().st_size<=16384:
        raise ValueError("Missing candidate receipt")
    size,digest=_digest(installer)
    expected={"format":FORMAT,"schema_version":1,"target":target,
              "source_sha":source_sha,"version":VERSION,"channel":CHANNEL,
              "settings_namespace":NAMESPACE,"installer_filename":installer.name,
              "installer_sha256":digest,"installer_bytes":size,
              "native_core_count":11,"console_profile_count":18,
              "public_release_approved":False,"redistribution_approved":False,
              "physical_hardware_certified":False}
    row=json.loads(receipt.read_text("utf-8"),object_pairs_hook=_unique)
    import re
    if (not re.fullmatch("[0-9a-f]{40}",source_sha) or type(row) is not dict
            or row!=expected or any(type(row[k]) is not type(v) for k,v in expected.items())):
        raise ValueError("Full-native candidate evidence mismatch")
    return digest


def verify(home,report,target, *, namespace=NAMESPACE):
    home=Path(home)
    validate_report(report,target)
    if any(report.get(k) is not True for k in TRUE_FIELDS) or report.get("v331_native_console_routes")!=18:
        raise ValueError("Installed 3.3.1 runtime checks incomplete")
    private=home/".config"/namespace
    if not private.is_dir() or private.is_symlink():
        raise ValueError("Private preferences missing")
    for rel,data in CANARIES.items():
        p=home/rel
        if (p.is_symlink() or not p.is_file() or p.stat().st_nlink!=1
                or p.read_bytes()!=data):
            raise ValueError("Stable/old QA canary changed")
    return {"installed_gui_verified":True,"native_console_routes":18,
            "synthetic_stream_and_playground_verified":True,
            "private_sram_roundtrip_verified":True,"historical_canaries_unchanged":True,
            "physical_hardware_certified":False,"stable_upgrade_verified":False,
            "redistribution_approved":False,"public_release_approved":False}


def launch(target,installer,receipt,source_sha,output):
    installer,receipt,output=map(Path,(installer,receipt,output))
    digest=validate_inputs(target,installer,receipt,source_sha)
    if output.exists() or output.is_symlink():
        raise ValueError("Refusing existing installed-QA output")
    output.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="ap331-installed-") as temp:
        root=Path(temp)
        home=root/"home"
        home.mkdir()
        seed(home)
        extracted=root/"installed"
        if target=="linux-x64":
            subprocess.run(["dpkg-deb","-x",str(installer.resolve()),str(extracted)],check=True,timeout=180)
            app=extracted/"opt/anything-plays-331-candidate"
            binary=app/"AnythingPlays"
        elif target=="windows-x64":
            unpack(installer.resolve(),extracted)
            app=source_app(extracted,"AnythingPlays.exe")
            binary=app/"AnythingPlays.exe"
        else:
            with mount(installer.resolve(),root/"mounted"):
                source=root/"mounted/AnythingPlays331Candidate.app"
                if source.is_symlink() or not source.is_dir():
                    raise ValueError("Private Mac app missing")
                app=extracted/"AnythingPlays331Candidate.app"
                shutil.copytree(source,app,symlinks=True)
            subprocess.run(["codesign","--verify","--verbose=2",str(app)],check=True,timeout=90)
            binary=app/"Contents/MacOS/AnythingPlays"
        validate_staged_identity(app,channel=CHANNEL)
        env={"HOME":str(home),"USERPROFILE":str(home),
             "APPDATA":str(home/"AppData/Roaming"),
             "LOCALAPPDATA":str(home/"AppData/Local"),
             "XDG_CONFIG_HOME":str(home/".config"),
             "XDG_DATA_HOME":str(home/".local/share"),
             "XDG_STATE_HOME":str(home/".local/state"),
             "AP_V331_GUI_SMOKE_CHECK":"1","AP_V31_STREAM_SMOKE_CHECK":"1",
             "AP_V33_GUI_SMOKE_CHECK":"0","AP_V32_GUI_SMOKE_CHECK":"0",
             "AP_V21_DEVELOPER_EXTERNAL":"0","SDL_AUDIODRIVER":"dummy",
             "SDL_VIDEODRIVER":"dummy","PYGAME_HIDE_SUPPORT_PROMPT":"1"}
        with patch.dict(os.environ,env):
            original=run(target,binary,root/"frozen.json",timeout=110)
        from anything_plays.field_build import from_job
        if original.get("v331_field_build") != from_job(target,source_sha):
            raise ValueError("Installed marker mismatch")
        result=verify(home,original,target)
        if _digest(installer)[1]!=digest:
            raise ValueError("Installer changed during QA")
        result.update(target=target,source_sha=source_sha,installer_sha256=digest)
        (output/"INSTALLED-QA-RECEIPT.json").write_text(json.dumps(result,indent=2)+"\n","utf-8")
        return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target",required=True,choices=TARGETS)
    p.add_argument("--installer",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--source-sha",required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(launch(a.target,a.installer,a.receipt,a.source_sha,a.output),indent=2))

if __name__=="__main__":
    main()
