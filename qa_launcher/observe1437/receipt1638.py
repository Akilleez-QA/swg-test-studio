"""Passive beast718 adapter. Import beside trusted E1464 host.py and pair718.py."""
import json
import re
from host718 import Window, BEAST, ARM, BASE, CUSTODY, REASONS, before, custody, compare, sha, need, obj, pairs, numbers

from pins1638 import GEN,AUTO,PLAYER,NATIVE
FIRST=BASE|CUSTODY|{'read.1.json'}
FINAL=FIRST|ARM|{'read.2.json','bm718.clear'}

def exact(files,allowed):
    need(set(files)<=allowed)
    out={}
    for k,v in files.items():
        if type(v) is str:v=v.encode('ascii')
        need(type(v) is bytes and v.isascii() and 0<len(v)<=2048)
        out[k]=v
    return out

class Receipts:
    """Caller verifies original exclusive signed lane, maps and peer. Never sends or writes."""
    def __init__(self,g,host,*,auto766,player_utility):
        need((g['generation'],g['native'],auto766,player_utility)==(GEN,NATIVE,AUTO,PLAYER))
        self.w=Window(g,host)
        need(self.w.mode==BEAST)
        self.closed=False
        self.last='bound'
        self.answer=dict(status='hold',fixture_absent=None,paired_xp=None,owner_damage=None,
                         equipment=None,reason=None)
    def _hold(self,raw):
        w=self.w
        d=json.loads(raw.decode('ascii'),object_pairs_hook=pairs)
        if d.get('status')!='hold':return
        at=d.pop('observed_ms')
        reason=d.pop('reason')
        g=w.g
        need(type(at) is int and w.last<=at<=w.now<w.end and d==dict(status='hold',
            actor=g['actor'],recipe='beast718',attempt=g['attempt'],generation=GEN,
            nonce=w.nonce,request_sha=g['request']))
        self.answer['reason']=reason if type(reason) is str and reason.startswith('718-') and reason in REASONS else 'unknown'
        raise ValueError('bound hold')
    def _setup(self,files):
        w=self.w
        w.check()
        f=exact(files,FIRST)
        w.permit(f)
        self.last='setup-used'
        g=w.g
        # Partial custody records precede tagging. They prove records only.
        self.answer['ledger_through']=None
        seen={g['actor']}
        for key in ('site','gun718','egg718','cd718','beast718','target718'):
            name='bm718.'+key
            if name not in f:break
            prefix=(g['request']+'|'+g['actor']+'|'+key+'|').encode()
            need(f[name].startswith(prefix) and len(f[name])<=len(prefix)+200)
            part=f[name][len(prefix):].decode('ascii')
            if key=='site':
                row=part.split(',')
                need(row[:3]==['0','-4883','-5028'])
                x,y,d,z=numbers(row[3:])
                need(0<=d<.4 and abs(abs(x-y)-d)<.001 and abs(x-y)<.4 and abs(x-z)<.4)
            else:
                if key=='gun718' and part.startswith('existing|'):part=part[9:]
                need(obj(part) and part not in seen)
                seen.add(part)
            self.answer['ledger_through']=key
        if 'read.1.json' not in f:
            if 'setup.json' in f:self._hold(f['setup.json'])
            raise ValueError('missing creation')
        self.created=w.read(f['read.1.json'],'created')
        tag,egg,device,beast,target=self.created.split('|')
        need(tag=='created')
        gun=f['bm718.gun718'].decode('ascii').split('|')[-1]
        ids=(g['actor'],device,beast,target,gun)
        need(len(set((*ids,egg)))==6 and all(obj(x) for x in (*ids,egg)))
        custody(f,g,ids,egg)
        self.answer['equipment']='existing' if b'|existing|' in f['bm718.gun718'] else 'issued'
        self.last='created'
        created_at=w.last
        self._hold(f['setup.json'])
        self.prior=w.read(f['setup.json'],'prior')
        need(before(g,self.created,self.prior,created_at,w.last)==ids)
        need(set(f)==FIRST)
        prior_at=w.last
        w.open(f)
        w.last=prior_at
        self.ids=ids
        self.last='prior'
    def setup(self,files):
        need(not self.closed and self.last=='bound')
        try:
            self._setup(files)
            return self.ids   # private only, same tuple as Window.before
        except Exception:
            self.closed=True
            raise ValueError('beast718 setup hold') from None
    def stop(self):
        self.closed=True
        return dict(self.answer,last=self.last)
    def finish(self,files,peer):
        need(not self.closed and self.last=='prior')
        self.closed=True
        try:
            self._finish(files,peer)
        except Exception:
            self.answer['status']='hold'
        return self.stop()
    def _finish(self,files,peer):
        w=self.w
        w.check()
        need(w.now<w.end)
        f=exact(files,FINAL)
        need(all(f[k]==v for k,v in w.initial.items()))
        p,cd,b,t,gun=self.ids
        need(peer['actor']==p and peer['target']==t and peer['weapon']==gun and peer['sent'] is True)
        self.last='sent'
        need(peer['settled_death'] is True)
        self.last='settled-death'
        need(f['cast.arm']==w.arm)
        self.last='armed'
        if 'cast.used' not in f and 'cast.json' in f:self._hold(f['cast.json'])
        need(f['cast.used']==w.arm)
        self.last='consumed'
        if 'read.2.json' not in f and 'cast.json' in f:self._hold(f['cast.json'])
        prior_at=w.last
        after=w.read(f['read.2.json'],'after')
        a=after.split('|')
        need(len(a)==32 and a[:4]==['718','after',w.g['request'],sha(self.prior.encode())]
             and prior_at<=int(a[4])<=w.last and int(a[4])>int(self.prior.split('|')[4])
             and tuple(a[5:10])==self.ids and a[10:14]==['28','27','27','28'])
        need(all(re.fullmatch('0|[1-9][0-9]{0,9}',x) and int(x)<2**31 for x in a[14:16]))
        self.answer['paired_xp']=dict(beast=[0,int(a[14])],device=[0,int(a[15])])
        self.last='after'
        post=sha(after.encode())
        if 'bm718.clear' not in f and 'cast.json' in f:self._hold(f['cast.json'])
        need(f['bm718.clear']==f"{w.g['request']}|{p}|clear|{post}".encode())
        self.last='clear-record'
        self._hold(f['cast.json'])
        released=w.read(f['cast.json'],'released')
        need(set(f)==FINAL and released.split('|')==['released',w.g['request'],post,*self.ids])
        self.answer['fixture_absent']=True
        self.last='released'
        out=compare(w.g['request'],p,w.start,w.end,self.created,self.prior,after,released)
        need(peer['credit'] is True and type(peer['owner_damage']) is int and peer['owner_damage']==out['owner_damage'])
        self.answer.update(status='active-side-only',delta=out['delta'],owner_damage=out['owner_damage'],
                           multiplier=int(a[21]),loyalty=out['loyalty'])
