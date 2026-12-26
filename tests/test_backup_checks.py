"""Read-only batch checks use one ROM read and never choose a restore target."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from anything_plays import save_recovery as recovery
from anything_plays import save_recovery_catalog as catalog


class BatchTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.rom = self.folder/"game.gb"
        self.rom.write_bytes(b"one")
        self.save = self.rom.with_suffix(".sav")
        self.save.write_bytes(b"first")
        for name, value in (("_fallback_path", lambda _: self.folder/"missing.sav"),
                            ("_checked_native_save_path", lambda p: p),
                            ("private_candidate_scope", lambda: None)):
            mock = patch.object(recovery, name, side_effect=value)
            mock.start()
            self.addCleanup(mock.stop)
        self.packet = self.folder/"a.apsave"
        recovery.create_backup(self.rom, "gb", "adjacent", self.packet)

    def entries(self):
        return catalog.scan_backups(self.folder).entries

    def check(self, entries=None):
        with patch.object(recovery, "_paths", side_effect=AssertionError):
            return catalog.check_listed(self.rom, "gb", entries or self.entries())

    def test_distinct_and_duplicate_saves_without_live_reads(self):
        (self.folder/"b.apsave").write_bytes(self.packet.read_bytes())
        self.save.write_bytes(b"later")
        recovery.create_backup(self.rom, "gb", "adjacent", self.folder/"c.apsave")
        with patch.object(recovery, "_read_stable", wraps=recovery._read_stable) as read:
            result = self.check()
        self.assertEqual(result.labels, ("Match · set 1", "Match · set 1", "Match"))
        self.assertEqual((result.matches, result.distinct), (3, 2))
        self.assertEqual([c.args[0] for c in read.call_args_list].count(self.rom), 1)
        self.assertEqual(self.save.read_bytes(), b"later")

    def test_bad_checksum_isolated_and_other_rom_excluded(self):
        raw = self.packet.read_bytes()
        (self.folder/"b.apsave").write_bytes(raw[:-1]+b"X")
        self.rom.write_bytes(b"two")
        result = self.check()
        self.assertEqual(result.labels, ("Other ROM", "Failed verification"))
        self.assertEqual((result.failed, result.matches), (1, 0))

    def test_other_console_and_build(self):
        gbc = self.folder/"another.gbc"
        gbc.write_bytes(self.rom.read_bytes())
        self.assertEqual(catalog.check_listed(gbc, "gbc", self.entries()).labels, ("Other console",))
        with patch.object(recovery, "private_candidate_scope", return_value="test"):
            self.assertEqual(self.check().labels, ("Other build",))

    def test_same_size_replacement_needs_a_rescan(self):
        listed = self.entries()
        replacement = self.packet.with_suffix(".tmp")
        replacement.write_bytes(self.packet.read_bytes())
        replacement.replace(self.packet)
        self.assertEqual(self.check(listed).labels, ("Changed · rescan",))

    def test_limit_stops_before_reading_packet(self):
        with patch.object(catalog, "MAX_BATCH_BYTES", 1), patch.object(
                recovery, "_decode_packet", side_effect=AssertionError):
            result = self.check()
        self.assertEqual((result.skipped, result.matches), (1, 0))

    def test_cancellation_aborts_before_packet_verification(self):
        with self.assertRaises(ValueError), patch.object(recovery, "_decode_packet", side_effect=AssertionError):
            catalog.check_listed(self.rom, "gb", self.entries(), canceled=lambda: True)

    def test_rom_change_invalidates_full_result(self):
        decode = recovery._decode_packet
        def change(data):
            self.rom.write_bytes(b"changed rom")
            return decode(data)
        with patch.object(recovery, "_decode_packet", side_effect=change), self.assertRaises(ValueError):
            self.check()
