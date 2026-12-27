"""Bind human observations to one isolated field build, without host identifiers."""
import json
import os
from pathlib import Path
import platform
import re
import sys

from anything_plays.build_identity import current_identity
from anything_plays.hardware_acceptance import build_report

MARKER = "v331-field.json"
LABELS = {"linux-x64":"Linux x64", "macos-arm64":"macOS Apple Silicon",
          "macos-x64":"macOS Intel", "windows-x64":"Windows x64"}


def identity(target, source, run, attempt):
    if (type(target) is not str or target not in LABELS or type(source) is not str
            or not re.fullmatch("[0-9a-f]{40}",source)
            or any(type(v) is not str or not re.fullmatch("[1-9][0-9]{0,18}",v)
                   for v in (run,attempt))):
        raise ValueError("Invalid field build")
    return dict(target=target, source_sha=source, run=run, attempt=attempt, version="3.3.1-qa")


def validate(row):
    if type(row) is not dict:
        raise ValueError("Missing build information")
    clean = identity(row.get("target"),row.get("source_sha"),row.get("run"),row.get("attempt"))
    if row != clean:
        raise ValueError("Unexpected build information")
    return clean


def from_job(target, source):
    return identity(target,source,os.environ["GITHUB_RUN_ID"],os.environ["GITHUB_RUN_ATTEMPT"])


def write_marker(resources, target, source):
    with (resources/MARKER).open("x",encoding="utf-8") as stream:
        json.dump(from_job(target,source),stream,sort_keys=True)


def _unique(items):
    data = dict(items)
    if len(data) != len(items):
        raise ValueError("Duplicate field")
    return data


def read_marker(path, target):
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 1024:
        raise ValueError("Invalid field marker")
    with path.open("rb") as stream:
        raw = stream.read(1025)
    if len(raw)>1024:
        raise ValueError("Oversize marker")
    row = validate(json.loads(raw.decode("utf-8"),object_pairs_hook=_unique))
    if row["target"] != target:
        raise ValueError("Field marker does not match this build target")
    return row


def installed_build():
    if not getattr(sys,"frozen",False) or current_identity()["channel"] != "v331_candidate":
        return None
    executable = Path(sys.executable).resolve()
    folder = executable.parent
    if sys.platform == "darwin":
        folder = folder.parent/"Resources"
    path = folder/MARKER
    # Minimal internal shell builds have no field marker.
    if not path.exists() and not path.is_symlink():
        return None
    system = {"darwin":"macos","win32":"windows","linux":"linux"}.get(sys.platform)
    arch = {"x86_64":"x64","amd64":"x64","arm64":"arm64","aarch64":"arm64"}.get(platform.machine().lower())
    return read_marker(path, f"{system}-{arch}")


def stem(build):
    b = validate(build)
    return "AP331-{target}-{source_sha}-{run}-{attempt}".format(**b)


def observed(build, platform_name, results):
    report = build_report(platform_name,results)
    if build is not None:
        clean = validate(build)
        if LABELS[clean["target"]] != platform_name:
            raise ValueError("Platform changed")
        report["field_build"] = clean
    return report


def export_new(path, build, platform_name, results):
    data = json.dumps(observed(build,platform_name,results),indent=2,ensure_ascii=False)+"\n"
    with Path(path).open("x", encoding="utf-8") as stream:
        stream.write(data)
