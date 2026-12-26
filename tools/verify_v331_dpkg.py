"""Check the Linux receipt against the actual CI inputs before retaining evidence."""
import json
from pathlib import Path
import re
import sys

from tools.v331_candidate_set import _digest, _regular, _unique
from tools.v331_full_inputs import BASELINES

POSITIVE = (
    "prior_frozen_app_started", "candidate_frozen_app_started", "rollback_frozen_app_started",
    "stable_settings_and_profiles_retained", "candidate_sram_read_write_restore_verified",
    "newest_sram_preserved_on_rollback", "actual_package_manager_upgrade_verified",
    "dpkg_payload_and_desktop_routes_verified", "dpkg_downgrade_and_purge_verified",
    "later_sram_preserved_after_purge",
)
NEGATIVE = (
    "old_app_sram_read_after_rollback_verified", "host_installation_verified",
    "maintainer_scripts_tested", "real_user_migration_verified", "physical_hardware_certified",
    "redistribution_approved", "public_release_approved",
)


def verify(workspace, revision):
    if not re.fullmatch("[a-f0-9]{40}", revision):
        raise ValueError("Expected exact checkout")
    baseline, digest = BASELINES["linux-x64"]
    package = "anything-plays-31_3.3.1~upgradeqa1_amd64.deb"
    shell = "anything-plays-31_3.3.1~upgradeshell1_amd64.deb"
    folder = workspace / "upgrade-qa"
    if any(p.is_symlink() for p in (workspace/"baseline", workspace/"release", folder)):
        raise ValueError("Linked input folder")
    if _digest(workspace / "baseline" / baseline)[1] != digest:
        raise ValueError("Baseline changed")
    receipt = folder / "UPGRADE-REHEARSAL-RECEIPT.json"
    _regular(receipt, 16384)
    actual = json.loads(receipt.read_bytes(), object_pairs_hook=_unique)
    expected = {
        "format": "anything-plays-v331-linux-dpkg-upgrade-rehearsal",
        "target": "linux-x64", "source_sha": revision, "baseline_sha256": digest,
        "shell_sha256": _digest(workspace / "release" / shell)[1],
        "installer_sha256": _digest(folder / package)[1], "installer": package,
        "native_core_count": 11, "console_profile_count": 18,
        "dpkg_root": "disposable-unprivileged",
        "configured_versions": ["3.3.0", "3.3.1~upgradeqa1", "3.3.0"],
        **dict.fromkeys(POSITIVE, True), **dict.fromkeys(NEGATIVE, False),
    }
    if actual != expected or any(type(actual[key]) is not type(value) for key, value in expected.items()):
        raise ValueError("Incomplete, stale or overstated Linux upgrade evidence")


if __name__ == "__main__":
    verify(Path.cwd(), sys.argv[1])
    print("Verified Linux package transitions, exact checkout and three installer digests.")
