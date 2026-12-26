"""Bounded, read-only discovery and compatibility review of SRAM packets.

A matching packet identifies the selected ROM bytes, not in-game validity,
authorship, or proof that its original source belonged to that ROM.
"""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import stat

from anything_plays import save_recovery as recovery

MAX_DIRECTORY_ENTRIES = 512
MAX_CATALOG_PACKETS = 100
MAX_BATCH_BYTES = 128 * 1024 * 1024
MAX_PACKET_BYTES = (recovery.MAX_SAVE_RAM_BYTES + recovery.MAX_HEADER
                    + len(recovery.MAGIC) + 4)


@dataclass(frozen=True)
class CatalogEntry:
    path: Path
    size: int
    signature: tuple
    directory: tuple


@dataclass(frozen=True)
class Catalog:
    entries: tuple[CatalogEntry, ...]
    examined: int
    rejected: int
    limited: bool


@dataclass(frozen=True)
class Comparison:
    origin: str
    status: str
    size: int


@dataclass(frozen=True)
class Preview:
    system: str
    scope: str
    origin: str
    size: int
    identity: str
    comparisons: tuple[Comparison, ...] = ()


def scan_backups(directory):
    """List regular .apsave files in one deliberately chosen directory.

    Does not recurse, follow directory-entry links, read packet bytes,
    or create directories. Limit all entries, including unrelated files.
    Results are a sorted subset of the directory when a limit is hit.
    """
    path = Path(os.path.abspath(directory))
    before = path.lstat()
    if not stat.S_ISDIR(before.st_mode) or path.is_symlink():
        raise ValueError("Choose a regular backup directory.")
    entries = []
    examined = rejected = 0
    limited = False
    with os.scandir(path) as listing:
        for item in listing:
            if examined >= MAX_DIRECTORY_ENTRIES:
                limited = True
                break
            examined += 1
            if Path(item.name).suffix.lower() != recovery.EXTENSION:
                continue
            try:
                info = item.stat(follow_symlinks=False)
            except OSError:
                rejected += 1
                continue
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or not 0 < info.st_size <= MAX_PACKET_BYTES):
                rejected += 1
                continue
            if len(entries) >= MAX_CATALOG_PACKETS:
                limited = True
                break
            entries.append(CatalogEntry(path / item.name, info.st_size,
                                        recovery._save_file_signature(info),
                                        (before.st_dev, before.st_ino)))
    # Detect observable substitution of the selected directory itself.
    after = path.lstat()
    if (not stat.S_ISDIR(after.st_mode) or path.is_symlink()
            or (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino)):
        raise ValueError("Backup directory changed during scan.")
    return Catalog(tuple(sorted(entries, key=lambda x: (x.path.name.casefold(),
                                                       x.path.name))),
                   examined, rejected, limited)


def preview_backup(rom, system, packet):
    """Verify one packet, then compare to the selected game's offline saves.

    No save data is read for a different console, scope, or ROM. Every
    candidate is compared independently, never treated as a restore target.
    A present fallback commonly takes precedence during actual core loading.
    """
    rom_path = recovery._rom_path(rom, system)
    header = recovery.verify_backup(packet)
    scope = "private" if recovery.private_candidate_scope() is not None else "stable"
    def result(identity, comparisons=()):
        return Preview(header["system"], header["scope"], header["origin"],
                       header["bytes"], identity, tuple(comparisons))
    if header["system"] != system:
        return result("different console")
    if header["scope"] != scope:
        return result("different build scope")
    rom_digest = hashlib.sha256(recovery._read_stable(
        rom_path, recovery.MAX_ROM_BYTES)).hexdigest()
    if rom_digest != header["rom_sha256"]:
        return result("different ROM bytes")
    comparisons = []
    for origin, path in recovery._paths(rom_path, system).items():
        candidate = recovery._candidate(origin, path)
        if candidate.status != "available":
            comparisons.append(Comparison(origin, candidate.status, candidate.size))
            continue
        try:
            payload = recovery._read_stable(path, recovery.MAX_SAVE_RAM_BYTES)
        except (OSError, ValueError):
            comparisons.append(Comparison(origin, "changed or unreadable", candidate.size))
            continue
        equal = (len(payload) == header["bytes"]
                 and hashlib.sha256(payload).hexdigest() == header["save_sha256"])
        comparisons.append(Comparison(origin, "same bytes" if equal else "different bytes",
                                      len(payload)))
    return result("matching ROM bytes and scope", comparisons)


@dataclass(frozen=True)
class BatchCheck:
    labels: tuple[str, ...]
    matches: int
    distinct: int
    failed: int
    skipped: int


def _unchanged(entry):
    try:
        folder = entry.path.parent.lstat()
        info = entry.path.lstat()
        return (stat.S_ISDIR(folder.st_mode)
                and (folder.st_dev, folder.st_ino) == entry.directory
                and stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and recovery._save_file_signature(info) == entry.signature)
    except OSError:
        return False


def check_listed(rom, system, entries, *, canceled=lambda: False):
    """Group matching progress by full digest. Never open active saves or restore."""
    if not 0 < len(entries) <= MAX_CATALOG_PACKETS:
        raise ValueError("Select a bounded backup catalog.")
    path = recovery._rom_path(rom, system)
    before = recovery._save_file_signature(path.lstat())
    digest = hashlib.sha256(recovery._read_stable(path, recovery.MAX_ROM_BYTES)).hexdigest()
    scope = "private" if recovery.private_candidate_scope() is not None else "stable"
    remaining = MAX_BATCH_BYTES
    rows = []
    for entry in entries:
        if canceled():
            raise ValueError("Check canceled.")
        if not _unchanged(entry):
            rows.append(("Changed · rescan", None))
            continue
        if entry.size > remaining:
            rows.append(("Limit · unchecked", None))
            continue
        remaining -= entry.size
        try:
            data = recovery._read_stable(entry.path, min(entry.size, MAX_PACKET_BYTES))
            header, payload = recovery._decode_packet(data)
            del data, payload
        except (OSError, ValueError):
            rows.append(("Failed verification", None))
            continue
        if header["system"] != system:
            rows.append(("Other console", None))
        elif header["scope"] != scope:
            rows.append(("Other build", None))
        elif header["rom_sha256"] != digest:
            rows.append(("Other ROM", None))
        else:
            rows.append(("Match", header["save_sha256"]))
    if before != recovery._save_file_signature(path.lstat()) or canceled():
        raise ValueError("Game changed or check canceled.")
    # A sync tool may have replaced an early packet while a later one was read.
    rows = [row if _unchanged(entry) else ("Changed · rescan", None)
            for row, entry in zip(rows, entries)]
    matches = [value for _, value in rows if value is not None]
    groups = dict.fromkeys(matches)
    for index, value in enumerate(groups, 1):
        groups[value] = f"Match · set {index}" if matches.count(value) > 1 else "Match"
    labels = tuple(groups.get(value, label) for label, value in rows)
    return BatchCheck(labels, len(matches), len(groups),
                      labels.count("Failed verification") + labels.count("Changed · rescan"),
                      labels.count("Limit · unchecked"))
