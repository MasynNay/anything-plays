"""Exercise abrupt process exits across the real filesystem replacement."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from anything_plays.save_recovery import create_backup, verify_backup
from anything_plays.restore_review import prepare_review, commit_review
from anything_plays.restore_session import RestoreGate
from types import SimpleNamespace


# The child exits without exception unwinding, with no changes to the
# production code. All data, including app storage, lives under a temp root.
CHILD = """
import os, sys
from pathlib import Path
from types import SimpleNamespace
from anything_plays import save_restore
from anything_plays.restore_review import prepare_review, commit_review
from anything_plays.restore_session import RestoreGate

root = Path(sys.argv[1])
phase = sys.argv[2]
review = prepare_review(root / 'game.gb', 'gb', root / 'incoming.apsave')
gate = RestoreGate()
app = SimpleNamespace(_restore_gate=gate, _closing=False,
    emu=SimpleNamespace(running=False, launching=False, thread=None))
lease = gate.acquire(app, gate.epoch)
sync_directory = save_restore._sync_directory
replace = os.replace
def sync(path):
    sync_directory(path)
    if phase == 'rollback':
        os._exit(71)
def publish(src, dst):
    if phase == 'staged':
        os._exit(72)
    replace(src, dst)
    if phase == 'replaced':
        os._exit(73)
save_restore._sync_directory = sync
os.replace = publish
commit_review(review, lease)
raise AssertionError('Interruption point was never reached')
"""


@unittest.skipUnless(sys.platform == "linux", "Linux restore rollout")
class InterruptedRestoreTests(unittest.TestCase):
    def check_exit(self, phase, code):
        with tempfile.TemporaryDirectory() as folder, patch.dict(
                os.environ, {"XDG_DATA_HOME": folder}):
            root = Path(folder)
            rom = root / "game.gb"
            data = bytearray(32768)
            data[0x147] = 3
            data[0x149] = 2
            data[0x14D] = (-sum(data[0x134:0x14D]) - 25) & 255
            rom.write_bytes(data)
            save = rom.with_suffix(".sav")
            old = b"A" * 8192
            new = b"B" * 8192
            packet = root / "incoming.apsave"
            save.write_bytes(new)
            create_backup(rom, "gb", "adjacent", packet)
            source = packet.read_bytes()
            save.write_bytes(old)
            child = subprocess.run(
                [sys.executable, "-c", CHILD, folder, phase],
                cwd=Path(__file__).resolve().parents[1], timeout=15,
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(child.returncode, code, child.stderr)
            self.assertEqual(packet.read_bytes(), source)
            self.assertEqual(rom.read_bytes(), data)
            self.assertEqual(save.read_bytes(), new if phase == "replaced" else old)
            copies = list(root.glob("rollback-*.apsave"))
            self.assertEqual(len(copies), 1)
            self.assertEqual(verify_backup(copies[0])["save_sha256"],
                             hashlib.sha256(old).hexdigest())
            # A new process can recover or retry using only files on disk.
            app = SimpleNamespace(_restore_gate=RestoreGate(), _closing=False,
                                  emu=SimpleNamespace(running=False, launching=False, thread=None))
            review = prepare_review(rom, "gb", copies[0] if phase == "replaced" else packet)
            gate = app._restore_gate
            result = commit_review(review, gate.acquire(app, gate.epoch))
            self.assertEqual(result.status, "published_verified")
            self.assertEqual(save.read_bytes(), old if phase == "replaced" else new)
            self.assertEqual(len(list(root.glob("rollback-*.apsave"))), 2)

    def test_exit_after_rollback_directory_sync(self):
        self.check_exit("rollback", 71)

    def test_exit_before_atomic_replace(self):
        self.check_exit("staged", 72)

    def test_exit_after_replace_before_readback(self):
        self.check_exit("replaced", 73)
