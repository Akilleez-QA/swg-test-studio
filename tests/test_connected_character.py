"""Synthetic Central and JVM replies. Never connects to a service."""
from dataclasses import replace
import hashlib
import math
import time
import unittest

from swg_test_studio import connected_character as cc
from swg_test_studio.shared_character import OperatorPeer


class ConnectedCharacter(unittest.TestCase):
    rows = b'4, 111, node, first\n8, 222, node, second\n'

    def observe(self, *, reply=None, after=None, live=True):
        actor = cc.Subject('100', 'Example', 'Example Name', 5, 'second')
        now = int(time.time())
        grant = cc.ReadGrant('a'*64, 'b'*64, 'c'*64, now-1, now+200, 'd'*64)
        worker_rows = iter((self.rows, self.rows if after is None else after))
        files = {}

        def create(use, kind, data):
            if (use, kind) in files:
                raise FileExistsError
            files[use, kind] = data
            return data

        def console(worker, method, use):
            self.assertEqual(worker, 8)
            if method == 'challenge':
                return f'SC1-open:{use}:{"e"*64}'.encode()
            self.assertEqual(method, 'runPermit')
            record = files[use, 'permit']
            create(use, 'spent', hashlib.sha256(record).hexdigest().encode())
            digest = hashlib.sha256(record.splitlines()[0]).hexdigest()
            return (f'SC1-connected:{digest}:second:object/creature/player/human_male.iff:'
                    f'medic_1a:32:155:222:12345:ground:1.25:4:-3:90:1.2').encode() if reply is None else reply

        def permit(subject, auth, route, payload):
            self.assertEqual((subject, auth), (actor, grant))
            self.assertEqual(route.pid, 222)
            fields = payload.split(b':')
            self.assertEqual(len(fields), 28)
            self.assertEqual(fields[3], b'observe')
            self.assertEqual(fields[25], b'8')
            self.assertNotIn(b'Example', payload)
            return True

        return cc.observe_connected(OperatorPeer(create, lambda u, k: files[u, k], console),
                                    actor, grant, workers=lambda: next(worker_rows),
                                    current=lambda a, g: live, authorize_once=permit,
                                    signer=lambda msg: b'x'*256)

    def test_authoritative_route_and_ground(self):
        self.assertEqual(cc.route(b'2, 0, , \n'+self.rows, 'second').gameProcessId, 8)
        result = self.observe()
        self.assertEqual((result.gameProcessId, result.pid, result.started_ms), (8, 222, 12345))
        self.assertEqual((result.level, result.roadmap, result.login), (32, 'medic_1a', 155))
        self.assertAlmostEqual(result.yaw, math.pi/2)
        with self.assertRaises(ValueError):
            cc.movement_pose(result, '100', 'terrain/second.trn', 11, confirmed=lambda *args: False)
        pose = cc.movement_pose(result, '100', 'terrain/second.trn', 11, confirmed=lambda *args: True)
        self.assertEqual(pose['position'], [1.25, 4, -3])
        with self.assertRaises(ValueError):
            cc.movement_pose(replace(result, position=None), '100', 'terrain/second.trn', 11,
                             confirmed=lambda *args: True)

    def test_fail_closed(self):
        for rows in [b'', self.rows+b'9, 333, node, second\n', self.rows+b'bad row\n',
                     self.rows[:-1], self.rows.replace(b'\n', b'\r\n'),
                     self.rows.replace(b'node', b'x'*250), self.rows+b'9, 0, node, second\n',
                     self.rows+b'8, 333, node, first\n', self.rows.replace(b'222', b'0'), self.rows.replace(b'second', b'other')]:
            with self.assertRaises(ValueError):
                cc.route(rows, 'second')
        for change in [dict(live=False), dict(reply=b'SC1-denied'),
                       dict(after=self.rows.replace(b'222', b'223')),
                       dict(after=self.rows.replace(b'node', b'other'))]:
            with self.assertRaises(ValueError):
                self.observe(**change)
