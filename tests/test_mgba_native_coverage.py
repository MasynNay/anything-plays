"""Check real mGBA Libretro extension support without distributing game ROMs.

Run explicitly with AP_TEST_NATIVE_CORE=1 after downloading an mGBA core.
Ordinary unit tests skip this external-binary check.
"""

import ctypes as C
import os
import sys
from pathlib import Path
import tempfile
import time
import unittest

from anything_plays.core_locator import find_core
from anything_plays.gba_emulator import Emulator
from anything_plays.libretro_abi import CoreInfo


def _make_test_rom(system, with_battery=False, *, cartridge=3, ram_code=2):
    """Create a tiny homebrew GB cartridge that executes an idle loop."""
    payload = bytearray(32768)
    # NOP; JP $0150 at cartridge entry, then JR -2 forever.
    payload[0x100:0x104] = b"\x00\xc3\x50\x01"
    # Minimum GB identification signature required by mGBA.
    payload[0x104:0x108] = bytes((0xCE, 0xED, 0x66, 0x66))
    payload[0x134:0x141] = b"ANYTHINGPLAYS"
    payload[0x143] = 0x80 if system == "gbc" else 0x00
    payload[0x147] = cartridge if with_battery else 0x00
    payload[0x148] = 0x00  # 32 KiB ROM
    payload[0x149] = ram_code if with_battery else 0x00
    checksum = 0
    for address in range(0x134, 0x14D):
        checksum = (checksum - payload[address] - 1) & 0xFF
    payload[0x14D] = checksum
    payload[0x150:0x152] = b"\x18\xfe"
    return bytes(payload)


@unittest.skipUnless(os.environ.get("AP_TEST_NATIVE_CORE") == "1",
                     "Requires a separately downloaded Libretro mGBA core")
class RealMGBASupport(unittest.TestCase):
    def test_game_boy_color_and_advance_extensions(self):
        paths = {name: find_core(name) for name in ("gb", "gbc", "gba")}
        self.assertTrue(all(paths.values()), "mGBA binary not found")
        self.assertEqual(len(set(paths.values())), 1,
                         "GB, GBC and GBA should use the same mGBA binary")
        path = Path(paths["gba"])
        self.assertIn("mgba", path.name.lower())

        library = C.CDLL(str(path))
        describe = library.retro_get_system_info
        describe.argtypes = [C.POINTER(CoreInfo)]
        describe.restype = None
        info = CoreInfo()
        describe(C.byref(info))
        reported = (info.valid_extensions or b"").decode("utf-8", "replace")
        extensions = {ext.strip(". ").lower() for ext in reported.replace(";", "|").split("|")}
        self.assertTrue({"gb", "gbc", "gba"} <= extensions,
                        f"mGBA core did not advertise GB/GBC/GBA: {reported}")


    def test_game_boy_and_color_render_with_minimal_homebrew_rom(self):
        """Exercise core load and live video without including copyrighted ROMs."""
        with tempfile.TemporaryDirectory(prefix="anything-plays-mgba-") as directory:
            for system in ("gb", "gbc"):
                with self.subTest(system=system):
                    rom = Path(directory) / f"minimal.{system}"
                    rom.write_bytes(_make_test_rom(system))

                    emulator = Emulator()
                    emulator.system = system
                    emulator.core_path = find_core(system)
                    emulator.start(rom)
                    frame = None
                    try:
                        deadline = time.monotonic() + 5.0
                        while time.monotonic() < deadline:
                            if emulator.error:
                                self.fail(emulator.error)
                            with emulator.lock:
                                frame = emulator.frame
                            if emulator.running and frame is not None:
                                break
                            time.sleep(0.05)
                        self.assertTrue(emulator.running, emulator.error)
                        self.assertIsNotNone(frame, "No video frame received")
                        self.assertEqual(frame.shape[-1], 3)
                    finally:
                        emulator.stop()
                    self.assertIsNone(emulator.error)


    def test_existing_mbc1_battery_save_round_trips(self):
        """Restore and persist a prior raw GB/GBC .sav using real mGBA SRAM."""
        import threading

        from anything_plays.gba_emulator import CoreSession

        with tempfile.TemporaryDirectory(prefix="anything-plays-save-") as directory:
            for system in ("gb", "gbc"):
                with self.subTest(system=system):
                    rom = Path(directory) / f"saved.{system}"
                    rom.write_bytes(_make_test_rom(system, with_battery=True))
                    save_file = rom.with_suffix(".sav")
                    original = bytes(range(256)) * 32  # 8 KiB legacy raw save.
                    changed = b"\xa5" * len(original)
                    save_file.write_bytes(original)

                    emulator = Emulator()
                    emulator.system = system
                    emulator.core_path = find_core(system)
                    session = CoreSession(emulator, system, rom, emulator.core_path)
                    errors = []

                    def run_core():
                        try:
                            session.run()
                        except Exception as exc:
                            errors.append(exc)

                    worker = threading.Thread(target=run_core, daemon=True)
                    worker.start()
                    try:
                        deadline = time.monotonic() + 5.0
                        while (not emulator.running and not errors
                               and time.monotonic() < deadline):
                            time.sleep(0.05)
                        if errors:
                            self.fail(f"Core startup failed: {errors[0]}")
                        self.assertTrue(emulator.running, "Native core did not start")
                        self.assertIsNotNone(session.save_ram)
                        pointer, size = session.save_ram._memory()
                        self.assertTrue(pointer)
                        self.assertEqual(size, len(original))
                        self.assertEqual(C.string_at(pointer, size), original)
                        C.memmove(pointer, changed, size)
                    finally:
                        emulator.stop_event.set()
                        worker.join(timeout=5.0)

                    self.assertFalse(worker.is_alive(), "Native core failed to exit")
                    self.assertFalse(errors, f"Core failed: {errors}")
                    self.assertEqual(save_file.read_bytes(), changed)

                    # A successful first save does not prove continuity.
                    # Simulate a completely new application/core session:
                    # all Libretro memory is recreated and the saved SRAM
                    # must be restored from the previous instance's bytes.
                    reloaded_emu = Emulator()
                    reloaded_emu.system = system
                    reloaded_emu.core_path = find_core(system)
                    reloaded = CoreSession(
                        reloaded_emu, system, rom, reloaded_emu.core_path,
                    )
                    restart_errors = []

                    def cold_restart():
                        try:
                            reloaded.run()
                        except Exception as exc:
                            restart_errors.append(exc)

                    next_worker = threading.Thread(
                        target=cold_restart, daemon=True,
                    )
                    next_worker.start()
                    try:
                        deadline = time.monotonic() + 5.0
                        while (not reloaded_emu.running and not restart_errors
                               and time.monotonic() < deadline):
                            time.sleep(0.05)
                        self.assertFalse(
                            restart_errors, f"Cold startup failed: {restart_errors}",
                        )
                        self.assertTrue(
                            reloaded_emu.running,
                            "A new native core could not restart the prior cartridge",
                        )
                        self.assertIsNotNone(reloaded.save_ram)
                        restored_ptr, restored_size = reloaded.save_ram._memory()
                        self.assertTrue(restored_ptr)
                        self.assertEqual(restored_size, len(changed))
                        self.assertEqual(
                            C.string_at(restored_ptr, restored_size), changed,
                            "Native mGBA did not restore previous battery-backed progress",
                        )
                    finally:
                        reloaded_emu.stop_event.set()
                        next_worker.join(timeout=5.0)

                    self.assertFalse(
                        next_worker.is_alive(), "Cold-start native core did not exit",
                    )
                    self.assertFalse(restart_errors, f"Cold-start error: {restart_errors}")
                    self.assertEqual(
                        save_file.read_bytes(), changed,
                        "A clean second start/shutdown modified unchanged progress",
                    )



    @unittest.skipUnless(sys.platform == "linux", "Linux restore rollout")
    def test_reviewed_restore_and_undo_reach_live_mgba_sram(self):
        """Read restored bytes on the emulation thread after real core load."""
        from types import SimpleNamespace
        from unittest.mock import patch
        from anything_plays.libretro_save import SaveRAM
        from anything_plays.restore_session import RestoreGate
        from anything_plays.restore_review import prepare_review, commit_review
        from anything_plays.save_recovery import create_backup, verify_backup

        def cold_load(rom, system, expected):
            observed = []
            original = SaveRAM.restore
            def read_sram(save):
                result = original(save)
                pointer, size = save._memory()
                if pointer and size == len(expected):
                    observed.append(C.string_at(pointer, size))
                return result
            emulator = Emulator()
            emulator.system = system
            emulator.core_path = find_core(system)
            with patch.object(SaveRAM, "restore", read_sram):
                emulator.start(rom)
                try:
                    deadline = time.monotonic() + 6
                    while not emulator.running and not emulator.error and time.monotonic() < deadline:
                        time.sleep(.02)
                    self.assertTrue(emulator.running, emulator.error)
                    self.assertEqual(observed, [expected])
                finally:
                    self.assertTrue(emulator.stop())
            self.assertIsNone(emulator.error)

        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"XDG_DATA_HOME": temp}):
            from itertools import product
            # Keep expectations independent of the production allowlist.
            cases = product(("gb", "gbc"), (0x03, 0x13, 0x1B), ((2, 8192), (3, 32768)))
            for system, cartridge, (ram_code, length) in cases:
                with self.subTest(system=system, cartridge=cartridge, length=length):
                    name = f"restore-{system}-{cartridge}-{length}"
                    rom = Path(temp) / f"{name}.{system}"
                    rom.write_bytes(_make_test_rom(system, with_battery=True,
                                                   cartridge=cartridge, ram_code=ram_code))
                    save = rom.with_suffix(".sav")
                    before = b"C" * length
                    # Different byte patterns per 8 KiB bank detect truncation and mirroring.
                    after = b"".join(bytes([bank + 1]) * 8192 for bank in range(length // 8192))
                    save.write_bytes(after)
                    packet = Path(temp) / f"{name}.apsave"
                    create_backup(rom, system, "adjacent", packet)
                    save.write_bytes(before)
                    gate = RestoreGate()
                    app = SimpleNamespace(_restore_gate=gate, _closing=False, emu=Emulator())
                    for expected in (after, before):
                        review = prepare_review(rom, system, packet)
                        lease = gate.acquire(app, gate.epoch)
                        self.assertIsNotNone(lease)
                        self.assertEqual(commit_review(review, lease).status, "published_verified")
                        packet = review.rollback
                        self.assertEqual(verify_backup(packet)["save_sha256"], review.plan.target.digest)
                        cold_load(rom, system, expected)
                        self.assertEqual(save.read_bytes(), expected)


if __name__ == "__main__":
    unittest.main()
