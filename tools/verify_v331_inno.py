"""Independently check evidence consistency on the Windows runner before retention."""
import json
import os
from pathlib import Path
import re

from tools.v331_candidate_set import _digest, _regular, _unique
from tools.v331_full_inputs import BASELINES
from tools.v331_windows_upgrade import SETUP, TARGET


def read(path):
    _regular(path, 16384)
    return json.loads(path.read_bytes(), object_pairs_hook=_unique)


def verify(root, revision):
    if not re.fullmatch("[a-f0-9]{40}", revision):
        raise ValueError("Invalid revision")
    name, pinned = BASELINES[TARGET]
    baseline = _digest(root/"baseline"/name)[1]
    candidate = _digest(root/"release"/SETUP)[1]
    if baseline != pinned or baseline == candidate:
        raise ValueError("Wrong Windows installers")
    report = read(root/"windows-evidence/inno.json")
    expected = {
        "format": "ap-331-inno-upgrade-v1", "target": TARGET, "source_sha": revision,
        "baseline_sha256": pinned, "candidate_sha256": candidate,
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
    for key in ("baseline_files", "candidate_files"):
        if type(report.get(key)) is not int or report[key] < 11:
            raise ValueError("Missing installed files")
        expected[key] = report[key]
    if report != expected or any(type(report[k]) is not type(v) for k, v in expected.items()):
        raise ValueError("Invalid Windows receipt")
    native = read(root/"windows-evidence/native-link-receipt.json")
    cores = native["cores"]
    if (native["target"] != TARGET or native["native_cores_checked"] != 11
            or native["all_core_abi_symbols_loadable"] is not True
            or native["public_release_approved"] is not False
            or native["redistribution_approved"] is not False
            or len(cores) != 11 or len({row["core"].lower() for row in cores}) != 11
            or any(row["abi_symbols_loadable"] is not True
                   or not re.fullmatch(r"[A-Za-z0-9_]+_libretro\.dll", row["core"]) for row in cores)):
        raise ValueError("Invalid Windows native evidence")


if __name__ == "__main__":
    verify(Path.cwd(), os.environ["QA_SHA"])
    print("Verified the Windows upgrade evidence and both installer digests.")
