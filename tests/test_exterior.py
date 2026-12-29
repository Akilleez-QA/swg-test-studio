"""In-memory signed-boundary simulation. No game or service access."""
import base64
import hashlib
import math
import time
import unittest
from dataclasses import replace

from swg_test_studio import connected_character as cc, exterior as ex


class ExteriorChecks(unittest.TestCase):
    def setUp(self):
        self.actor = cc.Subject('101', 'Example', 'Example Name', 31, 'first')
        self.rows = b'1, 11, host, first\n2, 12, host, second\n'
        self.files = {}
        self.sent = []
        self.position, self.yaw = (1., 2., 3.), math.pi/2
        self.hit, self.wet, self.live, self.event = False, False, True, False
        self.count = 0
        self.dest = ex.Point('second', 2., 3., 4., .25)
        self.app = ex.Exterior(self.actor, 'c'*64, deployment='a'*64, assignment='b'*64,
                               create=self.create,
                               read=lambda u,k:self.files[u,k], console=self.console,
                               workers=lambda:self.rows, observe=self.observe,
                               current=lambda *args:self.live, grant=self.grant,
                               authorize_once=lambda a,g,w,p,o,s:p.split(b':')[3] == g.purpose.encode(),
                               signer=lambda _:b'x'*256, safe=lambda *args:True,
                               arrived=lambda _:self.event)

    def identity(self):
        now = int(time.time())
        return cc.ReadGrant('a'*64, 'b'*64, 'd'*64, now-1, now+120, f'{self.count:064x}')

    def grant(self, subject, purpose, point, origin):
        self.count += 1
        return ex.ExteriorGrant(**vars(self.identity()), purpose=purpose)

    def observe(self, subject):
        worker = cc.route(self.rows, subject.scene)
        raw = cc._request(subject, self.identity(), worker)+b':'+b'e'*64
        response = (f'SC1-connected:{hashlib.sha256(raw).hexdigest()}:{subject.scene}:'
                    f'object/creature/player/human_male.iff:medic_1a:32:155:{worker.pid}:123:ground:'
                    +':'.join(map(str, self.position))+f':{math.degrees(self.yaw)}:0')
        return cc.parse_connected(raw, response.encode())

    def create(self, use, kind, data):
        self.assertNotIn((use,kind), self.files)
        self.files[use,kind] = data
        return data

    def console(self, worker, method, use):
        if method == 'challenge':
            return f'SC1-open:{use}:{"e"*64}'.encode()
        self.assertEqual(method, 'runPermit')
        record = self.files[use,'permit']
        self.create(use, 'spent', hashlib.sha256(record).hexdigest().encode())
        raw = record.splitlines()[0]
        fields = raw.decode().split(':')
        self.assertEqual(len(fields), 28)
        self.assertEqual(int(fields[25]), worker)
        self.sent.append((worker,fields[3]))
        result = 'requested'
        if fields[3] == 'survey':
            sight = 'true' if fields[13] == fields[18] else '-'
            region = base64.b64encode(b'outside').decode()
            actor = '.2,0,-' if sight == 'true' else '-'
            result = (f'123:2:{str(self.hit).lower()}:{str(self.wet).lower()}:{sight}:{region}'
                      f':F2:2,2,2,2,2,2,2,2,2:{int(self.hit)}0000:0,0:{actor}')
        return f'EX1:{hashlib.sha256(raw).hexdigest()}:{result}'.encode()

    def test_separate_measurement_and_restoration(self):
        origin = self.app.capture(.25)
        self.assertEqual(origin.field.regions, ('outside',))
        self.assertEqual(origin.field.height,2)
        self.assertEqual(origin.field.clearance.max_radial_grade,0)
        self.assertIsNone(origin.field.clearance.stopped)
        self.assertIsNone(origin.field.clearance.loaded_coverage)
        self.assertTrue(origin.field.sight)
        outbound = self.app.move(origin, self.dest)
        self.assertEqual(self.sent, [(1,'survey'), (2,'survey'), (1,'outbound')])
        with self.assertRaises(ValueError):
            self.app.confirm(outbound)
        self.event = True
        with self.assertRaises(ValueError):
            self.app.confirm(outbound)
        self.position = self.dest.xyz
        self.app.observe = lambda actor:replace(self.observe(actor),subject='0'*64)
        with self.assertRaises(ValueError):
            self.app.confirm(outbound)
        self.app.observe = self.observe
        self.assertEqual(self.app.confirm(outbound).scene,'second')
        back = self.app.restore(origin, 'second')
        self.position, self.yaw = origin.measured.position, 0.
        with self.assertRaises(ValueError):
            self.app.confirm(back)
        face = self.app.restore_heading(back)
        self.yaw = origin.measured.yaw
        self.assertEqual(self.app.confirm(face),origin.measured)
        self.assertEqual(self.sent[-3:], [(1,'survey'), (2,'return'), (1,'heading')])

    def test_guards(self):
        origin = self.app.capture(.25)
        self.hit = True
        with self.assertRaises(ValueError):
            self.app.move(origin, self.dest)
        self.hit, self.wet = False, True
        with self.assertRaises(ValueError):
            self.app.move(origin, self.dest)
        self.wet = False
        with self.assertRaises(ValueError):
            self.app.restore(replace(origin, galaxy='f'*64), 'second')
        self.app.grant = lambda *args:self.identity()
        with self.assertRaises(ValueError):
            self.app.move(origin, self.dest)
        self.assertTrue(all(kind == 'survey' for _,kind in self.sent))

    def test_clearance(self):
        def parse(data):
            return ex._facts(self.dest, cc.route(self.rows,'second'),data,b'proof',200)
        legacy = parse(b'123:-:false:false:true:-')
        self.assertIsNone(legacy.sight)
        self.assertIsNone(legacy.clearance)
        raw = b'123:3:false:false:-:-:F2:3,3.25,3,3,3,3,3,3,3:00010:1,2:.5,0,1'
        f = parse(raw)
        self.assertEqual(f.clearance.max_radial_grade,1)
        self.assertEqual(f.clearance.nearby_overlaps,1)
        self.assertFalse(f.clearance.stopped)
        self.assertIsNone(f.regions)
        with self.assertRaises(ValueError):
            self.app._check(f)
        self.assertIsNone(parse(raw.replace(b'3.25', b'-')).clearance.max_radial_grade)
        for bad in [raw.replace(b'3.25', b'0'), raw.replace(b'00010', b'10010'),
                    raw.replace(b'3.25', b'nan')]:
            with self.assertRaises(ValueError):
                parse(bad)
