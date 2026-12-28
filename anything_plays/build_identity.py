"""Version identity embedded in frozen 3.1 QA and release-candidate apps.

The identity is read from an immutable file included by PyInstaller, never
from an external environment variable on an end user's computer. Source
development defaults to the existing safe Preview 1 settings namespace.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys

IDENTITIES = {
    "preview1": {
        "version": "3.1.0",
        "channel": "preview1",
        "title": "Anything Plays 3.1 · Preview 1",
        "settings_namespace": "anything-plays-31-preview",
        "public_release_approved": False,
    },
    "rc1": {
        "version": "3.1.0",
        "channel": "rc1",
        "title": "Anything Plays 3.1 · Release Candidate 1",
        "settings_namespace": "anything-plays-31-rc1",
        "public_release_approved": False,
    },
    "rc2": {
        "version": "3.1.0",
        "channel": "rc2",
        "title": "Anything Plays 3.1 · Release Candidate 2",
        "settings_namespace": "anything-plays-31-rc2",
        "public_release_approved": False,
    },
    # Actual 3.1.0 package/version identity for private, independently
    # validated final-candidate builds. Release rights are NOT approved
    # merely by selecting the identity or uploading a QA artifact.
    "final_candidate": {
        "version": "3.1.0",
        "channel": "final_candidate",
        "title": "Anything Plays 3.1",
        "settings_namespace": "anything-plays-31",
        "public_release_approved": False,
    },
    "v32_preview": {
        "version": "3.2.0-preview",
        "channel": "v32_preview",
        "title": "Anything Plays 3.2 · Development Preview",
        # No previous public/RC app uses this folder.
        "settings_namespace": "anything-plays-32-preview",
        "public_release_approved": False,
    },
    # Distinct, limited-core hardware-acceptance candidate. This marker
    # cannot authorize redistribution, overwrite stable installs or imply
    # that GameCube is included in the mGBA-only test bundle.
    "v331_candidate": {
        "version": "3.3.1-qa",
        "channel": "v331_candidate",
        "title": "Anything Plays 3.3.1 · Private Hardware QA",
        "settings_namespace": "anything-plays-331-candidate",
        "public_release_approved": False,
    },
    # Preview installers share neither stable nor internal QA storage.
    "v331_preview": {
        "version": "3.3.1-preview.3",
        "channel": "v331_preview",
        "title": "Anything Plays 3.3.1 · Preview 3",
        "settings_namespace": "anything-plays-331-preview",
        "public_release_approved": False,
    },
    "v33_candidate": {
        "version": "3.3.0-qa",
        "channel": "v33_candidate",
        "title": "Anything Plays 3.3 · Private Hardware QA",
        "settings_namespace": "anything-plays-33-candidate",
        "public_release_approved": False,
    },
    # Version-correct 3.2.0 -> 3.3.0 stable-upgrade QA identity.
    # Build flags alone never authorize a public release.
    "v331_stable_candidate": {
        "version": "3.3.1",
        "channel": "v331_stable_candidate",
        "title": "Anything Plays 3.3.1",
        "settings_namespace": "anything-plays-31",
        "public_release_approved": False,
    },
    "v33_stable_candidate": {
        "version": "3.3.0",
        "channel": "v33_stable_candidate",
        "title": "Anything Plays 3.3",
        "settings_namespace": "anything-plays-31",
        "public_release_approved": False,
    },
    # Private source-only candidate for an actual 3.1.1 -> 3.2.0 upgrade.
    # It deliberately reuses the stable 3.1.x namespace, so testing MUST
    # happen under disposable CI homes, never in the user's live install.
    # Selecting this marker never authorizes core redistribution or release.
    "v32_stable_candidate": {
        "version": "3.2.0",
        "channel": "v32_stable_candidate",
        "title": "Anything Plays 3.2",
        "settings_namespace": "anything-plays-31",
        "public_release_approved": False,
    },
    "v311_candidate": {
        "version": "3.1.1",
        "channel": "v311_candidate",
        "title": "Anything Plays 3.1.1 · Private QA",
        # No user stable/RC settings may be touched by a test installer.
        "settings_namespace": "anything-plays-311-candidate",
        "public_release_approved": False,
    },
    # 3.1.1 will update 3.1.0 in-place, but this source marker cannot grant
    # permission to publish a release without the complete final QA.
    "v311_stable_candidate": {
        "version": "3.1.1",
        "channel": "v311_stable_candidate",
        "title": "Anything Plays 3.1.1",
        "settings_namespace": "anything-plays-31",
        "public_release_approved": False,
    },
}
FALLBACK_CHANNEL = "preview1"


def make_identity(channel):
    """Return an independent copy of the approved, closed identity schema."""
    if channel not in IDENTITIES:
        raise ValueError("Unsupported 3.1 build identity")
    return dict(IDENTITIES[channel])


def validate_identity(value):
    if not isinstance(value, dict):
        raise ValueError("Build identity must be a JSON object")
    channel = value.get("channel")
    if not isinstance(channel, str) or channel not in IDENTITIES:
        raise ValueError("Unknown or corrupt build identity")
    if value != IDENTITIES[channel]:
        raise ValueError("Build identity does not match the reviewed version/channel")
    return dict(value)


def embedded_identity_path():
    """Resources are under _MEIPASS when frozen, in source assets otherwise."""
    bundle = getattr(sys, "_MEIPASS", None)
    root = Path(bundle) if bundle else Path(__file__).resolve().parents[1]
    return root / "assets" / "v31_build_identity.json"


def current_identity(path=None):
    """Fail closed on a corrupt embedded marker; never guess an RC identity."""
    marker = Path(path) if path is not None else embedded_identity_path()
    if not marker.is_file():
        # Explicit source-only preview launcher; frozen installers always
        # require their embedded, reviewed identity, never an env override.
        if (not getattr(sys, "frozen", False)
                and os.environ.get("AP_V32_PREVIEW") == "1"):
            return make_identity("v32_preview")
        return make_identity(FALLBACK_CHANNEL)
    return validate_identity(json.loads(marker.read_text(encoding="utf-8")))


def app_title():
    return current_identity()["title"]
