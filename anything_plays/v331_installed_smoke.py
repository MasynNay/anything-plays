"""Explicit frozen private 3.3.1 acceptance checks with synthetic fixtures only."""
import ctypes
from pathlib import Path
import sys

from anything_plays.build_identity import current_identity, make_identity
from anything_plays.libretro_save import SaveRAM
from anything_plays.systems import SYSTEMS

FIXTURE_DIR="AP331-SYNTHETIC-QA"
ROM_NAME="not-a-real-game.gba"
ROM_BYTES=b"Anything Plays synthetic storage fixture, not a runnable game"
OLD_SAVE=b"stable-canary"
PRIVATE_SAVE=b"private-bytes"
EMPTY_SAVE=b"new-test-data"


def verify_native_routes(systems, detached_emulator, core_root):
    """Exercise the real game-launch resolver without selecting a live console.

    N64 and GameCube have dedicated embedded renderer locators; the generic
    metadata lookup alone is not the runtime routing contract.
    """
    if set(systems) != set(SYSTEMS) or len(systems) != 18:
        raise RuntimeError("Installed console catalog differs from expected 18 profiles")
    root = Path(core_root).resolve()
    if not root.is_dir():
        raise RuntimeError("Installed native core directory missing")
    resolved = set()
    failures = []
    for key in systems:
        detached_emulator.system = key
        route = detached_emulator.find_system_core()
        path = Path(route) if route else None
        if (path is None or path.is_symlink() or not path.is_file()
                or path.resolve().parent != root):
            failures.append(key)
        else:
            resolved.add(path.resolve())
    if failures:
        raise RuntimeError("Installed embedded core routes missing or outside bundle: "
                           + ", ".join(failures))
    if len(resolved) != 11:
        raise RuntimeError("Installed console routes do not cover 11 native core families")
    return len(systems)


def exercise_private_install(app, root, systems):
    """Verify actual running private GUI, native routing and private SRAM isolation."""
    channel = current_identity()["channel"]
    if channel not in ("v331_preview", "v331_candidate"):
        raise RuntimeError("Isolated build required")
    identity = make_identity(channel)
    if (not getattr(sys,"frozen",False) or current_identity()!=identity
            or root.title()!=identity["title"]
            or app.preferences_path!=Path.home()/".config"/identity["settings_namespace"]/"preferences.json"):
        raise RuntimeError("Incorrect frozen private identity")
    def inert():
        return (app.armed is False and app.cap is None
                and app._gamepad.api is None and app.emu.running is False
                and not getattr(app,"current_rom",None))
    if not inert():
        raise RuntimeError("Private QA started live input or gameplay")
    from anything_plays.gba_emulator import Emulator
    executable = Path(sys.executable).resolve()
    core_root = (executable.parent.parent / "Resources" / "cores"
                 if sys.platform == "darwin" else executable.parent / "cores")
    native_routes = verify_native_routes(systems, Emulator(), core_root)
    folder=Path.home()/FIXTURE_DIR
    rom=folder/ROM_NAME
    legacy=rom.with_suffix(".sav")
    if (folder.is_symlink() or rom.is_symlink() or legacy.is_symlink()
            or rom.read_bytes()!=ROM_BYTES or legacy.read_bytes()!=OLD_SAVE):
        raise RuntimeError("Synthetic save isolation fixture missing")
    memory=ctypes.create_string_buffer(EMPTY_SAVE,len(EMPTY_SAVE))
    save=SaveRAM(rom,lambda _:ctypes.addressof(memory),lambda _:len(EMPTY_SAVE))
    if save.path==legacy or save.path.exists():
        raise RuntimeError("Private QA save path is not new and isolated")
    save.restore()
    if memory.raw!=EMPTY_SAVE:
        raise RuntimeError("Private QA read stable SRAM")
    memory.raw=PRIVATE_SAVE
    if not save.persist() or save.persist():
        raise RuntimeError("Private SRAM write/unchanged-write behavior failed")
    cold=ctypes.create_string_buffer(len(PRIVATE_SAVE))
    restored=SaveRAM(rom,lambda _:ctypes.addressof(cold),lambda _:len(PRIVATE_SAVE))
    restored.restore()
    if cold.raw!=PRIVATE_SAVE or legacy.read_bytes()!=OLD_SAVE or rom.read_bytes()!=ROM_BYTES:
        raise RuntimeError("Private SRAM cold restore or stable isolation failed")
    # Exercise the shipped backup writer and decoder on an isolated save.
    if channel == "v331_preview":
        import hashlib
        import re
        import cv2
        import numpy as np
        # Completely disabled backends may have no build-info row. Query
        # the installed video registry too, without opening a physical camera.
        flags = cv2.getBuildInformation()
        ffmpeg = re.search(r"(?m)^\s*FFMPEG:\s*(\S+)", flags)
        camera = {"win32": cv2.CAP_DSHOW, "darwin": cv2.CAP_AVFOUNDATION}.get(
            sys.platform, cv2.CAP_V4L2
        )
        if ((ffmpeg and ffmpeg.group(1) != "NO")
                or cv2.videoio_registry.hasBackend(cv2.CAP_FFMPEG)
                or not cv2.videoio_registry.hasBackend(camera)):
            raise RuntimeError("Expected native camera support with FFmpeg disabled")
        frame = np.full((16, 16, 3), (0, 0, 255), dtype=np.uint8)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        if cv2.countNonZero(cv2.inRange(hsv, (0, 200, 200), (10, 255, 255))) != 256:
            raise RuntimeError("Packaged OpenCV failed color-mask test")
        from anything_plays.save_recovery import create_backup, verify_backup
        packet = folder / "preview.apsave"
        create_backup(rom, "gba", "user", packet)
        record = verify_backup(packet)
        if (record["scope"] != "private"
                or record["save_sha256"] != hashlib.sha256(PRIVATE_SAVE).hexdigest()):
            raise RuntimeError("Preview backup did not preserve private data")
    from anything_plays.field_build import installed_build
    from anything_plays.ui_hardware_acceptance import show_hardware_acceptance
    build = installed_build()
    if build is None:
        raise RuntimeError("Missing private build marker")
    checklist = show_hardware_acceptance(app)
    root.update_idletasks()
    if checklist is None or not checklist.winfo_exists():
        raise RuntimeError("Hardware checklist failed to open")
    checklist.destroy()
    app._hardware_acceptance_window = None
    # Real frozen playground, not a mocked source import or an emulator session.
    from anything_plays.ui_control_playground import show_control_playground
    window=show_control_playground(app)
    root.update_idletasks()
    if window is None or not window.winfo_exists():
        raise RuntimeError("Frozen control playground did not open")
    window.destroy()
    app._control_playground_window=None
    if not inert():
        raise RuntimeError("Synthetic QA activated live input")
    return {"v331_field_build":build,"v331_frozen_identity_verified":True,
            "v331_input_disarmed":True,
            "v331_native_console_routes":native_routes,
            "v331_private_sram_roundtrip":True,
            "v331_stable_sram_unchanged":True,
            "v331_control_playground_opened":True}
