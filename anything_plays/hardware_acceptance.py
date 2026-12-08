"""Explicit human-observed, local-only physical acceptance checklist.

Not an automated hardware probe or release certification. Only fixed,
allowlisted selections are serialized: never camera frames, ROM names, paths,
controller identifiers, error strings, usernames or hardware serials.
"""

FORMAT = "anything-plays-physical-acceptance"
VERSION = 1
PLATFORMS = (
    "Windows x64", "macOS Apple Silicon", "macOS Intel",
    "Linux x64", "Other / unspecified",
)
STATUSES = ("not_tested", "pass", "fail", "not_applicable")
CHECKS = (
    (
        "installation",
        "Clean launch and upgrade",
        "Install a development build on a real computer. Confirm startup, "
        "existing settings, uninstall or rollback behavior, and saved profiles.",
    ),
    (
        "camera_permission",
        "Camera permissions and reconnect",
        "Grant real webcam access, see live frames, then disconnect and "
        "reconnect the camera without restarting the app.",
    ),
    (
        "tracking_safety",
        "Tracking loss and emergency Stop",
        "Move a physical target into and out of zones; confirm held "
        "buttons release after loss, Stop, and game switching.",
    ),
    (
        "second_object",
        "Second object and independent controls",
        "With two real colored objects, verify separate zones and player "
        "mapping, ambiguity protection, and that Stop releases both.",
    ),
    (
        "usb_controller",
        "USB gamepad input and recovery",
        "Map and play using a physical wired controller; unplug and "
        "reconnect it, confirming that no buttons remain stuck.",
    ),
    (
        "bluetooth_controller",
        "Bluetooth gamepad input and recovery",
        "Repeat mapping, input, disconnect and reconnect using a "
        "real Bluetooth controller, if available.",
    ),
    (
        "rom_switch_saves",
        "Console switching and persistent saves",
        "Use legitimately obtained games across at least three systems; "
        "load, save, stop, switch and relaunch without losing progress.",
    ),
    (
        "gamecube_video_audio",
        "GameCube physical video and speakers",
        "On a real GPU, play a legitimate GameCube title for 30 minutes; "
        "check video, audible sound, pauses and recovery.",
    ),
    (
        "gamecube_restart_save",
        "GameCube restart and save integrity",
        "With a legitimate GameCube title, save and restart the emulator; "
        "confirm audio/video resume and that in-game progress persists.",
    ),
    (
        "obs_capture",
        "Real OBS capture and transitions",
        "Record at least 10 minutes with real OBS and Stream Mode. Check "
        "source switching, closing and reopening, with no stale camera image.",
    ),
    (
        "long_session",
        "30-minute device endurance",
        "Use a real camera and controller for at least 30 minutes. Check "
        "responsiveness, input release and abnormal memory growth.",
    ),
    (
        "rights_review",
        "Installer notices and redistribution review",
        "Independently review bundled core licenses, runtime notices, "
        "source access and replacement instructions before public release.",
    ),
)
_KEYS = tuple(item[0] for item in CHECKS)


def empty_results():
    """A fresh checklist always starts with zero observed passes."""
    return {key: "not_tested" for key in _KEYS}


def build_report(platform_name, results):
    """Create a fully allowlisted report from explicit human selections.

    Unknown fields, malformed values or free-form text are rejected rather
    than silently included in a copied artifact.
    """
    if type(platform_name) is not str or platform_name not in PLATFORMS:
        raise ValueError("Select a supported platform label.")
    if type(results) is not dict or set(results) != set(_KEYS):
        raise ValueError("The hardware checklist is incomplete or unexpected.")
    if any(type(results[key]) is not str or results[key] not in STATUSES
           for key in _KEYS):
        raise ValueError("A checklist result is not supported.")

    counts = {status: sum(results[key] == status for key in _KEYS)
              for status in STATUSES}
    return {
        "format": FORMAT,
        "version": VERSION,
        "scope": "user_observed_manual_tests_not_independent_certification",
        "platform": platform_name,
        "checks": [
            {"id": key, "result": results[key]}
            for key in _KEYS
        ],
        "totals": counts,
        "release_signed_off": False,
        "limitations": (
            "Selections are self-reported, unverified observations for "
            "one host only. No photos, paths, ROMs or device identities "
            "are included. Multiple physical hosts and independent "
            "release/license review are still required."
        ),
    }
