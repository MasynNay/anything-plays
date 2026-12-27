"""Private stable-identity macOS build, restricted to the hosted upgrade test."""
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import shutil
import subprocess
import sys

from anything_plays.build_identity import make_identity
from tools.verify_v31_rc import validate_staged_identity

APP = "AnythingPlays31.app"
RELEASE_ID = "com.anythingplays.release31"
OLD, NEW = "v33_stable_candidate", "v331_stable_candidate"
ROOT = Path(__file__).resolve().parents[1]
RES = Path("Contents/Resources")
BIN = Path("Contents/MacOS/AnythingPlays")
ARCH = {"macos-arm64": "arm64", "macos-x64": "x86_64"}


def require_ci(target, revision):
    expected = {"GITHUB_ACTIONS": "true", "RUNNER_OS": "macOS",
                "RUNNER_ENVIRONMENT": "github-hosted", "GITHUB_EVENT_NAME": "pull_request",
                "GITHUB_REPOSITORY": "MasynNay/anything-plays",
                "AP_V331_MAC_QA": "1", "AP_V331_UPGRADE_QA": "1",
                "AP_RELEASE_BUILD": "0", "AP_V30_APPROVED_RELEASE": "0"}
    if (os.environ.get("GITHUB_HEAD_REF") not in ("feature/v331-backup-checks",
                                                 "feature/v331-native-save-upgrade")
            or target not in ARCH or sys.platform != "darwin" or platform.machine() != ARCH[target]
            or any(os.environ.get(k) != v for k, v in expected.items())
            or any(k.startswith("AP_") and k not in expected for k in os.environ)
            or not re.fullmatch(r"[0-9a-f]{40}", revision) or Path.cwd().resolve() != ROOT
            or subprocess.check_output(["git", "rev-parse", "HEAD"], text=True,
                                       timeout=20).strip() != revision):
        raise ValueError("A native, hosted macOS upgrade checkout is required")


def build():
    require_ci(os.environ["TARGET"], os.environ["QA_SHA"])
    if sys.version_info[:2] != (3, 13) or sys.prefix == sys.base_prefix:
        raise ValueError("Build with the isolated Python 3.13 environment")
    identity = make_identity(NEW)
    if identity["public_release_approved"] is not False or identity["version"] != "3.3.1":
        raise ValueError("Expected non-release 3.3.1 identity")
    app = ROOT/"dist"/APP
    if app.exists() or app.is_symlink():
        raise ValueError("Build tree is not fresh")
    marker = ROOT/"build/v31_build_identity.json"
    marker.parent.mkdir(exist_ok=True)
    with marker.open("x", encoding="utf-8") as stream:
        json.dump(identity, stream)

    def python(*args):
        subprocess.run([sys.executable, *args], check=True, timeout=900)

    python("tools/check_opencv_build.py")
    python("tools/render_v21_icon.py")
    python("-m", "PyInstaller", "--clean", "--windowed", "--onedir", "--name", "AnythingPlays",
           "--collect-all", "pygame", "--collect-all", "glcontext",
           "--icon", "build/v21-icon/anything_plays.png",
           "--osx-bundle-identifier", RELEASE_ID,
           "--add-data", "build/v31_build_identity.json:assets",
           "--add-data", "assets/anything_plays.png:assets",
           "--add-data", "assets/anything_plays_v21.webp:assets", "app.py")
    (ROOT/"dist/AnythingPlays.app").rename(app)
    plist = app/"Contents/Info.plist"
    info = plistlib.loads(plist.read_bytes())
    info.update(CFBundleVersion="3.3.1", CFBundleShortVersionString="3.3.1",
                CFBundleDisplayName="Anything Plays 3.3.1",
                NSCameraUsageDescription="Anything Plays uses the camera to track moving objects for game controls.")
    plist.write_bytes(plistlib.dumps(info))
    notices = app/RES/"licenses"
    notices.mkdir()
    shutil.copy2(ROOT/"LICENSE", notices/"AnythingPlays-MIT.txt")
    for path in (ROOT/".github/CODE_OF_CONDUCT.md", ROOT/"docs/THIRD_PARTY_NOTICES.md",
                 ROOT/"docs/THIRD_PARTY_COMPONENTS.md", *(ROOT/"licenses").glob("*.txt")):
        shutil.copy2(path, notices/path.name)
    python("tools/collect_python_notices.py", str(notices))
    validate_staged_identity(app, channel=NEW)


def check_identity(app, channel):
    if app.name != APP or app.is_symlink() or channel not in (OLD, NEW):
        raise ValueError("Unexpected Mac bundle")
    validate_staged_identity(app, channel=channel)
    version = make_identity(channel)["version"]
    info = plistlib.loads((app/"Contents/Info.plist").read_bytes())
    if (info.get("CFBundleIdentifier") != RELEASE_ID
            or info.get("CFBundleExecutable") != "AnythingPlays"
            or info.get("CFBundleShortVersionString") != version
            or info.get("CFBundleVersion") != version
            or not info.get("NSCameraUsageDescription")
            or (app/BIN).is_symlink() or not (app/BIN).is_file() or not os.access(app/BIN, os.X_OK)):
        raise ValueError("Unexpected bundle version, identifier or executable")


def manifest(app):
    """Record relative framework links without traversing them."""
    result = {}
    root = app.resolve(strict=True)
    for path in app.rglob("*"):
        name = path.relative_to(app).as_posix()
        if path.is_symlink():
            target = os.readlink(path)
            if os.path.isabs(target) or not path.resolve().is_relative_to(root):
                raise ValueError("Framework link escapes application")
            result[name] = ("link", target)
        elif path.is_file():
            with path.open("rb") as stream:
                result[name] = ("file", hashlib.file_digest(stream, "sha256").hexdigest())
        elif not path.is_dir():
            raise ValueError("Unexpected special file in application")
    if BIN.as_posix() not in result:
        raise ValueError("Missing application binary")
    return result


if __name__ == "__main__":
    build()
