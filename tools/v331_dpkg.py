"""Exercise real dpkg transitions without touching the host's package database."""
import hashlib
import io
import os
from pathlib import Path
import re
import stat
import subprocess
import tarfile

PACKAGE = "anything-plays-31"
PROGRAM = Path("opt", PACKAGE, "AnythingPlays")
LAUNCHER = Path("usr/bin", PACKAGE)
DESKTOP = Path("usr/share/applications", PACKAGE + ".desktop")
ICON = Path("usr/share/icons/hicolor/256x256/apps", PACKAGE + ".png")
VERSIONS = ("3.3.0", "3.3.1~upgradeqa1", "3.3.0")
DEPENDENCIES = {"libc6", "libgl1", "libegl1", "libglib2.0-0", "libglib2.0-0t64", "libportaudio2"}


def dependency_snapshot():
    """Preserve actual Ubuntu package versions and Provides (including t64)."""
    records = Path("/var/lib/dpkg/status").read_bytes().split(b"\n\n")
    result = []
    for record in records:
        name = re.search(rb"^Package: (\S+)$", record, re.M)
        if (name and name[1].decode("ascii") in DEPENDENCIES
                and b"Status: install ok installed" in record.splitlines()
                and b"Architecture: amd64" in record.splitlines()):
            result.append(record)
    if not result:
        raise ValueError("Runner dependency inventory unavailable")
    return b"\n\n".join(result) + b"\n\n"


def payload(root):
    """Compare every packaged file, mode and link, including obsolete files."""
    files = {}
    for folder in ("opt", "usr"):
        for path in (root / folder).rglob("*"):
            key = path.relative_to(root)
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode):
                target = os.readlink(path)
                if os.path.isabs(target) or not path.resolve(strict=True).is_relative_to(root):
                    raise ValueError("Uncontained package link")
                files[key] = ("link", target)
            elif stat.S_ISREG(mode):
                with path.open("rb") as f:
                    files[key] = (stat.S_IMODE(mode), hashlib.file_digest(f, "sha256").hexdigest())
            elif not stat.S_ISDIR(mode):
                raise ValueError("Unexpected package file type")
    return files


def check_control(package):
    raw = subprocess.check_output(["dpkg-deb", "--ctrl-tarfile", package], timeout=30)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
        entries = [member for member in archive if member.name not in (".", "./")]
        if len(entries) != 1 or entries[0].name not in ("control", "./control") or not entries[0].isfile():
            raise ValueError("Only script-free Anything Plays packages are supported")


class DpkgRehearsal:
    """One fresh non-root database, in-order install, upgrade, downgrade, purge."""

    def __init__(self, root, status):
        if os.geteuid() == 0 or not root.is_absolute() or root.resolve() != root:
            raise ValueError("Require an unprivileged, disposable package root")
        root.mkdir(mode=0o700)
        self.root = root
        self.db = root / "var/lib/dpkg"
        self.db.mkdir(parents=True)
        (self.db / "status").write_bytes(status)
        self.env = {"HOME": str(root), "LC_ALL": "C", "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"}
        self.versions = []

    def _dpkg(self, *args):
        subprocess.run(["dpkg", f"--root={self.root}", f"--admindir={self.db}",
                        f"--log={self.root}/dpkg.log", "--force-not-root", "--no-triggers", *args],
                       env=self.env, check=True, timeout=300, stdin=subprocess.DEVNULL)

    def _query(self, *args):
        return subprocess.check_output(["dpkg-query", f"--admindir={self.db}", *args],
                                       env=self.env, timeout=30, text=True).splitlines()

    def install(self, package, reference):
        if len(self.versions) >= len(VERSIONS):
            raise ValueError("Unexpected extra installation")
        version = VERSIONS[len(self.versions)]
        check_control(package)
        for field, value in (("Package", PACKAGE), ("Version", version), ("Architecture", "amd64")):
            actual = subprocess.check_output(["dpkg-deb", "-f", package, field],
                                             text=True, timeout=30).strip()
            if actual != value:
                raise ValueError("Wrong package transition")
        expected = payload(reference)
        self._dpkg("--install", package.resolve())
        if self._query("-W", "-f=${Status} ${Architecture} ${Version}", PACKAGE) != [
                "install ok installed amd64 " + version]:
            raise ValueError("Package has not reached the expected configured state")
        owned = set(self._query("-L", PACKAGE))
        if payload(self.root) != expected:
            raise ValueError("Installed payload differs from clean package")
        for key in (PROGRAM, LAUNCHER, DESKTOP, ICON):
            if "/" + str(key) not in owned or key not in expected or (self.root / key).is_symlink():
                raise ValueError("Missing or redirected installed desktop component")
        if not all(os.access(self.root / key, os.X_OK) for key in (PROGRAM, LAUNCHER)):
            raise ValueError("Missing executable permission")
        if ("Exec=" + PACKAGE not in (self.root / DESKTOP).read_text().splitlines()
                or "/" + str(PROGRAM) not in (self.root / LAUNCHER).read_text()):
            raise ValueError("Broken desktop launcher route")
        self.versions.append(version)
        print(f"Verified configured package {PACKAGE} {version} ({len(expected)} files)", flush=True)

    def purge(self):
        if tuple(self.versions) != VERSIONS:
            raise ValueError("Incomplete package sequence")
        self._dpkg("--purge", PACKAGE)
        if payload(self.root) or PACKAGE in self._query("-W", "-f=${Package}\\n"):
            raise ValueError("Package residue after purge")
