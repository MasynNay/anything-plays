"""Preflight the next private 3.3.1 full-native candidate set.

This verifies declared receipt schema, exact source identity and artifact
bytes only. It does not build/install software, authenticate the origin
of a receipt, verify hardware or authorize redistribution/publication.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat

VERSION = "3.3.1-qa"
CHANNEL = "v331_candidate"
NAMESPACE = "anything-plays-331-candidate"
FORMAT = "anything-plays-v331-private-installer-receipt"
TARGETS = {
    "linux-x64": "anything-plays-331-candidate_3.3.1~qa1_amd64.deb",
    "windows-x64": "AnythingPlaysSetup-3.3.1-qa1.exe",
    "macos-arm64": "AnythingPlays-3.3.1-qa1-macos-arm64.dmg",
    "macos-x64": "AnythingPlays-3.3.1-qa1-macos-x64.dmg",
}
RECEIPT = "candidate-receipt.json"
MAX_RECEIPT_BYTES = 16384
MAX_INSTALLER_BYTES = 4 * 1024**3
_SHA = re.compile(r"[0-9a-f]{40}\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
_FLAGS = (
    "public_release_approved", "redistribution_approved",
    "physical_hardware_certified",
)


def _unique(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("Duplicate receipt field.")
        data[key] = value
    return data


def _regular(path, max_bytes):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= max_bytes:
        raise ValueError("Expected a bounded, non-linked regular file.")
    return info


def _digest(path):
    before = _regular(path, MAX_INSTALLER_BYTES)
    if before.st_size <= 10000:
        raise ValueError("Installer appears truncated.")
    digest = hashlib.sha256()
    count = 0
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            count += len(chunk)
            if count > MAX_INSTALLER_BYTES or count > before.st_size:
                raise ValueError("Installer size changed during verification.")
            digest.update(chunk)
    after = _regular(path, MAX_INSTALLER_BYTES)
    if (count != before.st_size or after.st_size != before.st_size
            or after.st_mtime_ns != before.st_mtime_ns
            or after.st_ino != before.st_ino or after.st_dev != before.st_dev):
        raise ValueError("Installer changed during verification.")
    return count, digest.hexdigest()


def verify_set(root, source_sha):
    """Require exactly one candidate receipt and installer per native target."""
    if type(source_sha) is not str or not _SHA.fullmatch(source_sha):
        raise ValueError("Full lowercase 40-digit source commit required.")
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Unsafe candidate evidence directory.")
    if {p.name for p in root.iterdir()} != set(TARGETS):
        raise ValueError("Exactly four native target directories are required.")
    records = []
    for target, filename in TARGETS.items():
        folder = root / target
        if folder.is_symlink() or not folder.is_dir():
            raise ValueError("Unsafe target evidence directory.")
        if {p.name for p in folder.iterdir()} != {RECEIPT, filename}:
            raise ValueError("Unexpected or missing target artifacts.")
        receipt = folder / RECEIPT
        _regular(receipt, MAX_RECEIPT_BYTES)
        with receipt.open("rb") as stream:
            raw = stream.read(MAX_RECEIPT_BYTES+1)
        if len(raw) > MAX_RECEIPT_BYTES:
            raise ValueError("Oversized candidate receipt.")
        try:
            row = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        except (ValueError, UnicodeError, RecursionError) as exc:
            raise ValueError("Invalid candidate receipt.") from exc
        expected = {
            "format": FORMAT, "schema_version": 1, "target": target,
            "source_sha": source_sha, "version": VERSION, "channel": CHANNEL,
            "settings_namespace": NAMESPACE, "installer_filename": filename,
            "native_core_count": 11, "console_profile_count": 18,
            **dict.fromkeys(_FLAGS, False),
        }
        if (type(row) is not dict
                or set(row) != set(expected)|{"installer_sha256","installer_bytes"}
                or any(type(row.get(k)) is not type(v) or row[k]!=v
                       for k,v in expected.items())):
            raise ValueError("Candidate receipt scope, source or identity mismatch.")
        if (type(row["installer_sha256"]) is not str
                or not _DIGEST.fullmatch(row["installer_sha256"])
                or type(row["installer_bytes"]) is not int):
            raise ValueError("Invalid installer checksum or size.")
        size, digest = _digest(folder / filename)
        if size != row["installer_bytes"] or digest != row["installer_sha256"]:
            raise ValueError("Installer bytes do not match receipt.")
        records.append({"target":target,"filename":filename,"bytes":size,"sha256":digest})
    return {
        "format": "anything-plays-v331-candidate-set-preflight",
        "schema_version": 1,
        "source_sha":source_sha, "version":VERSION,
        "status":"RECEIPT_AND_BYTES_MATCH_ONLY",
        "targets":records,
        "receipt_provenance_authenticated":False,
        "installed_identity_verified":False,
        "physical_hardware_certified":False,
        "redistribution_approved":False,
        "public_release_approved":False,
    }


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--source-sha",required=True)
    args=parser.parse_args()
    try:
        result=verify_set(args.root,args.source_sha)
    except (OSError,ValueError) as exc:
        # Keep raw local filesystem/driver exception paths out of CI output.
        parser.exit(1,"Candidate preflight rejected: check evidence scope and checksums.\n")
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
