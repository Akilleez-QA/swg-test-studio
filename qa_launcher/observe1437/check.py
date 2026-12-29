"""Synthetic observer checks only. No clients, services or exchange files."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from host import Window, FISH, BEAST, TABLE, JUNK, lines


def digest(data):
    return sha256(data).hexdigest()


def wire(fields):
    return '\n'.join(f'{k}={v}' for k, v in sorted(fields.items()))


class Fake:
    def __init__(self, mode):
        self.calls = []
        self.start = start = 1700000000000
        self.at = start + 100
        self.end = start + 180000
        self.g = g = dict(tester=mode[0], recipe=mode[1], scene=mode[2], actor='10',
                          attempt='a'*32, generation='b'*64, native='c'*64,
                          birth='d'*64, authority='e'*64, fresh=True, ordinary=True,
                          created=start-10, expires=self.end)
        head = '|'.join(('A766', *mode[:2], '10', g['attempt'], g['generation'], g['native'],
                         'f'*32, str(g['created']), str(start), str(self.end)))
        proof = (head + '|' + g['birth'] + '|' + g['authority']).encode()
        raw = (head + '|' + digest(proof)).encode()
        g['request'] = req = digest(raw)
        self.setup = {'creation.proof': proof, 'request.permit': raw, 'setup.used': raw}
        self.extra = {}
        self.peer = dict(actor='10', sent=True)
        if mode == FISH:
            pin = '|'.join(('A766','fishing617',req,'10',g['attempt'],g['generation'],'f'*32,str(self.end),'123')).encode()
            self.setup.update(dict.fromkeys(('fish.in','fish.out','fish.gear'),pin))
            self.setup['fish.bank']=pin+b'|11|12|3|[-5434.0,22.0,-2632.25]|0.0|21.0'
            bound = dict(subject='10', pole='11', bait='12', cast='1', sha=req, expires=str(self.end))
            self.setup['setup.json'] = self.reply('bound', wire(bound), 10)
            self.taken = dict(bound, stage='converted-delivered', marker='13', inventory='14',
                              item='15', template='sample.iff', event='false', eventConverted='false',
                              percent='30', roll='30', status='1', tableChance='94', table=TABLE,
                              original='col_sample', raw='col_sample', baseIndex='0', fishTable=TABLE,
                              pool='3', weightedIndex='2', selected='sample_corellia', returned='sample_corellia')
            self.extra['cast.json'] = self.reply('taken', wire(self.taken), 40)
            self.peer.update(end='retrieved', cast='1', item='15', parent='14', template='sample.iff',
                             new_direct_child=True)
        else:
            self.setup['read.1.json'] = self.reply('created', 'created|15|11|12|13', 5)
            for key,val in dict(site='0,-4883,-5028,1,1,0,1',gun718='existing|14',egg718='15',cd718='11',beast718='12',target718='13').items():
                self.setup['bm718.'+key]=f'{req}|10|{key}|{val}'.encode()
            self.prior = (f'718|prior|{req}|-|{start+9}|10|11|12|13|14|28|27|27|28|0|0|1.0|'
                          '0|false|0|0|3|false|1|7|100|true|false|false|-1|null|')
            self.after = (f'718|after|{req}|{digest(self.prior.encode())}|{start+30}|10|11|12|13|14|'
                          '28|27|27|28|543|543|1.0|0|false|0|0|3|false|1|7|100|true|false|true|40|10|10:40')
            self.setup['setup.json'] = self.reply('prior', self.prior, 10)
            self.post(self.after)
            self.peer.update(target='13', weapon='14', settled_death=True, credit=True, owner_damage=40)
        self.retain = True
        self.publish = True

    def post(self, after):
        self.extra['bm718.clear']=(self.g['request']+'|10|clear|'+digest(after.encode())).encode()
        release = f"released|{self.g['request']}|{digest(after.encode())}|10|11|12|13|14"
        self.extra['read.2.json'] = self.reply('after', after, 35)
        self.extra['cast.json'] = self.reply('released', release, 40)

    def reply(self, phase, text, offset, **changes):
        data = dict(status='ready', actor='10', recipe=self.g['recipe'], attempt='a'*32,
                    generation='b'*64, nonce='f'*32, request_sha=self.g['request'],
                    observed_ms=self.start + offset, phase=phase, payload=b64encode(text.encode()).decode())
        data.update(changes)
        return json.dumps(data, separators=(',', ':')).encode()

    def current(self, grant):
        if grant != self.g:
            raise ValueError('grant')
        return self.at

    def bank_snapshot(self):
        return {k:v for k,v in self.setup.items() if k!='setup.json'}

    def first_cast(self, grant, gear):
        self.calls.append('first')
        return dict(actor='10', sent=True, cast='1', pole='11', bait='12')

    def setup_snapshot(self):
        self.calls.append('setup')
        return dict(self.setup)

    def follow_first_cast(self, bound):
        self.calls.append('follow')
        return self.peer

    def retain_prior(self, files):
        self.calls.append('archive')
        return files == self.setup and self.retain

    def ordinary_combat(self, grant, ids):
        self.calls.append('combat')
        return self.peer

    def publish_once(self, initial, arm):
        self.calls.append('arm')
        self.arm = arm
        return self.publish and initial == self.setup

    def terminal_snapshot(self):
        self.calls.append('terminal')
        return {**self.setup, 'cast.arm': self.arm, 'cast.used': self.arm, **self.extra}


class Checks(unittest.TestCase):
    def reject(self, fake, forbidden=None):
        with self.assertRaises((KeyError, ValueError)):
            Window(fake.g, fake).run()
        if forbidden:
            self.assertNotIn(forbidden, fake.calls)

    def test_order_and_single_use(self):
        for mode, order, result in (
            (FISH, ['first', 'setup', 'follow', 'arm', 'terminal'], 'one-converted-delivery'),
            (BEAST, ['setup', 'archive', 'combat', 'arm', 'terminal'], 'active-side-only')):
            f = Fake(mode)
            w = Window(f.g, f)
            self.assertEqual(w.run()['status'], result)
            expected = '|'.join(('A766', f.g['request'], 'f'*32, digest(f.setup['setup.json'])))
            self.assertEqual(f.arm, expected.encode())
            with self.assertRaises(ValueError):
                w.run()
            self.assertEqual(f.calls, order)

    def test_physical(self):
        for mode,op in ((FISH,'first'),(BEAST,'combat')):
            for name in Fake(mode).setup:
                if not name.startswith(('fish.', 'bm718.')): continue
                f=Fake(mode)
                f.setup[name]+=b'!'
                self.reject(f,op)
        f=Fake(BEAST)
        f.extra['bm718.clear']+=b'!'
        self.reject(f)
        for old,new in ((b'22.0',b'nan'),(b'-5434',b'-5435'),(b'11|12',b'11|11')):
            f=Fake(FISH)
            f.setup['fish.bank']=f.setup['fish.bank'].replace(old,new)
            self.reject(f,'first')

    def test_hold(self):
        for reason in ('617-landing','718-gear','unknown-private'):
            f=Fake(FISH)
            d=json.loads(f.setup['setup.json'])
            del d['payload'], d['phase']
            d.update(status='hold',reason=reason)
            f.setup['setup.json']=json.dumps(d).encode()
            self.assertEqual(Window(f.g,f).hold(f.setup),reason if reason=='617-landing' else 'unknown')
            d['actor']='22'
            f.setup['setup.json']=json.dumps(d).encode()
            with self.assertRaises(ValueError): Window(f.g,f).hold(f.setup)

    def test_scope(self):
        for key, value in [('tester','W8'), ('ordinary',1), ('fresh',False), ('scene','tatooine'),
                           ('actor','1'), ('attempt','0'*32), ('authority','d'*64),
                           ('created',1), ('expires',1700000000100)]:
            f = Fake(FISH)
            f.g[key] = value
            self.reject(f, 'first')

    def test_holds_before_combat(self):
        for name in ('setup.used', 'creation.proof', 'request.permit', 'cast.arm'):
            f = Fake(BEAST)
            f.setup[name] = b'changed'
            self.reject(f, 'combat')
        f = Fake(BEAST)
        f.retain = False
        self.reject(f, 'combat')
        for key, val in [('status','hold'), ('actor','29'), ('nonce','b'*32), ('generation','f'*64),
                         ('attempt','d'*32), ('request_sha','a'*64), ('observed_ms',1700000000001),
                         ('observed_ms',1700000000101), ('payload','!'), ('extra',1)]:
            f = Fake(BEAST)
            f.setup['setup.json'] = f.reply('prior', f.prior, 10, **{key:val})
            self.reject(f, 'combat')
        for i, val in [(4,'1700000000011'), (5,'16'), (11,'29'), (14,'1'), (16,'nan'), (22,'true'), (23,'190')]:
            f = Fake(BEAST)
            row = f.prior.split('|')
            row[i] = val
            f.setup['setup.json'] = f.reply('prior', '|'.join(row), 10)
            self.reject(f, 'combat')

    def test_uncertain_terminal(self):
        for mode, changes in [(FISH, dict(end='unknown')), (BEAST, dict(settled_death=False)),
                              (BEAST, dict(weapon='11')), (BEAST, dict(target='12'))]:
            f = Fake(mode)
            f.peer.update(changes)
            self.reject(f, 'arm')
        f = Fake(FISH)
        f.publish = False
        w = Window(f.g, f)
        for _ in range(2):
            with self.assertRaises(ValueError):
                w.run()
        self.assertEqual(f.calls, ['first', 'setup', 'follow', 'arm'])
        for name in ('cast.used','cast.arm','setup.json','cast.json','unknown'):
            f = Fake(FISH)
            f.extra[name] = b'changed'
            self.reject(f)

    def test_nonconversion_and_map(self):
        for stage in ('armed', 'unverified', 'selection', 'delivered'):
            f = Fake(FISH)
            d = lines(json_payload(f.setup['setup.json']))
            f.peer['end'] = 'stopped'
            f.extra['cast.json'] = f.reply('taken', wire(dict(d, stage=stage)), 40)
            self.assertEqual(Window(f.g, f).run(), dict(status='partial', stage=stage))
        self.assertEqual(lines('a=b=c'), {'a':'b=c'})
        for text in ('b=a\na=b','a=b\na=c','a=b\n','a=b\r'):
            with self.assertRaises(ValueError):
                lines(text)

    def test_delivery(self):
        f = Fake(FISH)
        f.taken.update(tableChance='95', table=JUNK, original='junk', raw='junk', roll='1')
        f.extra['cast.json'] = f.reply('taken', wire(f.taken), 40)
        self.assertEqual(Window(f.g, f).run()['original'], 'junk')
        for k, v in [('pole','13'), ('roll','31'), ('event','true'), ('raw','junk'), ('table',JUNK),
                     ('weightedIndex','3'), ('cast','2'), ('returned','other'), ('item','14')]:
            f = Fake(FISH)
            f.extra['cast.json'] = f.reply('taken', wire(dict(f.taken, **{k:v})), 40)
            self.reject(f)
        for k,v in [('new_direct_child',False), ('item','55'), ('parent','33'), ('template','wrong')]:
            f = Fake(FISH)
            f.peer[k] = v
            self.reject(f)

    def test_damage_and_links(self):
        for i, v in [(3,'b'*64), (4,'1700000000036'), (14,'1086'), (15,'0'), (29,'41'), (31,'11:40')]:
            f = Fake(BEAST)
            row = f.after.split('|')
            row[i] = v
            f.post('|'.join(row))
            self.reject(f)
        for k,v in [('credit',False), ('owner_damage',41)]:
            f = Fake(BEAST)
            f.peer[k] = v
            self.reject(f)
        f = Fake(BEAST)
        del f.extra['cast.json']
        self.reject(f)


def json_payload(raw):
    from base64 import b64decode
    return b64decode(json.loads(raw)['payload']).decode()


if __name__ == '__main__':
    unittest.main()
