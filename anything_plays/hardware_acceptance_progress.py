"""Explicit, bounded persistence for human-observed hardware QA selections.

Field builds also store their public build marker so copying a file cannot
silently move observations to a different revision or workflow attempt.
Never treat saved selections as independent release certification.
"""

import json
from pathlib import Path

from anything_plays import field_build
from anything_plays.atomic_storage import write_json_atomically

FORMAT = "anything-plays-local-hardware-acceptance-progress"
VERSION = 1
FIELD_VERSION = 2
MAX_PROGRESS_BYTES = 4096


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate checklist field.")
        result[key] = value
    return result


def _validate(platform, results, build):
    # Use the same platform, build and outcome rules as an exported report.
    report = field_build.observed(build, platform, results)
    document = {
        "format": FORMAT,
        "version": FIELD_VERSION if build is not None else VERSION,
        "platform": platform,
        "results": dict(results),
    }
    if build is not None:
        document["field_build"] = report["field_build"]
    return document


class LocalAcceptanceProgress:
    """Read and write one non-sensitive local checklist; never silently reset."""

    def __init__(self, path, *, build=None):
        self.path = Path(path)
        self._build = field_build.validate(build) if build is not None else None

    def load(self):
        try:
            with self.path.open("rb") as file:
                raw = file.read(MAX_PROGRESS_BYTES + 1)
        except FileNotFoundError:
            return None
        if len(raw) > MAX_PROGRESS_BYTES:
            raise ValueError("Saved checklist exceeds its size limit.")
        try:
            data = json.loads(raw.decode("utf-8"),
                              object_pairs_hook=_reject_duplicate_keys)
        except (ValueError, UnicodeError, RecursionError, TypeError) as exc:
            raise ValueError("Saved checklist could not be validated.") from exc
        if type(data) is not dict or type(data.get("version")) is not int:
            raise ValueError("Saved checklist has an unsupported version.")
        # Reconstruct the entire expected document from the installed marker.
        # A generic v1 file has no provenance and cannot certify a field build.
        clean = _validate(data.get("platform"), data.get("results"), self._build)
        if data != clean:
            raise ValueError("Saved checklist does not match this build or format.")
        return clean["platform"], clean["results"]

    def save(self, platform, results):
        clean = _validate(platform, results, self._build)
        serialized = (json.dumps(clean, indent=2, ensure_ascii=False,
                                 allow_nan=False) + "\n").encode("utf-8")
        if len(serialized) > MAX_PROGRESS_BYTES:
            raise ValueError("Saved checklist exceeds its size limit.")
        write_json_atomically(self.path, clean)

    def delete(self):
        self.path.unlink(missing_ok=True)
