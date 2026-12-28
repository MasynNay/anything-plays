"""Build independent Preview 3 installers using the camera-only 3.1.0 runtime."""
import hashlib
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

from anything_plays import field_build
from anything_plays.build_identity import make_identity
from tools.assemble_v31_full_macos import create_disk_image, mount
from tools.assemble_v31_full_windows import iscc, source_app, unpack
from tools.probe_v30_installed_desktop_window import run
from tools.run_v331_installed_smoke import seed, verify
from tools.v331_full_inputs import BASELINES, sha256
from tools.preview331_inputs import CLEAN
from tools.v331_source_access import installed
from tools.v33_full_native_link import audit, core_files
from tools.verify_v31_rc import validate_staged_identity

CHANNEL = "v331_preview"
IDENTITY = make_identity(CHANNEL)
PACKAGE = IDENTITY["settings_namespace"]
TITLE = "Anything Plays 3.3.1 Preview 3"
MAC = "AnythingPlays331Preview.app"
NAMES = {
    "linux-x64": PACKAGE + "_3.3.1~preview3_amd64.deb",
    "windows-x64": "AnythingPlaysSetup-3.3.1-preview.3.exe",
    "macos-x64": "AnythingPlays-3.3.1-preview.3-macos-x64.dmg",
    "macos-arm64": "AnythingPlays-3.3.1-preview.3-macos-arm64.dmg",
}


def command(*args):
    subprocess.run(args, check=True, timeout=900)


def binary(app):
    if sys.platform == "darwin":
        return app / "Contents/MacOS/AnythingPlays"
    return app / ("AnythingPlays.exe" if sys.platform == "win32" else "AnythingPlays")


def resources(app):
    return app / "Contents/Resources" if sys.platform == "darwin" else app


def freeze():
    command(sys.executable, "tools/render_v21_icon.py")
    options = ["--collect-all", "pygame", "--collect-all", "glcontext"]
    if sys.platform != "darwin":
        options += ["--collect-all", "cv2", "--collect-all", "PIL"]
    if sys.platform == "win32":
        options += ["--icon", "build/v21-icon/anything_plays.ico"]
    command(sys.executable, "-m", "PyInstaller", "--clean", "--onedir", "--windowed",
            "--name", "AnythingPlays", *options, "app.py")
    return binary(Path("dist/AnythingPlays.app" if sys.platform == "darwin" else "dist/AnythingPlays"))


def extract(installer, dest, preview):
    if sys.platform == "darwin":
        name = MAC if preview else "AnythingPlays31.app"
        with mount(installer, dest / "volume"):
            shutil.copytree(dest / "volume" / name, dest / name, symlinks=True)
        app = dest / name
        command("codesign", "--verify", "--verbose=2", app)
        return app
    if sys.platform == "win32":
        unpack(installer, dest)
        return source_app(dest, "AnythingPlays.exe")
    command("dpkg-deb", "-x", installer, dest)
    return dest / "opt" / (PACKAGE if preview else "anything-plays-31")


def inventory(app, channel):
    """Everything except app executable, identity, outer signature and installer metadata."""
    marker = validate_staged_identity(app, channel=channel)
    exclude = {marker, binary(app).relative_to(app).as_posix(),
               (resources(app) / field_build.MARKER).relative_to(app).as_posix()}
    if sys.platform == "darwin":
        exclude.update({"Contents/Info.plist", "Contents/_CodeSignature/CodeResources"})
    if sys.platform == "win32":
        exclude.update({"unins000.dat", "unins000.exe", "unins000.msg"})
    records = {}
    for path in sorted(app.rglob("*")):
        key = path.relative_to(app).as_posix()
        if key in exclude:
            continue
        if path.is_symlink():
            if not path.resolve(strict=True).is_relative_to(app.resolve()):
                raise ValueError("External link in frozen app")
            records[key] = "link:" + os.readlink(path)
        elif path.is_file():
            records[key] = sha256(path)
    if len(records) < 100:
        raise ValueError("Unexpected runtime inventory")
    return records


def deb(app, installer):
    pkg = app.parents[1]
    def add(name, content):
        path = pkg / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path
    add("DEBIAN/control", f"""Package: {PACKAGE}
Version: 3.3.1~preview3
Architecture: amd64
Section: games
Priority: optional
Maintainer: Anything Plays <118954480+MasynNay@users.noreply.github.com>
Depends: libc6, libgl1, libegl1, libglib2.0-0, libportaudio2
Description: {TITLE}
 Camera-controlled gaming studio with separate preview settings and saves.
""")
    add("usr/bin/" + PACKAGE, f'#!/bin/sh\nexec /opt/{PACKAGE}/AnythingPlays "$@"\n').chmod(0o755)
    add(f"usr/share/applications/{PACKAGE}.desktop", f"""[Desktop Entry]
Type=Application
Name={TITLE}
Exec={PACKAGE}
Icon={PACKAGE}
Terminal=false
Categories=Game;Emulator;
""")
    icons = pkg / "usr/share/icons/hicolor/256x256/apps"
    icons.mkdir(parents=True)
    shutil.copy2("build/v21-icon/anything_plays_small.png", icons / (PACKAGE + ".png"))
    command("dpkg-deb", "-Zxz", "-z3", "--root-owner-group", "--build", pkg, installer)
    for field, expected in [("Package", PACKAGE), ("Version", "3.3.1~preview3")]:
        if subprocess.check_output(["dpkg-deb", "-f", installer, field], text=True).strip() != expected:
            raise ValueError("Wrong preview package")


def assemble(old, root, exe, build, installer):
    if sys.platform == "darwin":
        app = root / MAC
    elif sys.platform == "win32":
        app = Path("stage")
    else:
        app = root / "deb/opt" / PACKAGE
    shutil.copytree(old, app, symlinks=True, ignore=shutil.ignore_patterns("unins000.*"))
    marker = app / validate_staged_identity(app, channel="final_candidate")
    marker.unlink()
    marker.write_text(json.dumps(IDENTITY), encoding="utf-8")
    with (resources(app) / field_build.MARKER).open("x", encoding="utf-8") as file:
        json.dump(build, file, sort_keys=True)
    binary(app).unlink()
    shutil.copy2(exe, binary(app))
    if sys.platform == "darwin":
        plist = app / "Contents/Info.plist"
        info = plistlib.loads(plist.read_bytes())
        info.update(CFBundleName=TITLE, CFBundleDisplayName=TITLE,
                    CFBundleIdentifier="com.anythingplays.preview331",
                    CFBundleShortVersionString="3.3.1", CFBundleVersion="3.3.1.3")
        plist.unlink()
        plist.write_bytes(plistlib.dumps(info))
        command("codesign", "--force", "--sign", "-", app)
        create_disk_image(app, installer, volume_name=TITLE)
    elif sys.platform == "win32":
        command(iscc(), "packaging/preview331.iss")
    else:
        deb(app, installer)
    return sha256(binary(app))


def smoke(root, app, target, build):
    home = root / "home"
    home.mkdir()
    seed(home)
    prior = home / ".config/anything-plays-331-candidate/preferences.json"
    prior.parent.mkdir()
    prior.write_bytes(b'{"qa":true}')
    env = dict(HOME=str(home), USERPROFILE=str(home), APPDATA=str(home / "AppData/Roaming"),
               LOCALAPPDATA=str(home / "AppData/Local"), XDG_CONFIG_HOME=str(home / ".config"),
               XDG_DATA_HOME=str(home / ".local/share"), XDG_STATE_HOME=str(home / ".local/state"),
               AP_V331_GUI_SMOKE_CHECK="1", AP_V31_STREAM_SMOKE_CHECK="1",
               AP_V21_DEVELOPER_EXTERNAL="0", SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy",
               PYGAME_HIDE_SUPPORT_PROMPT="1")
    with patch.dict(os.environ, env):
        report = run(target, binary(app), root / "frozen.json", timeout=110)
    if report.get("v331_field_build") != build or prior.read_bytes() != b'{"qa":true}':
        raise ValueError("Preview build or isolation mismatch")
    return verify(home, report, target, namespace=PACKAGE)


def main(target):
    source = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if os.environ["QA_SHA"] != source:
        raise ValueError("Wrong revision")
    build = field_build.from_job(target, source, IDENTITY["version"])
    name, digest = CLEAN[target]
    baseline = Path(name).resolve()
    stable_name, stable_digest = BASELINES[target]
    stable = Path(stable_name).resolve()
    if sha256(baseline) != digest or sha256(stable) != stable_digest:
        raise ValueError("Unrecognized camera or stable baseline")
    out = Path("out").resolve()
    out.mkdir()
    installer = out / NAMES[target]
    exe = freeze()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        def emulator_files(bundle):
            return {p.name: sha256(p) for p in core_files(resources(bundle) / "cores", target)}

        stable_app = extract(stable, root / "stable", False)
        validate_staged_identity(stable_app, channel="v33_stable_candidate")
        latest = emulator_files(stable_app)
        old = extract(baseline, root / "old", False)
        original = inventory(old, "final_candidate")
        if emulator_files(old) != latest:
            raise ValueError("Camera baseline does not preserve the 3.3.0 core libraries")
        forbidden = ("libavcodec", "libavformat", "libavutil", "libswscale", "libswresample",
                     "opencv_videoio_ffmpeg", "libx264", "libx265")
        if any(Path(entry).name.lower().startswith(forbidden) for entry in original):
            raise ValueError("Unexpected video codec libraries")
        executable = assemble(old, root, exe, build, installer)
        before = sha256(installer)
        app = extract(installer, root / "installed", True)
        current = inventory(app, CHANNEL)
        if current != original:
            delta = [k for k in current.keys() | original.keys() if current.get(k) != original.get(k)]
            raise ValueError(f"Runtime changes in {len(delta)} entries: {sorted(delta)[:8]}")
        if emulator_files(app) != latest:
            raise ValueError("Preview core mismatch")
        if sha256(binary(app)) != executable:
            raise ValueError("Packaged executable mismatch")
        cores = resources(app) / "cores"
        check = installed(cores, target)
        if check != installed(resources(old) / "cores", target):
            raise ValueError("Runtime or notice changes")
        if not audit(cores, target)["all_core_abi_symbols_loadable"]:
            raise ValueError("Native linkage failure")
        tests = smoke(root, app, target, build)
        if sha256(installer) != before:
            raise ValueError("Installer changed during QA")
        fingerprint = hashlib.sha256(json.dumps(original, sort_keys=True).encode()).hexdigest()
        receipt = dict(build=build, installer=installer.name, sha256=before, size=installer.stat().st_size,
                       baseline_sha256=stable_digest, camera_runtime_sha256=digest,
                       ffmpeg_disabled=True, stable_core_hashes=latest,
                       unchanged_entries=len(original), inventory_sha256=fingerprint,
                       native_cores=11, python_notices=len(check["notices"]), packages=check["packages"],
                       checks=tests, isolated_backup_verified=True, channel=CHANNEL)
        data = json.dumps(receipt, sort_keys=True, indent=2)
        (out / "preview.json").write_text(data + "\n", encoding="utf-8")
        print(data)


if __name__ == "__main__":
    main(sys.argv[1])
