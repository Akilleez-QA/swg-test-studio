"""No connections. Test the settings boundary in a private temporary directory."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from local_settings import stage_settings as stage, HERE
from pair_settings import load

def check(config):
    cfg, _ = load(config)
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp).resolve()
        local = folder/'pair.local.json'
        def write(data):
            local.write_bytes(data)
            local.chmod(0o600)
        def reject():
            try:
                stage(folder/'invalid', config=local)
            except (ValueError, OSError):
                assert not (folder/'invalid').exists()
                return
            raise AssertionError('invalid configuration accepted')
        reject()
        for delta in ({'host':'example.org'}, {'worldPorts':[]}, {'loginPort':False},
                      {'workerGraceMs':0}, {'parentGraceMs':1}, {'logoutMs':100},
                      {'clientRoot':'relative'}, {'extra':True},
                      {'serverTable':cfg['clientTable']}):
            write(json.dumps(dict(cfg,**delta)).encode())
            reject()
        write(b'{"host":"x","host":"x"}')
        reject()
        write(config.read_bytes())
        local.chmod(0o644)
        reject()
        local.chmod(0o600)
        out=folder/'staged'
        stage(out,config=local)
        assert all(p.stat().st_mode & 0o777 == 0o600 for p in out.iterdir())
        for p in out.glob('*.py'):
            compile(p.read_bytes(),p.name,'exec')
        for p in out.glob('*.mjs'):
            subprocess.run(['node','--check',p.name],cwd=out,check=True)
        node = ['node','--input-type=module','-e',"""
import {ready, settings, verifySource, settle} from './pair_policy.mjs'
import assert from 'node:assert/strict'
const cfg = settings()
const pages = {blocked:()=>false, pending:()=>false, settling:()=>false}
assert.equal(ready(pages),true)
assert.equal(ready({...pages,blocked:()=>true}),false)
assert.equal(ready({...pages,settling:()=>true}),false)
assert.equal(ready({...pages,pending:()=>true,diagnostic:()=>null}),false)
const reminder = {...pages,pending:()=>true,diagnostic:()=>({known:true})}
assert.equal(ready(reminder),false)
assert.equal(ready(reminder, d => d.known), true)
assert.equal(ready({...reminder,blocked:()=>true}, () => true),false)
verifySource({root:cfg.clientRoot,client:cfg.clientTable,server:cfg.serverTable})
assert.throws(()=>verifySource({}))
const fail = async () => {throw Error('original')}
const cleanup = async () => {throw Error('cleanup')}
await assert.rejects(settle(fail,cleanup),/original/)
await assert.rejects(settle(async()=>true,cleanup),/cleanup/)
"""]
        py = [sys.executable,'-B','-c',"""
from pair_settings import runtime,Path
assert runtime(Path.cwd()) == %d
""" % (cfg['logoutMs']+cfg['workerGraceMs']+cfg['parentGraceMs'])]
        for cmd in (node,py):
            subprocess.run(cmd,cwd=out,check=True)
        write(local.read_bytes()+b' ')
        for cmd in (node,py):
            assert subprocess.run(cmd,cwd=out,stderr=subprocess.DEVNULL).returncode != 0
    print('PASS private settings, paired readiness, cleanup precedence and configuration drift')

if __name__ == '__main__':
    check(Path(sys.argv[1]).absolute() if len(sys.argv)>1 else HERE/'pair.local.json')
