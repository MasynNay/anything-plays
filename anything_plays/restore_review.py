"""Reviewed restore for the Linux GB/GBC battery-save path exercised in CI."""
from dataclasses import dataclass
import os
from pathlib import Path
import stat
import sys
from uuid import uuid4

from anything_plays.save_restore import (
    RestorePlan, _snapshot, assess_restore, execute_reviewed_restore,
)
from anything_plays.save_recovery import MAX_ROM_BYTES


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
    if (len(rom) < 0x150 or rom[0x147] != 3 or rom[0x149] != 2
            or (-(sum(rom[0x134:0x14D]) + 25) & 255) != rom[0x14D]
            or plan.target.size != 8192):
        raise ValueError("Restore requires an MBC1 battery cartridge with an 8 KiB save.")
    target = plan.target.path
    info = target.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or info.st_uid != os.geteuid() or not info.st_mode & stat.S_IWUSR
            or info.st_mode & 0o7000 or os.listxattr(target, follow_symlinks=False)):
        raise ValueError("This save has unsupported permissions or extended attributes.")
    if target.parent.resolve(strict=True).stat().st_gid != info.st_gid and info.st_gid != os.getegid():
        raise ValueError("Restore cannot preserve this save's group.")
    if plan.packet.path.suffix.lower() != ".apsave":
        raise ValueError("Choose a cartridge backup packet.")


def prepare_review(rom, system, packet):
    result = assess_restore(rom, system, packet)
    if result.plan is None:
        raise ValueError(result.detail)
    plan = result.plan
    _supported(plan)
    # Rollback goes beside the selected packet. Never choose another folder
    # automatically or reuse a previous backup name.
    rollback = plan.packet.parent[0] / f"rollback-{uuid4().hex}.apsave"
    return Review(plan, rollback)


def commit_review(review, lease):
    """Use the same reviewed paths throughout. Always retire the reservation."""
    try:
        if not lease.ready():
            raise ValueError("The offline reservation expired.")
        plan = review.plan
        if (review.rollback.parent != plan.packet.parent[0]
                or not review.rollback.name.startswith("rollback-")
                or review.rollback.suffix != ".apsave"):
            raise ValueError("Unexpected rollback destination.")
        _supported(plan)
        return execute_reviewed_restore(plan, review.rollback, ready=lease.ready)
    finally:
        lease.release()
