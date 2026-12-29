"""Successor W8 pre-arm evidence only. Install the child restriction once at packaging."""
import fresh_exchange as x
import credit1632
import pins1638 as pins
from receipt1638 import Receipts, FIRST, FINAL, exact
from hashlib import sha256


def validate(t,p,b):
    pins.current()
    x._check(type(t) is dict and set(t)==x._TICKET and type(p) is dict
             and set(p)=={'username','characterId','scene'} and type(b) is dict and set(b)==x._BIRTH)
    x._check((t['id'],t['tester'],t['recipe'],t['generation'])==('P20-718','W8','beast718',pins.GEN)
             and (t['setup'],t['build'])==(pins.SETUP,pins.NATIVE))
    plan=dict(recipe='beast718',tester='W8',scene='tatooine',setup=dict(profession=None))
    return x._validate_owner(t,p,b,plan,None)


def compose(child):
    pins.current()
    guard='    if recipe in ("smuggler687","hunt79"):\n        _need(permit.split'
    seam='    if recipe in ("smuggler687","hunt79"):\n        return channel1077'
    x._check(child.count(guard)==child.count(seam)==1 and 'beast718' not in child)
    bound='''    if recipe=="beast718":
        f=permit.split("|")
        _need(len(f)==12 and f[:4]==["A766","W8","beast718",actor] and f[5]==target["generation"]==GEN718
              and f[6]==NATIVE718 and proof.split("|")[:11]==f[:11] and len(proof.split("|"))==13
              and hashlib.sha256(proof.encode("ascii")).hexdigest()==f[11]
              and type(serial) is int and serial==0 and last is None and arm is None and (
              phase=="setup" and op in ("begin","poll") and prior is None or
              phase=="credit1632" and op=="poll" and binding and type(prior) is str and re.fullmatch("[a-f0-9]{64}",prior)))
'''
    bound=bound.replace('GEN718',repr(pins.GEN)).replace('NATIVE718',repr(pins.NATIVE))
    read='''    if recipe=="beast718":
        if op=="begin":return [stamp,None,False]
        credit=phase=="credit1632"
        originals=FIRST718
        names=set(os.listdir(inner))
        if credit:
            _need(names==originals or names==originals|{"read.3.json"})
        else:
            _need(initial<=names<=originals)
            if "setup.json" not in names:return [stamp,None,"setup.used" in names]
        ready=incoming("setup.json")
        extra=incoming("read.3.json") if credit and "read.3.json" in names else None
        rows={k:_read(inner,k) for k in names}
        _need(ready and ready==rows["setup.json"][0] and rows["setup.used"][0]==permit
              and rows["request.permit"][0]==permit and rows["creation.proof"][0]==proof
              and identity()==stamp and int(time.time()*1000)<cutoff
              and all(v and len(v)<=2048 and version==_file(os.stat(k,dir_fd=inner,follow_symlinks=False))
                for k,(v,version) in rows.items()))
        seal=hashlib.sha256(json.dumps({k:rows[k] for k in names if k in originals},
            sort_keys=True,separators=(",",":")).encode("ascii")).hexdigest()
        endnames=set(os.listdir(inner))
        if credit:
            _need(seal==prior and (endnames==names or names==originals and endnames==originals|{"read.3.json"}))
            if "read.3.json" not in names:return [stamp,None,True]
            _need(extra and extra==rows["read.3.json"][0])
        else:_need(endnames==names)
        return [stamp,json.dumps([seal,{k:v for k,(v,_) in rows.items()}],separators=(",",":")),True]
'''
    return child.replace(guard,bound+'    el'+guard[4:]).replace(seam,read.replace(
        'FIRST718','set('+repr(sorted(FIRST))+')')+seam)


class Exchange(x.Exchange):
    validate=staticmethod(validate)

    def current(self,grant):
        pins.current()
        x._check(self._current()==self._target and grant==self.grant)
        return x._ms()

    def _await(self,phase,earliest,closed=None):
        x._check(phase=='setup' and earliest==self._start and closed is None)
        pins.current()
        t=self._ticket
        self.grant=dict(tester=t['tester'],recipe=t['recipe'],scene='tatooine',actor=self._actor,
            ordinary=True,fresh=True,generation=t['generation'],native=t['build'],attempt=t['attempt'],
            request=self.request_sha,birth=self._creation_sha,authority=t['authorization_sha'],
            created=self._created,expires=self._end)
        self.receipts=Receipts(self.grant,self,auto766=pins.AUTO,player_utility=pins.PLAYER)
        self.hold='setup-pending'
        while x._ms()<self._end:
            raw,used=self._call('poll','setup')
            if raw is not None:
                x._check(used)
                self.hold='setup-unverified'
                seal,files=x.loads(raw,max_bytes=16384)
                x._check(x._hex(seal))
                ids=self.receipts.setup(files)
                self.setup_sha=x._sha(files['setup.json'])
                self._prior=seal
                self.hold='718-credit-pending'
                self._phase='credit1632'
                return dict(grant=dict(self.grant),ids=ids,prior_sha=self.setup_sha)
            if used:self.hold='setup-consumed'
            x.time.sleep(.2)
        raise ValueError('setup expired')

    def poll_credit(self):
        """One poll. Only verified absence permits another poll in this same window."""
        with self._lock:
            x._check(self._phase=='credit1632' and self._arm is None)
            self._phase=None
            self.hold='718-credit-custody'
            self.current(self.grant)
            raw,used=self._call('poll','credit1632')
            x._check(used)
            if raw is None:
                self.hold='718-credit-pending'
                self._phase='credit1632'
                return None
            self.hold='718-credit-snapshot'
            seal,files=x.loads(raw,max_bytes=16384)
            x._check(seal==self._prior)
            snapshot=exact(files,FIRST|{'read.3.json'})
            self.credit_raw=snapshot['read.3.json']
            self.credit_sha=sha256(self.credit_raw).hexdigest()
            self.hold='718-credit-envelope'
            try:
                answer=credit1632.proof(self.receipts,snapshot)
            except ValueError as exc:
                if str(exc) in {'718-credit-'+k for k in ('scope','spent','binding','selection',
                    'credit','contested','attackers','branch','integer','window')}:
                    self.hold=str(exc)
                raise
            x._check(answer['evidence_sha']==self.credit_sha and answer['prior_sha']==self.setup_sha)
            self.current(self.grant)
            self.hold='718-witness-pending'
            self._phase='witness1638'
            return answer

    def terminal_snapshot(self,files):
        """Validate retained proof continuity only. Caller authenticates the original terminal read."""
        with self._lock:
            x._check(self._phase=='witness1638')
            self._phase=None
            self.current(self.grant)
            self.hold='718-credit-drift'
            x._check(sha256(self.credit_raw).hexdigest()==self.credit_sha)
            checked=credit1632.terminal(exact(files,FINAL|{'read.3.json'}),self.credit_raw)
            self.hold='718-terminal-unverified'
            return checked
