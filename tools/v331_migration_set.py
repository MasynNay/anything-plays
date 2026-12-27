"""Require matching OS installer, native linkage and save evidence from one run."""
import json
from pathlib import Path
import re
import sys

from tools.v331_candidate_set import _regular, _unique
from tools.v331_full_inputs import BASELINES
from tools.v331_native_save import CASES, PHASES, PREVIOUS
from tools.v33_full_native_link import EXTENSIONS, STATUS
from tools.verify_v331_dpkg import POSITIVE, NEGATIVE

FAMILIES = ("blastem", "dolphin", "fceumm", "mednafen_ngp", "mednafen_pce_fast",
            "mednafen_supafaust", "mednafen_wswan", "mgba", "parallel_n64", "prosystem", "tia")
FILES = {"linux-x64": "UPGRADE-REHEARSAL-RECEIPT.json", "windows-x64": "inno.json",
         "macos-arm64": "upgrade.json", "macos-x64": "upgrade.json"}


def read(path, limit=16384):
    if _regular(path, limit).st_nlink != 1:
        raise ValueError("Shared receipt")
    result = json.loads(path.read_bytes(), object_pairs_hook=_unique)
    if type(result) is not dict:
        raise ValueError("Expected a report")
    return result


def same(actual, expected):
    # Python otherwise treats True and 1 as equal, including in nested data.
    if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("Wrong, stale or incomplete migration evidence")


def digest(value):
    if type(value) is not str or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("Missing file digest")
    return value


def count(value):
    if type(value) is not int or value < 11:
        raise ValueError("Invalid file count")
    return value


def installer(target, revision, report):
    base = BASELINES[target][1]
    common = dict(target=target, source_sha=revision, baseline_sha256=base)
    if target == "linux-x64":
        candidate = digest(report.get("installer_sha256"))
        shell = digest(report.get("shell_sha256"))
        if shell in (base, candidate):
            raise ValueError("Linux shell was reused")
        same(report, dict(common, format="anything-plays-v331-linux-dpkg-upgrade-rehearsal",
                          shell_sha256=shell, installer_sha256=candidate,
                          installer="anything-plays-31_3.3.1~upgradeqa1_amd64.deb",
                          native_core_count=11, console_profile_count=18, dpkg_root="disposable-unprivileged",
                          configured_versions=["3.3.0","3.3.1~upgradeqa1","3.3.0"],
                          **dict.fromkeys(POSITIVE, True), **dict.fromkeys(NEGATIVE, False)))
        return candidate
    candidate = digest(report.get("candidate_sha256"))
    common.update(candidate_sha256=candidate, console_routes=18, candidate_sram_roundtrip=True,
                  latest_progress_preserved=True, old_emulator_read_verified=False,
                  physical_hardware_certified=False, real_user_migration_verified=False,
                  public_release_approved=False, redistribution_approved=False)
    if target == "windows-x64":
        same(report, dict(common, format="ap-331-inno-upgrade-v1", native_core_count=11,
                          installed_versions=["3.3.0","3.3.1","3.3.0"], same_directory_upgrade=True,
                          registration_verified=True, complete_payload_matched=True, frozen_startups=3,
                          final_uninstall_verified=True, rollback_method="uninstall-and-reinstall",
                          in_place_downgrade_tested=False, baseline_files=count(report.get("baseline_files")),
                          candidate_files=count(report.get("candidate_files"))))
    else:
        same(report, dict(common, format="ap-mac-upgrade-v1", native_cores=11,
                          versions=["3.3.0","3.3.1","3.3.0"], launches=3, signature_checked=True,
                          retained_bundle_verified=True, notarized=False,
                          baseline_entries=count(report.get("baseline_entries")),
                          candidate_entries=count(report.get("candidate_entries"))))
    return candidate


def check_folder(root, names):
    if root.is_symlink() or not root.is_dir() or {p.name for p in root.iterdir()} != set(names):
        raise ValueError("Unexpected evidence directory contents")


def verify(root, revision):
    if not re.fullmatch("[0-9a-f]{40}", revision) or revision == PREVIOUS:
        raise ValueError("Exact new source required")
    check_folder(root, ["migration-"+t for t in BASELINES])
    seen = {h for _, h in BASELINES.values()}
    results = {}
    for target in BASELINES:
        folder = root/("migration-"+target)
        check_folder(folder, [FILES[target], "native-link-receipt.json", "native-save.json", "notice-review.json"])
        candidate = installer(target, revision, read(folder/FILES[target]))
        if candidate in seen:
            raise ValueError("Installer reused")
        seen.add(candidate)
        names = sorted(name+"_libretro"+EXTENSIONS[target] for name in FAMILIES)
        same(read(folder/"native-link-receipt.json"),
             dict(schema="anything-plays-v33-native-link-qa", status=STATUS, target=target,
                  native_cores_checked=11, all_core_abi_symbols_loadable=True,
                  physical_gameplay_tested=False, gamecube_gpu_audio_tested=False,
                  camera_or_controller_tested=False, redistribution_approved=False,
                  public_release_approved=False,
                  cores=[dict(core=name, abi_symbols_loadable=True) for name in names]))
        saves = read(folder/"native-save.json")
        hashes = saves.get("cores")
        if type(hashes) is not dict or sorted(hashes) != names or len({digest(h) for h in hashes.values()}) != 11:
            raise ValueError("Incomplete native inventory")
        same(saves, dict(format="ap-native-save-v1", target=target, previous_sha=PREVIOUS,
                         source_sha=revision, installer_sha256=candidate, cores=hashes,
                         phases=PHASES, cases=CASES, frozen_gui_gameplay=False, physical_device_tested=False))
        notices = read(folder/"notice-review.json", 512*1024)
        inventory = notices["candidate_inventory"]
        changed = notices["changed_since_330"]
        same(notices, dict(target=target, source_sha=revision, installer_sha256=candidate,
                           candidate_inventory=inventory, changed_since_330=changed,
                           full_dependency_review_complete=False, redistribution_approved=False))
        if (set(inventory) != {"runtime","packages","notices"} or set(changed) != set(inventory)
                or any(type(v) is not dict or not v for v in inventory.values())
                or any(type(v) is not list for v in changed.values())
                or inventory["packages"].get("pygame-ce") != "2.5.8"):
            raise ValueError("Incomplete installed inventory")
        for key in ("runtime", "notices"):
            for value in inventory[key].values():
                digest(value)
        results[target] = dict(changed_since_330=changed,
                               distribution_count=len(inventory["packages"]),
                               python_notice_count=len(inventory["notices"]),
                               controller_runtime_count=len(inventory["runtime"]),
                               baseline_sha256=BASELINES[target][1], candidate_sha256=candidate,
                               installed_native_sha256=hashes, console_routes=18)
    return dict(format="ap-migration-set-v1", source_sha=revision, previous_sha=PREVIOUS,
                targets=results, native_save_cases=CASES, native_save_steps=PHASES,
                installed_mgba_sessions=len(results)*len(CASES)*len(PHASES),
                physical_hardware_certified=False, frozen_gui_gameplay=False,
                redistribution_approved=False, public_release_approved=False)


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]), sys.argv[2]), indent=2, sort_keys=True))
