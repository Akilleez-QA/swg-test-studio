"""Offline operator contract. No accounts, server connections or gameplay."""
import hashlib
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from swg_test_studio import shared_character as sc


class SharedCharacter(unittest.TestCase):
    def setUp(self):
        now = int(time.time())
        self.scope = sc.Scope('a'*64, 'b'*64, 'c'*64, 3, now-1, now+120, 'd'*64)
        self.actor = sc.Registered('99', 'Example', 'Example', 7, 'object/creature/player/human_male.iff',
                                   'sample', 'medic_1a', 12)
        self.settings = sc.Settings(level=22)
        data = dict(species={'human': ['male']}, levels=list(range(1, 91)),
                    professions={'medic': dict(roadmap='medic_1a', skill='start')},
                    skill_trees={'politician': ['first', 'second']}, gcw_ranks={})
        loader = patch.object(sc, 'catalog', return_value=data)
        loader.start()
        self.addCleanup(loader.stop)

    def test_resolution(self):
        plan = sc.resolve('.', self.actor, sc.Settings(profession='Politician'))
        self.assertEqual((plan['level'], plan['roadmap'], plan['skills']), (12, 'medic_1a', ['first', 'second']))
        for change in [dict(level=0), dict(level=11), dict(level=91), dict(sex='female'),
                       dict(profession='spy'), dict(species='other'), dict(gcw_rank='general')]:
            with self.assertRaises(ValueError):
                sc.resolve('.', self.actor, sc.Settings(**change))

    def test_typed_lifecycle(self):
        def request(scope, action, previous=None):
            return sc.envelope('.', self.actor, self.settings, scope, action, previous)
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp).resolve()
            def one(scope, action, previous, login, level, ready):
                raw = request(scope, action, previous)
                def peer(console, worker, method, use):
                    if method == 'challenge':
                        return ('SC1-open:'+use+':'+'e'*64).encode()
                    self.assertEqual(method, 'runPermit')
                    record = (directory/(use+'.permit')).read_bytes()
                    sc._exclusive(directory, use+'.spent', hashlib.sha256(record).hexdigest().encode())
                    return f'SC1:{hashlib.sha256(data).hexdigest()}:{login}:{level}:none:0:{"f"*64}:{ready}'.encode()
                with patch.object(sc, '_call', peer):
                    data = sc.challenge(None, raw, lambda p: p == raw)
                    args = ('.', self.actor, self.settings, scope, action, previous)
                    signature = sc.sign(*args, data, lambda *a: True, lambda p: b'x'*256)
                    with self.assertRaises(ValueError):
                        sc.sign(*args, data, lambda *a: False, None)
                    obs = sc.execute(directory, None, data, signature, lambda p: p == data)
                    with self.assertRaises(FileExistsError):
                        sc.revoke(directory, scope.use)
                    return obs
            before = one(self.scope, 'baseline', None, 100, 12, 0)
            after = one(replace(self.scope, use='1'*64), 'apply', before, 100, 22, 1)
            with self.assertRaises(ValueError):
                request(self.scope, 'verify', after)
            new = replace(self.scope, use='2'*64, session='3'*64)
            with self.assertRaises(ValueError):
                request(new, 'apply', before)
            self.assertTrue(one(new, 'verify', after, 101, 22, 1).satisfied)

    def test_withdraw_original_challenge(self):
        for nonce in ('e'*64, 'f'*64):
            raw = sc.envelope('.', self.actor, self.settings, self.scope, 'baseline')
            challenged = raw+b':'+b'e'*64
            result = f'SC1-withdrawn:{self.scope.use}:{sc.digest(nonce)}'.encode()
            with tempfile.TemporaryDirectory() as temp, patch.object(sc, '_call', return_value=result):
                directory = Path(temp).resolve()
                if nonce == 'e'*64:
                    sc.withdraw(directory, None, self.scope, challenged)
                else:
                    with self.assertRaises(ValueError):
                        sc.withdraw(directory, None, self.scope, challenged)
                self.assertEqual((directory/(self.scope.use+'.spent')).read_bytes(), b'revoked')

    def test_external_peer(self):
        files = {}
        checks = []
        nonce = 'f'*64
        def create(use, kind, data):
            if (use, kind) in files:
                raise FileExistsError
            files[use, kind] = data
            return files[use, kind]

        def console(worker, method, use):
            self.assertEqual(worker, self.scope.worker)
            if method == 'challenge':
                return f'SC1-open:{use}:{nonce}'.encode()
            if method == 'withdraw':
                return f'SC1-withdrawn:{use}:{sc.digest(nonce)}'.encode()
            self.assertEqual(method, 'runPermit')
            permit = files[use, 'permit']
            create(use, 'spent', hashlib.sha256(permit).hexdigest().encode())
            digest = hashlib.sha256(permit.splitlines()[0]).hexdigest()
            return f'SC1:{digest}:100:12:none:0:{"a"*64}:0'.encode()

        peer = sc.OperatorPeer(create, lambda use, kind: files[use, kind], console)
        raw = sc.envelope('.', self.actor, self.settings, self.scope, 'baseline')
        challenged = peer.challenge(raw, lambda p: p == raw)
        obs = peer.execute(challenged, b'x'*256, lambda p: checks.append(p) is None)
        self.assertEqual(checks, [challenged]*3)
        self.assertFalse(obs.satisfied)
        with self.assertRaises(ValueError):
            peer.execute(challenged, b'x'*256, lambda p: True)
        scope = replace(self.scope, use='1'*64)
        raw = sc.envelope('.', self.actor, self.settings, scope, 'baseline')
        peer.challenge(raw, lambda p: True)
        self.assertTrue(peer.withdraw(scope))
        self.assertEqual(files[scope.use, 'spent'], b'revoked')
        with self.assertRaises(ValueError):
            peer.withdraw(scope)
        peer = sc.OperatorPeer(lambda *args: b'torn', None, console)
        raw = sc.envelope('.', self.actor, self.settings, replace(scope, use='2'*64), 'baseline')
        with self.assertRaises(ValueError):
            peer.execute(peer.challenge(raw, lambda p: True), b'x'*256, lambda p: True)
