import unittest, tempfile, os, hashlib
from pathlib import Path
from immutable1492 import Package
class Check(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.file=self.root/'source'
        self.file.write_bytes(b'A')
        self.pins={'source':hashlib.sha256(b'A').hexdigest()}
        self.pkg=Package(self.root,self.pins)
    def test_seal(self):
        count=[]
        validate=self.pkg.checked(lambda:count.append(1) or True)
        self.assertTrue(validate())
        self.assertTrue(validate())
        self.assertEqual(count,[1])
        old=self.file.stat()
        self.file.write_bytes(b'B')
        os.utime(self.file,ns=(old.st_atime_ns,old.st_mtime_ns))
        with self.assertRaises(ValueError):validate()
        with self.assertRaises(ValueError):Package(self.root,self.pins)
    def test_replace(self):
        validate=self.pkg.checked(lambda:True)
        validate()
        self.file.rename(self.root/'moved')
        self.file.symlink_to(self.root/'moved')
        with self.assertRaises(ValueError):validate()
    def test_failure(self):
        validate=self.pkg.checked(lambda:False)
        for _ in range(2):
            with self.assertRaises(ValueError):validate()
    def test_mid_read(self):
        validate=self.pkg.checked(lambda:bool(self.file.write_bytes(b'B')))
        with self.assertRaises(ValueError):validate()
