"""Memoize only pure checks on sealed historical package files for one command."""
import hashlib
import os
from pathlib import Path
import stat
from functools import wraps


def require(ok):
    if not ok:
        raise ValueError("Historical package changed")


class Package:
    def __init__(self, root, pins):
        require(root.is_absolute() and root.resolve(strict=True)==root and pins)
        self.files=[]
        self.parents=set()
        for key,digest in pins.items():
            p=root/key
            require(p.is_relative_to(root) and '..' not in p.parts and p.resolve(strict=True)==p)
            self.files.append((p,digest))
            self.parents.update(p.parents)
        self.paths=tuple(self.parents)+tuple(p for p,_ in self.files)
        self.pid=os.getpid()
        self.seal=self.stamps()
        for p,digest in self.files:
            require(hashlib.sha256(p.read_bytes()).hexdigest()==digest)
        self.confirm()

    def stamps(self):
        out=[]
        for i,p in enumerate(self.paths):
            s=p.lstat()
            if i<len(self.parents):
                require(stat.S_ISDIR(s.st_mode))
                out.append((s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid))
            else:
                require(stat.S_ISREG(s.st_mode))
                out.append((s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_size,
                            s.st_nlink,s.st_mtime_ns,s.st_ctime_ns))
        return tuple(out)

    def confirm(self):
        require(os.getpid()==self.pid and self.stamps()==self.seal)

    def checked(self,validate):
        passed=False
        @wraps(validate)
        def once():
            nonlocal passed
            self.confirm()
            if not passed:
                require(validate() is True)
                self.confirm()
                passed=True
            return True
        return once
