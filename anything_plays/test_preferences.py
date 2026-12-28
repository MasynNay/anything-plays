"""Seed isolated, 3.1 preview / release-candidate settings safely.

This must NEVER write to or replace the stable 3.0 preferences. Every new
candidate file is made from a complete temporary copy and hard-linked
with no-replace semantics, so concurrent startups cannot clobber settings.
The source is never modified. No configuration data is uploaded.
"""
from __future__ import annotations

import os
from pathlib import Path
import stat
import tempfile

from anything_plays.build_identity import current_identity, make_identity


LEGACY_DIR = Path(".config") / "fish-plays-pokemon-studio"
TEST_DIR = Path(".config") / "anything-plays-31-preview"
PREVIOUS_PREVIEW_DIR = Path(".config") / "anything-plays-30-preview"
CANDIDATE_DIR = Path(".config") / "anything-plays-31-rc1"
RC2_DIR = Path(".config") / "anything-plays-31-rc2"
FINAL_DIR = Path(".config") / "anything-plays-31"
MIGRATED_FILENAMES = ("preferences.json", "system_profiles.json")
MAX_SETTINGS_BYTES = 8 * 1024 * 1024


def _checked_directory(path):
    """Reject a symlinked destination instead of writing via it to stable."""
    if path.is_symlink():
        raise ValueError("A 3.1 settings destination must not be a symlink")
    if path.exists() and not path.is_dir():
        raise ValueError("A 3.1 settings destination must be a directory")
    path.mkdir(exist_ok=True)
    if path.is_symlink() or not path.is_dir():
        raise ValueError("Unsafe 3.1 settings destination")


def _copy_once_atomic(source, destination):
    """Copy a complete source file, publishing only if dest does not exist.

    Hard-linking a newly completed temporary file is a create-only atomic
    operation on supported local filesystems, unlike replace/rename, which
    could overwrite settings written by another instance of the app.

    A failed or partial temporary copy is cleaned up without ever unlinking
    a destination file, including one another process created concurrently.
    """
    # Reject instead of skipping an existing symlink: otherwise the real
    # app might later read or *save* through it into 3.0's stable files.
    if destination.is_symlink():
        raise ValueError("RC settings must not refer to another file")
    if destination.exists():
        return
    if source.is_symlink() or not source.is_file():
        return

    temporary = None
    try:
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(source, flags)
        with os.fdopen(descriptor, "rb") as original:
            info = os.fstat(original.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_SETTINGS_BYTES:
                return
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=destination.parent,
                prefix=".anything-plays-31-seed-", suffix=".tmp",
                delete=False,
            ) as staged:
                temporary = Path(staged.name)
                size = 0
                while True:
                    data = original.read(1024 * 1024)
                    if not data:
                        break
                    size += len(data)
                    if size > MAX_SETTINGS_BYTES:
                        raise ValueError("Legacy settings exceed candidate size limit")
                    staged.write(data)
                staged.flush()
                os.fsync(staged.fileno())
        # One hard link inserts the finished bytes only when no target exists.
        # This does not write to existing RC preferences or stable settings.
        os.link(temporary, destination)
    except (FileExistsError, FileNotFoundError, PermissionError):
        # Another RC instance may have seeded it first. Do not touch theirs.
        pass
    except (OSError, ValueError):
        # Unsupported source permissions/filesystem/size: retain safe defaults.
        # In particular, never leave a half-copied preferences.json behind.
        pass
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def prepare_test_preferences(home=None, *, channel=None):
    """Seed private 3.1 settings from the prior preview or stable source.

    The source is read-only. RC settings and legacy settings have distinct
    directory names; both RC and preview install modes remain nonpublic.
    """
    home = Path.home() if home is None else Path(home)
    if channel is None:
        channel = current_identity()["channel"]
    identity = make_identity(channel)  # Reject unknown channels; isolate 3.0.
    root = home / ".config"
    _checked_directory(root)
    if channel in ("v32_preview", "v33_candidate", "v331_candidate", "v331_preview"):
        # An unreleased development preview must never read/copy settings
        # from stable, 3.0, 3.1, 3.1.1 or any prior RC installation.
        destination = root / identity["settings_namespace"]
        _checked_directory(destination)
        for name in MIGRATED_FILENAMES:
            candidate = destination / name
            if candidate.is_symlink():
                raise ValueError("Preview settings cannot be linked to stable files")
            if candidate.exists():
                if not candidate.is_file():
                    raise ValueError("Preview settings must be regular files")
                # Refuse pre-existing hardlinks as well as symlinks. A
                # hardlinked destination can silently overwrite stable
                # settings when a legacy write path modifies it in place.
                if candidate.stat().st_nlink != 1:
                    raise ValueError("Preview settings cannot share stable files")
        return destination / "preferences.json"
    previous_preview = home / PREVIOUS_PREVIEW_DIR
    preview = home / TEST_DIR
    # RC2 is a clean installation but may carry forward settings from RC1
    # only by a one-time atomic copy; existing RC1 data is never modified.
    previous_rc = home / CANDIDATE_DIR
    previous_rc2 = home / RC2_DIR
    if (channel == "final_candidate" and previous_rc2.is_dir()
            and not previous_rc2.is_symlink()):
        source_dir = previous_rc2
    elif (channel in ("rc2", "final_candidate") and previous_rc.is_dir()
            and not previous_rc.is_symlink()):
        source_dir = previous_rc
    elif channel in ("rc1", "rc2", "final_candidate") and preview.is_dir() and not preview.is_symlink():
        source_dir = preview
    else:
        source_dir = (
            previous_preview
            if previous_preview.is_dir() and not previous_preview.is_symlink()
            else home / LEGACY_DIR
        )
    destination = root / identity["settings_namespace"]
    _checked_directory(destination)
    # Skip linked legacy/preview directories; they could redirect the
    # migration to arbitrary files outside the user's actual settings.
    if source_dir.is_symlink():
        return destination / "preferences.json"
    for filename in MIGRATED_FILENAMES:
        target = destination / filename
        _copy_once_atomic(source_dir / filename, target)
        # A competing process can create a linked destination *during*
        # our atomic os.link() attempt. Refuse to return that linked file.
        if target.is_symlink():
            raise ValueError("RC settings must not link to stable settings")
    return destination / "preferences.json"
