"""Explicit cartridge SRAM inventory and verified offline backup packets.

No restore, native-state deserialization, deletion or live save writes.
"""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import stat

from anything_plays.libretro_save import (
    MAX_SAVE_RAM_BYTES, _fallback_path, _checked_native_save_path, _save_file_signature,
)
from anything_plays.preview_storage import private_candidate_scope
from anything_plays.systems import SYSTEMS

SUPPORTED = frozenset(SYSTEMS) - {"ngp", "ngpc", "n64", "gamecube"}
MAX_ROM_BYTES = 64 * 1024 * 1024
MAX_HEADER = 2048
MAGIC = b"APSRAM\x00\x01"
EXTENSION = ".apsave"


@dataclass(frozen=True)
class SaveCandidate:
    origin: str
    status: str
    size: int = 0


def _rom_path(rom, system):
    if system not in SUPPORTED:
        raise ValueError("Cartridge backup is unavailable for this console.")
    path = Path(rom)
    if path.suffix.lower() not in SYSTEMS[system].extensions:
        raise ValueError("ROM does not match the selected console.")
    if path.is_symlink() or not path.is_file():
        raise ValueError("ROM unavailable.")
    return path


def _paths(rom, system):
    path = _rom_path(rom, system)
    fallback = _checked_native_save_path(_fallback_path(path))
    if private_candidate_scope() is not None:
        return {"user": fallback}
    # Preserve both historical locations; never infer that a candidate
    # contains valid game progress solely from its filename.
    return {"user": fallback, "adjacent": path.with_suffix(".sav")}


def _candidate(origin, path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return SaveCandidate(origin, "missing")
    except OSError:
        return SaveCandidate(origin, "unavailable")
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        return SaveCandidate(origin, "linked or nonregular")
    if not 0 < info.st_size <= MAX_SAVE_RAM_BYTES:
        return SaveCandidate(origin, "invalid size", info.st_size)
    return SaveCandidate(origin, "available", info.st_size)


def inspect_saves(rom, system):
    """Metadata only; no file data read and no directories created."""
    return tuple(_candidate(origin, path) for origin, path in _paths(rom, system).items())


def _read_stable(path, limit):
    """Read a bounded regular, unlinked file and reject observed mutations."""
    before = path.lstat()
    if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
            or not 0 < before.st_size <= limit):
        raise ValueError("File is linked, unavailable or outside the size limit.")
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0)
             | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(os.open(path, flags), "rb") as stream:
        opened = os.fstat(stream.fileno())
        if (not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1
                or opened.st_size != before.st_size or path.is_symlink()):
            raise ValueError("File changed before reading.")
        data = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
        final = path.lstat()
        if (len(data) != before.st_size
                or _save_file_signature(before) != _save_file_signature(final)
                or _save_file_signature(opened) != _save_file_signature(after)
                or (os.name != "nt" and _save_file_signature(opened) != _save_file_signature(final))):
            raise ValueError("File changed during reading.")
    return data


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate backup metadata.")
        result[key] = value
    return result


def verify_backup(path):
    """Verify packet format, payload length and SHA-256; never load into a core."""
    data = _read_stable(Path(path), MAX_SAVE_RAM_BYTES + MAX_HEADER + len(MAGIC) + 4)
    header, _payload = _decode_packet(data)
    return header


def _decode_packet(data):
    """Validate and decode one already bounded packet snapshot."""
    if not data.startswith(MAGIC) or len(data) < len(MAGIC)+4:
        raise ValueError("Unrecognized backup format.")
    start = len(MAGIC)+4
    size = int.from_bytes(data[len(MAGIC):start], "big")
    if not 0 < size <= MAX_HEADER or start+size >= len(data):
        raise ValueError("Invalid backup header.")
    try:
        header = json.loads(data[start:start+size].decode("utf-8"), object_pairs_hook=_unique_keys)
    except (ValueError, RecursionError) as exc:
        raise ValueError("Invalid backup metadata.") from exc
    payload = data[start+size:]
    if (type(header) is not dict
            or set(header) != {"system","origin","rom_sha256","save_sha256","bytes","scope"}
            or type(header["system"]) is not str or header["system"] not in SUPPORTED
            or header["origin"] not in ("user","adjacent")
            or header["scope"] not in ("stable","private")
            or (header["scope"] == "private" and header["origin"] != "user")
            or type(header["bytes"]) is not int
            or not 0 < header["bytes"] <= MAX_SAVE_RAM_BYTES
            or header["bytes"] != len(payload)):
        raise ValueError("Invalid backup metadata.")
    for key in ("rom_sha256","save_sha256"):
        value = header[key]
        if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("Invalid backup digest.")
    if hashlib.sha256(payload).hexdigest() != header["save_sha256"]:
        raise ValueError("Backup checksum mismatch.")
    return header, payload


def create_backup(rom, system, origin, destination):
    """Export one explicitly chosen offline SRAM candidate to a new packet.

    Caller must stop all emulators first. Concurrent external writers are
    not locked out; observed mutations abort. Existing files are untouched.
    """
    paths = _paths(rom, system)
    if origin not in paths:
        raise ValueError("Save location is not available in this build.")
    target = Path(destination)
    if target.suffix.lower() != EXTENSION:
        raise ValueError("Choose an .apsave filename.")
    # Compute a ROM-content identity for later compatibility checking.
    rom_digest = hashlib.sha256(_read_stable(Path(rom), MAX_ROM_BYTES)).hexdigest()
    source = _paths(rom, system)[origin]
    payload = _read_stable(source, MAX_SAVE_RAM_BYTES)
    header = {"system":system, "origin":origin, "rom_sha256":rom_digest,
              "save_sha256":hashlib.sha256(payload).hexdigest(), "bytes":len(payload),
              "scope":"private" if private_candidate_scope() is not None else "stable"}
    encoded = json.dumps(header, sort_keys=True, separators=(",",":")).encode("utf-8")
    created = None
    try:
        # Restrict new backups even if the directory has a permissive umask.
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
        with os.fdopen(os.open(target, flags, 0o600), "wb") as stream:
            identity = os.fstat(stream.fileno())
            created = (identity.st_dev, identity.st_ino)
            stream.write(MAGIC + len(encoded).to_bytes(4,"big") + encoded)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if verify_backup(target) != header:
            raise ValueError("Backup verification failed.")
    except BaseException:
        if created:
            try:
                remaining = target.lstat()
                if (remaining.st_dev, remaining.st_ino) == created:
                    target.unlink()
            except OSError:
                pass
        raise
    return header
