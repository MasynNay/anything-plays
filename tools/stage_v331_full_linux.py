"""Private full-native 3.3 Linux candidate from published 3.3.0 exact core bytes.

Never merge into a stable installation or publish: this is an explicitly
unreleased and independently packaged 3.3 owner-acceptance stage. Its public
3.3.0 baseline is only READ; the current 3.3 QA app keeps a separate package,
settings namespace and system/save/core directories.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from tools.stage_v32_full_linux import checked_file, full_inventory, no_links, sha256
from tools.verify_v31_rc import validate_staged_identity
from tools.v331_candidate_set import TARGETS
from tools.v331_full_inputs import input_gate, require_private_stage, write_candidate_receipt, verify_linkage, verify_notices

FULL = TARGETS["linux-x64"]
STATUS = "UNRELEASED_3_3_1_FULL_NATIVE_LINUX_OWNER_QA_ONLY"
SKIP_OLD_RUNTIME_NOTICES = frozenset((
    "PYTHON_DISTRIBUTIONS.json",
    "THIRD_PARTY_NOTICES.md",
    "THIRD_PARTY_COMPONENTS.md",
))


def assemble(stable, candidate, receipt, source_sha, output):
    require_private_stage()
    stable, candidate = input_gate("linux-x64",stable,candidate,receipt,source_sha)
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise ValueError("Refusing to overwrite an existing QA output")
    with tempfile.TemporaryDirectory(prefix="ap33-private-full-linux-") as d:
        scratch = Path(d)
        old_pkg = scratch / "v32-published"
        new_pkg = scratch / "v33-private"
        subprocess.run(["dpkg-deb", "-x", str(stable), str(old_pkg)],
                       check=True, timeout=180)
        subprocess.run(["dpkg-deb", "-R", str(candidate), str(new_pkg)],
                       check=True, timeout=180)
        old = old_pkg / "opt/anything-plays-31"
        new = new_pkg / "opt/anything-plays-331-candidate"
        originals = old / "cores"
        installed_qa_cores = new / "cores"
        inventory = full_inventory(originals)
        no_links(old / "licenses")
        validate_staged_identity(new, channel="v331_candidate")
        no_links(installed_qa_cores)
        if sorted(p.name for p in installed_qa_cores.glob("*_libretro.so")) != [
                "mgba_libretro.so"]:
            raise ValueError("QA app already includes forbidden full native payload")
        original_marker = list(new.rglob("v31_build_identity.json"))
        if len(original_marker) != 1:
            raise ValueError("Frozen candidate identity is not unique")
        from anything_plays.field_build import write_marker
        write_marker(new, "linux-x64", source_sha)
        shutil.rmtree(installed_qa_cores)
        shutil.copytree(originals, installed_qa_cores)
        notices = new / "licenses"
        no_links(notices)
        for file in (old / "licenses").iterdir():
            if file.is_file() and file.name not in SKIP_OLD_RUNTIME_NOTICES:
                if file.is_symlink():
                    raise ValueError("Published source notice is linked")
                shutil.copy2(file, notices / file.name)
        if full_inventory(installed_qa_cores) != inventory:
            raise ValueError("3.3 staging modified published native core bytes")
        # Explicit separate install identity and no silent 3.3.0 replacement.
        control = new_pkg / "DEBIAN/control"
        metadata = control.read_text(encoding="utf-8")
        if (metadata.count("Package: anything-plays-331-candidate\n") != 1
                or metadata.count("Version: 3.3.1~shellqa1\n") != 1):
            raise ValueError("Not the independently installed 3.3 private app")
        metadata = metadata.replace(
            "Version: 3.3.1~shellqa1\n", "Version: 3.3.1~qa1\n",
        ).replace(
            "Private 3.3.1 shell QA; mGBA only (GB/GBC/GBA); not a public release.",
            "3.3.1 full-native owner QA; not a public release.",
        )
        control.write_text(metadata, encoding="utf-8")
        output.mkdir(parents=True, exist_ok=False)
        built = output / FULL
        subprocess.run(
            ["dpkg-deb", "--build", "--root-owner-group", str(new_pkg), str(built)],
            check=True, timeout=300,
        )
        unpacked = scratch / "repacked"
        subprocess.run(["dpkg-deb", "-x", str(built), str(unpacked)],
                       check=True, timeout=180)
        app = unpacked / "opt/anything-plays-331-candidate"
        validate_staged_identity(app, channel="v331_candidate")
        if full_inventory(app / "cores") != inventory:
            raise ValueError("Repacked core bytes differ from published 3.3.0")
        if (unpacked / "opt/anything-plays-31").exists():
            raise ValueError("3.3 candidate would overwrite stable 3.3.0")
        for field, expected in (
            ("Package", "anything-plays-331-candidate"),
            ("Version", "3.3.1~qa1"),
        ):
            actual = subprocess.check_output(
                ["dpkg-deb", "--field", str(built), field],
                text=True, timeout=30,
            ).strip()
            if actual != expected:
                raise ValueError("Staged Debian package identity changed")
        result = {
            "format": "anything-plays-3.3-linux-full-native-owner-qa",
            "status": STATUS,
            "source_revision": source_sha,
            "target": "linux-x64",
            "installer": FULL,
            "installer_sha256": sha256(built),
            "published_v330_sha256": sha256(stable),
            "private_mgba_candidate_sha256": sha256(candidate),
            "native_core_count": 11,
            "console_profiles": 18,
            "source_native_core_bytes_preserved": True,
            "settings_namespace": "anything-plays-331-candidate",
            "public_release_approved": False,
            "physical_camera_tested": False,
            "physical_controller_tested": False,
            "real_gamecube_gameplay_tested": False,
            "redistribution_audit_complete": False,
        }
        (output / "ASSEMBLY-LINEAGE.json").write_text(
            json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8",
        )
        (output / "SHA256SUMS.txt").write_text(
            result["installer_sha256"] + "  " + FULL + "\n", encoding="utf-8",
        )
        verify_notices(old/"licenses",app/"licenses")
        verify_linkage(app/"cores","linux-x64",output)
        write_candidate_receipt(output,"linux-x64",source_sha)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stable", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--source-receipt", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = assemble(args.stable, args.candidate,
                      args.source_receipt, args.source_sha, args.output)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
