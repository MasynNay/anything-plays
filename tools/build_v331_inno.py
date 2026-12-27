"""Build a fresh Windows QA bundle. Only the rehearsal may compile a setup."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from anything_plays.build_identity import make_identity

ROOT = Path(__file__).resolve().parents[1]
CHANNEL = "v331_stable_candidate"
REQUIRED = {
    "AP_V331_INNO_QA": "1", "AP_V331_UPGRADE_QA": "1",
    "AP_V30_MINIMAL_CORE_BUILD": "1", "AP_RELEASE_BUILD": "0",
    "AP_V30_APPROVED_RELEASE": "0", "GITHUB_ACTIONS": "true",
    "GITHUB_EVENT_NAME": "pull_request", "GITHUB_REPOSITORY": "MasynNay/anything-plays",
    "RUNNER_OS": "Windows", "RUNNER_ARCH": "X64", "RUNNER_ENVIRONMENT": "github-hosted",
}


def check_environment(env):
    if (env.get("GITHUB_HEAD_REF") not in ("feature/v331-windows-inno-rollback",
                                           "feature/v331-backup-checks",
                                           "feature/v331-native-save-upgrade")
            or any(env.get(k) != v for k, v in REQUIRED.items())
            or any(k.startswith("AP_") and k not in REQUIRED for k in env)):
        raise ValueError("Exclusive private Windows QA environment required")


def require_runner(revision):
    check_environment(os.environ)
    if (sys.platform != "win32" or not re.fullmatch("[0-9a-f]{40}", revision)
            or Path.cwd().resolve() != ROOT
            or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                       text=True, timeout=20).strip() != revision):
        raise ValueError("Exact Windows upgrade QA checkout required")


def build():
    require_runner(os.environ.get("QA_SHA", ""))
    if sys.version_info[:2] != (3, 13) or sys.prefix == sys.base_prefix:
        raise ValueError("Expected the dedicated Python 3.13 build environment")
    bundle = ROOT / "dist/AnythingPlays"
    if bundle.exists() or bundle.is_symlink():
        raise ValueError("A fresh output directory is required")
    identity = make_identity(CHANNEL)
    if identity["version"] != "3.3.1" or identity["public_release_approved"] is not False:
        raise ValueError("Unexpected QA identity")
    marker = ROOT / "build/v31_build_identity.json"
    marker.parent.mkdir(exist_ok=True)
    with marker.open("x", encoding="utf-8") as stream:
        json.dump(identity, stream, indent=2)

    def python(*args):
        subprocess.run([sys.executable, *args], check=True, timeout=900, cwd=ROOT)

    python("tools/check_opencv_build.py")
    python("tools/render_v21_icon.py")
    python("fetch_mgba_core.py")
    python("-m", "PyInstaller", "--clean", "--onedir", "--windowed", "--name", "AnythingPlays",
           "--collect-all", "pygame", "--collect-all", "glcontext", "--collect-all", "cv2",
           "--collect-all", "PIL", "--icon", "build/v21-icon/anything_plays.ico",
           "--add-data", "build/v31_build_identity.json;assets",
           "--add-data", "assets/anything_plays.png;assets",
           "--add-data", "assets/anything_plays_v21.webp;assets", "app.py")
    (bundle/"cores").mkdir()
    for name in ("mgba_libretro.dll", "CORE_PROVENANCE.json"):
        shutil.copy2(ROOT/"cores"/name, bundle/"cores"/name)
    notices = bundle/"licenses"
    notices.mkdir()
    shutil.copy2(ROOT/"LICENSE", notices/"AnythingPlays-MIT.txt")
    for path in (ROOT/".github/CODE_OF_CONDUCT.md", ROOT/"docs/THIRD_PARTY_NOTICES.md",
                 ROOT/"docs/THIRD_PARTY_COMPONENTS.md", *(ROOT/"licenses").glob("*.txt")):
        shutil.copy2(path, notices/path.name)
    python("tools/collect_python_notices.py", str(notices))
    python("verify_bundle.py", "--check-native", "windows", str(bundle))


if __name__ == "__main__":
    build()
