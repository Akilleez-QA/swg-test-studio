import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from .private1613 import PrivateOriginals


class OriginalTests(unittest.TestCase):
    def test_storage(self):
        attempt = 'a' * 32
        with TemporaryDirectory() as path:
            fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY)
            self.addCleanup(os.close, fd)
            store = PrivateOriginals(fd, attempt)
            row = dict(reply=dict(body=b'\x00\xff'), reservation={'step': 33})
            store.put_once(attempt, 33, row)
            self.assertEqual(store.read(attempt, 33), row)
            self.assertRaises(FileExistsError, store.put_once, attempt, 33, row)
            self.assertRaises(ValueError, store.read, 'b' * 32, 33)
            self.assertRaises(ValueError, store.read, attempt, True)
            self.assertRaises(ValueError, store.read, attempt, 38)
            self.assertRaises(ValueError, store.put_once, attempt, 1, {'$bytes': ''})
            f = next(Path(path).iterdir())
            f.write_bytes(f.read_bytes() + b' ')
            self.assertRaises(ValueError, store.read, attempt, 33)
