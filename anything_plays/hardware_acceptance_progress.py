"""Explicit, bounded persistence for human-observed hardware QA selections.

The file stores only a fixed platform label and the twelve fixed result IDs;
no camera frames, personal paths, ROM/game names, device identifiers or logs.
Never treat saved selections as independent release certification.
"""

import json
from pathlib import Path

from anything_plays.atomic_storage import write_json_atomically
from anything_plays.hardware_acceptance import build_report

FORMAT = "anything-plays-local-hardware-acceptance-progress"
VERSION = 1
MAX_PROGRESS_BYTES = 4096


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate checklist field.")
        result[key] = value
    return result


def _validate(platform, results):
    # The reporting schema is the sole authority for allowable check names,
    # platform labels and outcomes. It rejects strings containing local paths.
    build_report(platform, results)
    return {
        "format": FORMAT,
        "version": VERSION,
        "platform": platform,
        "results": dict(results),
    }


class LocalAcceptanceProgress:
    """Read and write one non-sensitive local checklist; never silently reset."""

    def __init__(self, path):
        self.path = Path(path)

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
        if (type(data) is not dict
                or set(data) != {"format", "version", "platform", "results"}
                or data["format"] != FORMAT or type(data["version"]) is not int
                or data["version"] != VERSION):
            raise ValueError("Saved checklist has an unsupported version.")
        clean = _validate(data["platform"], data["results"])
        return clean["platform"], clean["results"]

    def save(self, platform, results):
        clean = _validate(platform, results)
        serialized = (json.dumps(clean, indent=2, ensure_ascii=False,
                                 allow_nan=False) + "\n").encode("utf-8")
        if len(serialized) > MAX_PROGRESS_BYTES:
            raise ValueError("Saved checklist exceeds its size limit.")
        write_json_atomically(self.path, clean)

    def delete(self):
        self.path.unlink(missing_ok=True)
