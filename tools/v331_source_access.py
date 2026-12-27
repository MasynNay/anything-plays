"""Revalidate public source companions and installed runtime notices for 3.3.1 QA."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
from zipfile import ZipFile

from tools.audit_v31_sdl_runtime import _safe_file, file_hash, inspect_bundle
from tools.prepare_v30_source_companion import validate_captured_sources, MANIFEST, CHECKSUMS
from tools.stage_v31_public_source_companion import SOURCE_ARCHIVES, EVIDENCE
from tools.v331_candidate_set import _digest, _unique
from anything_plays.v30_approved_core_map import ELEVEN_TIA_EXPECTED

CORES = "AnythingPlays-3.0.0-Original-Emulator-Sources.zip"
SDL = "AnythingPlays-3.1.0-PYGAME-SDL-MPG123-ORIGINAL-SOURCE.zip"
PINS = {
    CORES: (238132878, "d1c220b81dfda988696aa8be5cf43f7a41fc3033c9672790f50c54fb50d430f1"),
    SDL: (43626444, "469b75685b385a7992f018d04bc4ddb1ffa06b061b6471cf50ae4fcda6e746d8"),
}


def unique_file(archive, name):
    matches = [item for item in archive.infolist() if Path(item.filename).name == name and not item.is_dir()]
    if len(matches) != 1 or not 0 < matches[0].file_size <= 320*1024**2:
        raise ValueError("Missing, duplicated or invalid companion file: "+name)
    return matches[0]


def companions(root):
    for name, pin in PINS.items():
        if _digest(root/name) != pin:
            raise ValueError("Public companion size or SHA-256 mismatch: "+name)
    with ZipFile(root/CORES) as archive, tempfile.TemporaryDirectory() as folder:
        expected = ["source-"+k+"-"+v+".tar.gz" for k,v in ELEVEN_TIA_EXPECTED.items()]
        for name in [MANIFEST, CHECKSUMS, *expected]:
            with archive.open(unique_file(archive,name)) as source, (Path(folder)/name).open("xb") as dest:
                shutil.copyfileobj(source,dest)
        manifest = validate_captured_sources(Path(folder))
        if manifest["source_set_id"] != "original-eleven-gpl2plus-tia":
            raise ValueError("Wrong native source set")
    with ZipFile(root/SDL) as archive:
        for path, wanted in SOURCE_ARCHIVES.items():
            with archive.open(unique_file(archive,Path(path).name)) as stream:
                if hashlib.file_digest(stream,"sha256").hexdigest() != wanted:
                    raise ValueError("Changed runtime source")
        for path in EVIDENCE:
            unique_file(archive,Path(path).name)
        receipt = json.loads(archive.read(unique_file(archive,"SOURCE_RECEIPT.json")),object_pairs_hook=_unique)
        if (receipt["source_archives"] != {Path(k).name:v for k,v in SOURCE_ARCHIVES.items()}
                or receipt["full_library_source_match_independently_proven"] is not False
                or receipt["public_release_approved"] is not False):
            raise ValueError("Wrong or overstated source evidence")
    return dict(source_companions={k:v[1] for k,v in PINS.items()},
                emulator_source_commits=ELEVEN_TIA_EXPECTED,
                runtime_source_archives={Path(k).name:v for k,v in SOURCE_ARCHIVES.items()},
                full_dependency_review_complete=False, redistribution_approved=False)


def installed(cores, target):
    """Capture only relative inventory and file hashes from the actual installation."""
    bundle = cores.parents[2] if target.startswith("macos-") else cores.parent
    audit = inspect_bundle(bundle, target)
    licenses = cores.parent/"licenses"
    inventory = _safe_file(licenses,"PYTHON_DISTRIBUTIONS.json")
    data = json.loads(inventory.read_bytes(), object_pairs_hook=_unique)
    if data["redistribution_approved"] is not False:
        raise ValueError("Invalid Python notice declaration")
    packages, notices = {}, {}
    for dist in data["distributions"]:
        name = dist["name"].lower().replace("_","-")
        if name in packages:
            raise ValueError("Duplicate Python distribution")
        packages[name] = dist["version"]
        for item in dist["license_files"]:
            path = item["bundled_path"]
            if not path.startswith("python-distribution-notices/") or path in notices:
                raise ValueError("Unexpected or duplicate Python notice")
            notices[path] = file_hash(_safe_file(licenses,path))
    if not notices:
        raise ValueError("Missing wheel notices")
    return dict(packages=packages, notices=notices,
                runtime={row["path"]:row["sha256"] for row in audit["native_candidates"]})


def review(before, after):
    changes = {}
    for key in ("packages","notices","runtime"):
        old, new = before[key], after[key]
        changes[key] = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
    return dict(candidate_inventory=after, changed_since_330=changes,
                full_dependency_review_complete=False, redistribution_approved=False)


if __name__ == "__main__":
    print(json.dumps(companions(Path(sys.argv[1])),indent=2,sort_keys=True))
