"""Private child of the authenticated foreground pair owner. Never a listener."""
from pathlib import Path
import os,subprocess,json,select
from admission1628 import require,ERR,qtime,wire,CASE,q
from protected1656 import Protected
from private1613 import PrivateOriginals
from service1663 import Connection
from swg_test_studio import parity
from journal1595 import originals
from saved1574 import resolver
import result1554

_SCRIPT="""
import {worker1663} from './worker1663.mjs'
import {createInterface} from 'node:readline'
const stream=createInterface({input:process.stdin,crlfDelay:Infinity})
const send=m=>process.stdout.write(JSON.stringify(m)+'\\n')
let receive,stop,started=false
const pipe={send,listen(fn,end){receive=fn;stop=end}}
stream.once('close',()=>stop?.())
stream.on('line',s=>{
 if(s.length>1048576)throw Error('gift-length')
 const message=JSON.parse(s)
 if(started)return receive(message)
 started=true
 worker1663(message.source,message.data,pipe).catch(e=>{
   const v=String(e?.message)
   send({op:'error',code:/^(gift|owner1647|template)-[a-z0-9-]{1,50}$/.test(v)?v:'gift-worker-unknown'})
   process.exitCode=1
 }).finally(()=>{stream.close();process.stdin.destroy()})
})
"""
class Pipe:
    def __init__(self,proc):
        self.proc=proc
        self.buf=b''
    def send(self,obj):
        data=json.dumps(obj,allow_nan=False,separators=(',',':')).encode()+b'\n'
        require(len(data)<=1048576,ERR)
        self.proc.stdin.write(data)
        self.proc.stdin.flush()
    def read(self,deadline):
        while b'\n' not in self.buf:
            wait=(deadline-qtime())/1000
            require(wait>0 and select.select([self.proc.stdout],[],[],wait)[0], 'gift-worker-deadline')
            data=os.read(self.proc.stdout.fileno(),65536)
            if not data:
                require(not self.buf,ERR)
                raise EOFError()
            self.buf+=data
            require(len(self.buf)<=1114112,ERR)
        row,self.buf=self.buf.split(b'\n',1)
        require(len(row)<=1048576,ERR)
        m=json.loads(row,object_pairs_hook=wire.unique)
        require(type(m) is dict and type(m.get('op')) is str,ERR)
        return m

class Worker:
    def __init__(self,ctx,source):
        self.ctx,self.source=ctx,dict(source)
        self.used=False
        self.result=None
        self.issue=None
        self.stage='entry'
        self.exit=None
    def __call__(self,bundle,register_finish):
        require(not self.used and self.ctx[1]=='W8' and
                Path(self.source['root'])==bundle['library'] and self.source['hashes']==parity.HASHES,ERR)
        self.used=True
        node=parity.runtime()
        fd=os.open(bundle['directory'],os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            store=PrivateOriginals(fd,bundle['job']['attempt'])
            p=Protected(self.ctx,bundle,store)
            self.stage='originals'
            data=p.begin()
            register_finish(self.finish)
            self.stage='process'
            proc=subprocess.Popen([node,'--input-type=module','-e',_SCRIPT],env={},
                cwd=Path(__file__).resolve().parent,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,close_fds=True)
            pipe=Pipe(proc)
            self.conn=c=Connection(p,proc,pipe.send,pipe.read)
            try:
                pipe.send(dict(source=self.source,data=data))
                self.stage='two-world-baselines'
                while True:
                    try:m=pipe.read((p.end+36000) if c.result or c.closes or c.baseline else p.end)
                    except EOFError:break
                    if m['op']=='error':
                        self.issue=m['code']
                        raise ValueError(ERR)
                    if m['op']=='issue-close':
                        self.issue=self.issue or 'gift-leave'
                        continue
                    if m['op'] in ('reserve','commit','arm','issue'):
                        self.stage=m['op']+'-'+m['payload']['request']['kind']
                    c.handle(m)
                    if c.baseline:
                        self.issue='gift-start-'+c.baseline['lane']+'-'+c.baseline['field']
                    if c.result is not None:self.stage='ordinary-exit'
            finally:
                if proc.poll() is None:
                    try:pipe.send(dict(op='stop'))
                    except BrokenPipeError:pass
                try:
                    limit=qtime()+36000
                    while proc.poll() is None or pipe.buf:
                        m=pipe.read(limit)
                        if m['op']=='close':c.closed(m)
                        elif m['op']=='baseline':c.handle(m)
                        elif m['op']=='error':self.issue=m['code']
                except (EOFError,ValueError):pass
                try:proc.wait(timeout=3)
                except subprocess.TimeoutExpired:pass
                self.exit=c.finish() if p.bound else None
                if proc.poll() is not None:
                    proc.stdin.close()
                    proc.stdout.close()
                if p.bound and c.result:
                    g=p.bound['grant']
                    with q.transaction(*self.ctx) as (_,state):
                        job=q._current(self.ctx,state,CASE,g['attempt'])
                        require(job['driver_owner']==bundle['owner'] and bundle['guard'].checked(job),ERR)
                        rows=originals(job,g,store) if job.get('gift1595') else []
                        host=c.result['host']
                        self.result=result1554.result(job,g,host,verify_saved=resolver(job,g,rows,host))
            require(self.result is not None,ERR)
            return self.result
        finally:
            os.close(fd)
    def finish(self):
        require(self.exit is not None,ERR)
        return self.exit
