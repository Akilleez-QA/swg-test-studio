"""Run with python3 -IB devtools/image_checks/test_image_delta.py."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from image_delta import verify_delta


class ImageDelta(unittest.TestCase):
    def setUp(self):
        def row(n):
            return dict(sha256=str(n)*64, bytes=n, uid=12, gid=34, mode="0644")
        self.before = dict(control=row(1), old=row(2))
        self.after = dict(control=row(1), old=row(3), new=row(4))
        self.replace = dict(old=row(3))
        self.add = dict(new=row(4))
        self.indexes = dict(full=dict(old="3"*64, new="4"*64), subset=dict(old="3"*64))

    def check(self):
        verify_delta(self.before, self.after, self.replace, self.add, indexes=self.indexes)

    def test_valid(self):
        self.check()

    def test_off_index_control(self):
        self.after["control"]["mode"] = "0600"
        with self.assertRaisesRegex(ValueError, "untouched"):
            self.check()

    def test_extra_path(self):
        self.after["extra"] = self.after["new"]
        with self.assertRaisesRegex(ValueError, "membership"):
            self.check()

    def test_collision(self):
        self.before["new"] = self.after["new"]
        with self.assertRaisesRegex(ValueError, "prior"):
            self.check()

    def test_projection_conflict(self):
        self.indexes["subset"]["old"] = "2"*64
        with self.assertRaisesRegex(ValueError, "index"):
            self.check()

    def test_original_owner(self):
        self.after["old"]["uid"] = self.replace["old"]["uid"] = 0
        with self.assertRaisesRegex(ValueError, "original"):
            self.check()

    def test_bad_type(self):
        self.after["control"]["bytes"] = True
        with self.assertRaisesRegex(ValueError, "numeric"):
            self.check()


if __name__ == "__main__":
    unittest.main()
