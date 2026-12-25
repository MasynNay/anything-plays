"""Reviewed restore for the Linux GB/GBC battery-save path exercised in CI."""
from dataclasses import dataclass
import os
from pathlib import Path
import stat
import sys
from uuid import uuid4

from anything_plays.save_restore import (
    Assessment, RestorePlan, _snapshot, assess_restore, execute_reviewed_restore,
)
from anything_plays.save_recovery import MAX_ROM_BYTES


# Plain battery-backed RAM only. Clock, rumble, flash and other layouts
# need separate acceptance. The header and exact save byte count must agree.
BATTERY_TYPES = {0x03: "MBC1", 0x13: "MBC3", 0x1B: "MBC5"}
RAM_BYTES = {2: 8192, 3: 32768}


@dataclass(frozen=True)
class Review:
    plan: RestorePlan
    rollback: Path


def _supported(plan):
    if sys.platform != "linux" or plan.system not in ("gb", "gbc") or plan.scope != "stable":
        raise ValueError("Restore is currently available for stable Linux GB/GBC saves only.")
    identity, rom = _snapshot(plan.rom.path, MAX_ROM_BYTES)
    if identity != plan.rom:
        raise ValueError("The ROM changed. Start a new review.")
    if (len(rom) < 0x150 or rom[0x147] not in BATTERY_TYPES
            or (-(sum(rom[0x134:0x14D]) + 25) & 255) != rom[0x14D]
            or RAM_BYTES.get(rom[0x149]) != plan.target.size):
        raise ValueError("Restore requires a matching 8 or 32 KiB MBC1, MBC3 (no clock) or MBC5 battery save.")
    target = plan.target.path
    info = target.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or info.st_uid != os.geteuid() or not info.st_mode & stat.S_IWUSR
            or info.st_mode & 0o7000 or os.listxattr(target, follow_symlinks=False)):
        raise ValueError("This save has unsupported permissions or extended attributes.")
    parent = target.parent.resolve(strict=True).stat()
    expected_group = parent.st_gid if parent.st_mode & stat.S_ISGID else os.getegid()
    if expected_group != info.st_gid:
        raise ValueError("Restore cannot preserve this save's group.")
    if plan.packet.path.suffix.lower() != ".apsave":
        raise ValueError("Choose a cartridge backup packet.")


def assess_review(rom, system, packet):
    """Report the same platform and storage restrictions as the review action."""
    result = assess_restore(rom, system, packet)
    if result.plan is None:
        return result
    try:
        _supported(result.plan)
    except ValueError as exc:
        return Assessment("blocked", str(exc))
    except OSError:
        return Assessment("blocked", "The save or its file permissions could not be checked.")
    return result


def prepare_review(rom, system, packet):
    result = assess_review(rom, system, packet)
    if result.plan is None:
        raise ValueError(result.detail)
    plan = result.plan
    # Rollback goes beside the selected packet. Never choose another folder
    # automatically or reuse a previous backup name.
    rollback = plan.packet.parent[0] / f"rollback-{uuid4().hex}.apsave"
    return Review(plan, rollback)


def prepare_undo(previous):
    """Tie the shortcut to both sides of the last verified replacement."""
    before = previous.plan
    undo = prepare_review(before.rom.path, before.system, previous.rollback)
    now = undo.plan
    if (now.rom != before.rom or now.scope != before.scope
            or now.target.path != before.target.path or now.target.parent != before.target.parent
            or now.target.digest != before.incoming_digest
            or now.incoming_digest != before.target.digest):
        raise ValueError("Save or rollback changed. Compare files before restoring.")
    return undo


def run_reserved(review, lease):
    """Caller holds the reservation through any required UI notification."""
    if not lease.ready():
        raise ValueError("The offline reservation expired.")
    plan = review.plan
    if (review.rollback.parent != plan.packet.parent[0]
            or not review.rollback.name.startswith("rollback-")
            or review.rollback.suffix != ".apsave"):
        raise ValueError("Unexpected rollback destination.")
    _supported(plan)
    # Lock the directory, which keeps its identity across a rename of the
    # save. A second cooperating instance cannot publish a competing review.
    # Other emulators and sync tools still need to be stopped separately.
    import fcntl
    directory, device, inode = plan.target.parent
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        info = os.fstat(fd)
        if (info.st_dev, info.st_ino) != (device, inode):
            raise ValueError("The save folder changed. Start a new review.")
        return execute_reviewed_restore(plan, review.rollback, ready=lease.ready)
    finally:
        os.close(fd)


def commit_review(review, lease):
    """Synchronous entry point with no outstanding UI event."""
    try:
        return run_reserved(review, lease)
    finally:
        lease.release()
