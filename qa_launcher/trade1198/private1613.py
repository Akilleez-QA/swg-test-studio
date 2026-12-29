"""One authenticated attempt directory supplied by the paired supervisor."""
import base64
import json
import os
import re
import stat

LIMIT = 1024 * 1024

def check(valid):
    if not valid:
        raise ValueError("pair-original-storage")

def marshal(value):
    if type(value) is bytes:
        return {"$bytes":base64.b64encode(value).decode("ascii")}
    if type(value) is dict:
        check(all(type(k) is str and not k.startswith("$") for k in value))
        return {k:marshal(v) for k,v in value.items()}
    if type(value) is list:
        return [marshal(v) for v in value]
    check(type(value) in (int,float,bool,str,type(None)))
    return value

def decode(fields):
    value=dict(fields)
    check(len(fields)==len(value))
    if "$bytes" in value:
        check(len(value)==1 and type(value["$bytes"]) is str)
        return base64.b64decode(value["$bytes"],validate=True)
    return value

def canonical(value):
    return json.dumps(marshal(value),sort_keys=True,allow_nan=False,separators=(",",":")).encode("ascii")+b"\n"

class PrivateOriginals:
    """Borrow a trusted directory descriptor. Admission owns its lifetime."""
    def __init__(self,fd,attempt):
        check(type(attempt) is str and re.fullmatch("[0-9a-f]{32}",attempt))
        self.fd,self.attempt,self.identity=fd,attempt,os.fstat(fd)

    def _leaf(self,attempt,n):
        st=os.fstat(self.fd)
        check(attempt==self.attempt and type(n) is int and 1<=n<=37 and
              os.path.samestat(st,self.identity) and stat.S_ISDIR(st.st_mode) and
              st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o700)
        return f"pair-{attempt}-{n:02d}.json"

    def put_once(self,attempt,n,record):
        name=self._leaf(attempt,n)
        raw=canonical(record)
        check(len(raw)<=LIMIT)
        with os.fdopen(os.open(name,os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_WRONLY,
                              0o600,dir_fd=self.fd),"wb") as f:
            check(f.write(raw)==len(raw))
            f.flush()
            os.fsync(f.fileno())
        os.fsync(self.fd)
        check(self.read(attempt,n)==record)

    def read(self,attempt,n):
        name=self._leaf(attempt,n)
        with os.fdopen(os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=self.fd),"rb") as f:
            st=os.fstat(f.fileno())
            check(stat.S_ISREG(st.st_mode) and st.st_uid==os.geteuid() and st.st_nlink==1
                  and stat.S_IMODE(st.st_mode)==0o600 and 0<st.st_size<=LIMIT)
            raw=f.read(LIMIT+1)
            end=os.stat(name,dir_fd=self.fd,follow_symlinks=False)
            check(os.path.samestat(st,end) and len(raw)==st.st_size==end.st_size and
                  st.st_ctime_ns==end.st_ctime_ns and st.st_mtime_ns==end.st_mtime_ns)
        record=json.loads(raw,object_pairs_hook=decode)
        check(type(record) is dict and canonical(record)==raw)
        return record
