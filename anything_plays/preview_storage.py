"""Storage boundaries for unreleased 3.2 test builds.

The build identity, not an untrusted user-supplied path, determines whether
native saves, system files and downloaded core packs must be isolated from
stable installs. Nothing in this module opens devices or writes any files.
"""

from pathlib import Path

from anything_plays.build_identity import current_identity


def is_v32_preview():
    """True only for the explicitly selected source or frozen 3.2 preview."""
    return current_identity()["channel"] == "v32_preview"


def is_v33_candidate():
    """True only for the source/frozen private 3.3 acceptance candidate."""
    return current_identity()["channel"] == "v33_candidate"


def is_v331_candidate():
    """Both isolated 3.3.1 builds skip adjacent saves and use private storage."""
    return current_identity()["channel"] in ("v331_candidate", "v331_preview")


def is_v331_preview():
    return current_identity()["channel"] == "v331_preview"


def private_candidate_scope():
    """Private native-core directory segment, or None for stable releases."""
    if is_v331_preview():
        return "3.3.1-preview"
    if is_v331_candidate():
        return "3.3.1-candidate"
    if is_v33_candidate():
        return "3.3-candidate"
    if is_v32_preview():
        return "3.2-preview"
    return None


def preview_system_directory(home=None):
    """A native Libretro system directory never shared with stable versions."""
    base = Path.home() if home is None else Path(home)
    name = (current_identity()["settings_namespace"] if is_v331_candidate()
            else "anything-plays-33-candidate" if is_v33_candidate()
            else "anything-plays-32-preview")
    return checked_preview_directory(
        base / ".config" / name / "libretro-system", name,
    )


def checked_preview_directory(path, scope):
    """Refuse redirects inside the preview-specific storage tree.

    A settings, save or managed-core directory linked back to a stable
    installation defeats the preview's distinct path names. Inspect only
    components at and below *scope*: users can legitimately symlink their
    home or top-level APPDATA/XDG_DATA_HOME to another drive.
    """
    path = Path(path)
    parts = path.parts
    if scope not in parts:
        raise ValueError("Requested private storage is outside preview scope")
    marker = parts.index(scope)
    for level in range(marker + 1, len(parts) + 1):
        candidate = Path(*parts[:level])
        if candidate.is_symlink():
            raise ValueError("Preview storage must not link to another installation")
    return path
