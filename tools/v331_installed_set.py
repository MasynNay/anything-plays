"""Bind every installed acceptance receipt to the four exact candidate bytes.

This is a structural and hash consistency gate, not authenticated hardware
evidence, stable migration certification, or publication permission.
"""
import argparse
import json
from pathlib import Path

from tools.v331_candidate_set import TARGETS, _regular, _unique, verify_set

RECEIPT = "INSTALLED-QA-RECEIPT.json"
REQUIRED = {
    "installed_gui_verified": True,
    "native_console_routes": 18,
    "synthetic_stream_and_playground_verified": True,
    "private_sram_roundtrip_verified": True,
    "historical_canaries_unchanged": True,
    "physical_hardware_certified": False,
    "stable_upgrade_verified": False,
    "redistribution_approved": False,
    "public_release_approved": False,
}


def verify_installed_set(candidate_root, installed_root, source_sha):
    """Refuse partial, stale, cross-target or differently hashed receipts."""
    candidate = verify_set(candidate_root, source_sha)
    installed_root = Path(installed_root)
    if (installed_root.is_symlink() or not installed_root.is_dir()
            or {p.name for p in installed_root.iterdir()} != set(TARGETS)):
        raise ValueError("Exactly four installed-acceptance target directories required")
    for item in candidate["targets"]:
        target = item["target"]
        folder = installed_root / target
        if (folder.is_symlink() or not folder.is_dir()
                or {p.name for p in folder.iterdir()} != {RECEIPT}):
            raise ValueError("Missing or unexpected installed receipt: " + target)
        receipt = folder / RECEIPT
        _regular(receipt, 16384)
        with receipt.open("rb") as stream:
            raw = stream.read(16385)
        if len(raw) > 16384:
            raise ValueError("Oversized installed receipt")
        actual = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        expected = dict(REQUIRED, target=target, source_sha=source_sha,
                        installer_sha256=item["sha256"])
        if (type(actual) is not dict or set(actual) != set(expected)
                or any(type(actual[k]) is not type(v) or actual[k] != v
                       for k, v in expected.items())):
            raise ValueError("Installed acceptance receipt mismatch: " + target)
    return {"format": "anything-plays-v331-installed-set",
            "source_sha": source_sha, "targets": candidate["targets"],
            "installed_receipts_match_candidate_bytes": True,
            "receipt_provenance_authenticated": False,
            "physical_hardware_certified": False, "stable_upgrade_verified": False,
            "redistribution_approved": False, "public_release_approved": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-root", type=Path, required=True)
    parser.add_argument("--installed-root", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    try:
        result = verify_installed_set(args.candidate_root, args.installed_root,
                                      args.source_sha)
    except (OSError, ValueError, UnicodeError, RecursionError):
        parser.exit(1, "Installed candidate set rejected: check exact source, bytes and receipt scope.\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
