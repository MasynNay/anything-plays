import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from tools import v331_source_access as access


class SourceTests(unittest.TestCase):
    def test_unique_file_refuses_ambiguous_members(self):
        with ZipFile(io.BytesIO(), "w") as archive:
            archive.writestr("a/file", b"one")
            self.assertEqual(access.unique_file(archive, "file").file_size, 3)
            archive.writestr("b/file", b"two")
            with self.assertRaises(ValueError):
                access.unique_file(archive, "file")
            with self.assertRaises(ValueError):
                access.unique_file(archive, "absent")

    def test_wrong_companion_digest_stops_before_unpacking(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root/access.CORES).write_bytes(b"a"*11000)
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                access.companions(root)

    def test_installed_hashes_and_replaced_notice(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            licenses = root/"licenses"
            path = licenses/"python-distribution-notices/pygame/COPYING"
            path.parent.mkdir(parents=True)
            path.write_text("first")
            (root/"libSDL.so").write_text("test")
            record = dict(name="pygame-ce",version="2.5.8",license_files=[
                dict(bundled_path=path.relative_to(licenses).as_posix())])
            (licenses/"PYTHON_DISTRIBUTIONS.json").write_text(json.dumps(
                dict(redistribution_approved=False,distributions=[record])))
            before = access.installed(root/"cores","linux-x64")
            path.write_text("later")
            after = access.installed(root/"cores","linux-x64")
            delta = access.review(before,after)
            self.assertEqual(delta["changed_since_330"]["notices"],[path.relative_to(licenses).as_posix()])
            self.assertFalse(delta["redistribution_approved"])
            path.unlink()
            with self.assertRaises(ValueError):
                access.installed(root/"cores","linux-x64")
