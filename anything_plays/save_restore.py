"""Conservative existing-file SRAM restore preflight and transaction primitive.

The caller must hold an application-level offline
session guard and confirm the exact immutable plan. External writers must
also be stopped; stat/digest rechecks are not an atomic compare-and-swap.
"""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import stat
import sys
import tempfile

from anything_plays import save_recovery as recovery

PACKET_LIMIT = recovery.MAX_SAVE_RAM_BYTES + recovery.MAX_HEADER + len(recovery.MAGIC) + 4


@dataclass(frozen=True)
class FileIdentity:
    path: Path
    signature: tuple
    parent: tuple
    digest: str
    size: int


@dataclass(frozen=True)
class RestorePlan:
    system: str
    scope: str
    origin: str
    rom: FileIdentity
    packet: FileIdentity
    target: FileIdentity
    incoming_digest: str
    candidates: tuple


@dataclass(frozen=True)
class Assessment:
    status: str
    detail: str
    plan: RestorePlan | None = None


@dataclass(frozen=True)
class RestoreResult:
    status: str
    rollback: Path


def _absolute(path):
    return Path(os.path.abspath(path))


def _parent_identity(path):
    parent = path.parent.resolve(strict=True)
    info = parent.stat()
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError("Parent directory unavailable.")
    return (parent,info.st_dev,info.st_ino)


def _snapshot(path, limit):
    path = _absolute(path)
    parent = _parent_identity(path)
    before = recovery._save_file_signature(path.lstat())
    data = recovery._read_stable(path,limit)
    if (before != recovery._save_file_signature(path.lstat())
            or parent != _parent_identity(path)):
        raise ValueError("File or parent changed during inspection.")
    return FileIdentity(path,before,parent,hashlib.sha256(data).hexdigest(),len(data)), data


def _candidate_state(paths):
    entries=[]
    for origin,path in paths.items():
        path=_absolute(path)
        try:
            info=path.lstat()
        except FileNotFoundError:
            entries.append((origin,path,None))
            continue
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or not 0 < info.st_size <= recovery.MAX_SAVE_RAM_BYTES):
            raise ValueError("A save candidate is linked, nonregular or outside the size limit.")
        entries.append((origin,path,recovery._save_file_signature(info)))
    return tuple(entries)


def _prepare(rom,system,packet):
    rom_path=recovery._rom_path(rom,system)
    packet_id,raw=_snapshot(packet,PACKET_LIMIT)
    header,incoming=recovery._decode_packet(raw)
    del raw
    scope=recovery.private_candidate_scope() or "stable"
    if header["system"] != system:
        return Assessment("blocked","Backup is for a different console."),None
    if header["scope"] != ("stable" if scope == "stable" else "private"):
        return Assessment("blocked","Backup belongs to a different build scope."),None
    rom_id,rom_data=_snapshot(rom_path,recovery.MAX_ROM_BYTES)
    del rom_data
    if rom_id.digest != header["rom_sha256"]:
        return Assessment("blocked","Selected ROM bytes do not match the backup."),None
    paths=recovery._paths(rom_path,system)
    candidates=_candidate_state(paths)
    available={origin:(path,signature) for origin,path,signature in candidates
               if signature is not None}
    # Mirror SaveRAM's fallback precedence; never silently switch locations.
    origin="user" if "user" in available else "adjacent"
    if origin not in available:
        return Assessment("blocked","No existing save to protect with a rollback packet."),None
    path,signature=available[origin]
    if header["origin"] != origin:
        return Assessment("blocked","Backup source differs from the active save location."),None
    target,old=_snapshot(path,recovery.MAX_SAVE_RAM_BYTES)
    if target.signature != signature or candidates != _candidate_state(paths):
        raise ValueError("Save candidates changed during inspection.")
    if len(old) != len(incoming):
        return Assessment("blocked","Backup and existing save lengths differ."),None
    if target.digest == header["save_sha256"]:
        return Assessment("unchanged","Existing save already contains the backup bytes."),None
    plan=RestorePlan(system,scope,origin,rom_id,packet_id,target,
                     header["save_sha256"],candidates)
    location="User save folder" if origin=="user" else "Beside ROM"
    return Assessment("eligible",f"{location}: {target.size} bytes; verified rollback required.",plan),incoming


def assess_restore(rom,system,packet):
    """Read-only; no directory creation or writes, including on failure."""
    try:
        assessment,_incoming=_prepare(rom,system,packet)
        return assessment
    except (OSError,ValueError,TypeError):
        return Assessment("blocked","File unavailable, invalid, linked, or changed during inspection.")


def _require_ready(ready):
    if not callable(ready) or not ready():
        raise ValueError("Offline session guard is not held.")


def _recheck(plan):
    assessment,incoming=_prepare(plan.rom.path,plan.system,plan.packet.path)
    if assessment.plan != plan:
        raise ValueError("Reviewed restore plan changed; start again.")
    return incoming


def _rollback_matches(plan, info):
    return (info["system"] == plan.system and info["origin"] == plan.origin
            and info["scope"] == ("stable" if plan.scope=="stable" else "private")
            and info["rom_sha256"] == plan.rom.digest
            and info["save_sha256"] == plan.target.digest
            and info["bytes"] == plan.target.size)


def _sync_directory(directory):
    """Persist directory changes on Linux where the UI can publish restores."""
    if not sys.platform.startswith("linux"):
        return
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def execute_reviewed_restore(plan,rollback_path,*,ready):
    """Internal primitive: explicit plan + exclusive verified rollback + replace.

    The application review limits eligible platforms and cartridge types.
    A successful rollback export is retained on abort. No fallback writes.
    """
    if not isinstance(plan,RestorePlan):
        raise ValueError("A reviewed eligible restore plan is required.")
    _require_ready(ready)
    incoming=_recheck(plan)
    rollback=_absolute(rollback_path)
    # A new packet must be flushed, verified and agree with original bytes
    # before any staged candidate can replace the old save.
    _require_ready(ready)
    info=recovery.create_backup(plan.rom.path,plan.system,plan.origin,rollback)
    if not _rollback_matches(plan,info):
        raise ValueError("Rollback packet does not match the reviewed save; no publication.")
    rollback_id,raw=_snapshot(rollback,PACKET_LIMIT)
    verified,rollback_payload=recovery._decode_packet(raw)
    del raw,rollback_payload
    if not _rollback_matches(plan,verified):
        raise ValueError("Rollback verification failed; no publication.")
    _sync_directory(rollback_id.parent[0])
    _require_ready(ready)
    temporary=None
    staged_inode=None
    try:
        # Use the reviewed real parent, not an unchecked alias or a fallback.
        directory=plan.target.parent[0]
        destination=directory / plan.target.path.name
        with tempfile.NamedTemporaryFile(mode="wb",prefix=".ap-restore-",
                suffix=".tmp",dir=directory,delete=False) as stream:
            temporary=Path(stream.name)
            created = os.fstat(stream.fileno())
            staged_inode = (created.st_dev, created.st_ino)
            # Preserve ordinary permission bits on POSIX. Do not copy special
            # bits or claim preservation of platform ACLs/extended attributes.
            if hasattr(os,"fchmod"):
                old = destination.lstat()
                if sys.platform == "linux" and (created.st_uid, created.st_gid) != (old.st_uid, old.st_gid):
                    raise ValueError("Cannot preserve save ownership.")
                os.fchmod(stream.fileno(),stat.S_IMODE(old.st_mode)&0o777)
            stream.write(incoming)
            stream.flush()
            os.fsync(stream.fileno())
        staged_id,staged_bytes=_snapshot(temporary,recovery.MAX_SAVE_RAM_BYTES)
        del staged_bytes
        if (staged_id.signature[:2] != staged_inode
                or staged_id.digest != plan.incoming_digest or staged_id.size != plan.target.size):
            raise ValueError("Staged save failed verification.")
        _recheck(plan)
        current_rollback,rollback_bytes=_snapshot(rollback,PACKET_LIMIT)
        del rollback_bytes
        if current_rollback != rollback_id:
            raise ValueError("Rollback changed before publication.")
        _require_ready(ready)
        # Last bounded identity checks immediately before the atomic replace.
        # No cross-process CAS is provided: external writers must be stopped.
        if (_parent_identity(plan.target.path) != plan.target.parent
                or recovery._save_file_signature(destination.lstat()) != plan.target.signature
                or _candidate_state(recovery._paths(plan.rom.path,plan.system)) != plan.candidates
                or _parent_identity(temporary) != staged_id.parent
                or recovery._save_file_signature(temporary.lstat()) != staged_id.signature
                or _parent_identity(rollback) != rollback_id.parent
                or recovery._save_file_signature(rollback.lstat()) != rollback_id.signature
                or _parent_identity(plan.rom.path) != plan.rom.parent
                or recovery._save_file_signature(plan.rom.path.lstat()) != plan.rom.signature
                or _parent_identity(plan.packet.path) != plan.packet.parent
                or recovery._save_file_signature(plan.packet.path.lstat()) != plan.packet.signature):
            raise ValueError("Reviewed file identity changed before publication.")
        os.replace(temporary,destination)
        temporary=None
        # No destructive automatic rollback on a failed post-publication read.
        # Preserve the verified rollback packet and report uncertainty instead.
        try:
            _sync_directory(directory)
            published,_data=_snapshot(destination,recovery.MAX_SAVE_RAM_BYTES)
            if published.digest != plan.incoming_digest or published.size != plan.target.size:
                return RestoreResult("published_unverified",rollback)
        except (OSError,ValueError):
            return RestoreResult("published_unverified",rollback)
        return RestoreResult("published_verified",rollback)
    finally:
        if temporary is not None:
            try:
                remaining = temporary.lstat()
                if (remaining.st_dev, remaining.st_ino) == staged_inode:
                    temporary.unlink()
            except OSError:
                pass
