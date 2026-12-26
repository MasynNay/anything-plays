"""Windows installer checks for a fresh, disposable GitHub-hosted runner."""
from pathlib import Path
import os
import re
import stat
import subprocess
import time

from tools.stage_v32_full_linux import sha256
from tools.v32_real_windows_inno_upgrade import installation_arguments
from tools.v331_candidate_set import _digest

APP_ID = "{753B9C90-2D6A-43E4-90E4-49393B3AE025}"
KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall" + "\\" + APP_ID + "_is1"
EXE = "AnythingPlays.exe"
UNINSTALL = "unins000.exe"


def regular(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or linked(info):
        raise ValueError("Expected a regular, unlinked file")


def linked(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def manifest(root, *, installed=False):
    """Only Inno's own uninstall records may differ from the staging tree."""
    if linked(root.lstat()) or not root.is_dir():
        raise ValueError("Invalid installation root")
    files = {}
    for directory, folders, names in os.walk(root, onerror=_raise):
        for folder in folders:
            if linked((Path(directory) / folder).lstat()):
                raise ValueError("Linked directory in Windows package")
        for name in names:
            path = Path(directory) / name
            regular(path)
            key = path.relative_to(root).as_posix()
            if installed and re.fullmatch(r"unins000\.(exe|dat|msg)", key, re.I):
                continue
            files[key] = sha256(path)
    if EXE not in files:
        raise ValueError("Installed program missing")
    return files


def _raise(error):
    raise error


def compare(actual, expected):
    if actual != expected:
        missing = expected.keys() - actual.keys()
        extra = actual.keys() - expected.keys()
        changed = {k for k in actual.keys() & expected.keys() if actual[k] != expected[k]}
        raise ValueError(f"Installed files differ: missing={len(missing)}, "
                         f"unexpected={len(extra)}, changed={len(changed)}")


def registration():
    import winreg
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY, 0,
                             winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
    except FileNotFoundError:
        return None
    with key:
        return {field: winreg.QueryValueEx(key, field)[0] for field in
                ("DisplayVersion", "InstallLocation", "UninstallString")}


def check_registration(entry, app, version):
    if (not entry or entry["DisplayVersion"] != version
            or Path(entry["InstallLocation"]) != app
            or Path(entry["UninstallString"].strip('"')) != app / UNINSTALL):
        raise ValueError("Wrong current-user installation, version or uninstaller")
    regular(app / UNINSTALL)
    regular(app / "unins000.dat")


def install(setup, digest, app, log, version, *, previous=None):
    if previous is None:
        if registration() is not None or app.exists() or app.is_symlink():
            raise ValueError("Expected an unused install location and registration")
    else:
        check_registration(registration(), app, previous)
    if _digest(setup)[1] != digest:
        raise ValueError("Setup bytes changed before install")
    subprocess.run(installation_arguments(setup, app, log), check=True, timeout=480)
    check_registration(registration(), app, version)
    print("Verified current-user Inno registration for", version, flush=True)
    return sha256(app / UNINSTALL)


def uninstall(app, version, digest):
    check_registration(registration(), app, version)
    binary = app / UNINSTALL
    if sha256(binary) != digest:
        raise ValueError("Uninstaller changed since installation")
    subprocess.run([str(binary), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                   timeout=360, check=True)
    # Inno may delete its own executable from a separate process.
    for _ in range(40):
        if registration() is None and (not app.exists() or not any(app.iterdir())):
            print("Verified removal of files and current-user registration", flush=True)
            return
        time.sleep(0.25)
    raise ValueError("Inno left files or registration behind")
