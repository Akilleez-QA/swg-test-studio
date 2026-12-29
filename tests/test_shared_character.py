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
        data = dict(species={'human': ['male'], 'rodian': ['male']}, levels=list(range(1, 91)),
                    professions={'medic': dict(roadmap='medic_1a', skill='start'),
                                 'trader_structures': dict(roadmap='trader_0b', skill='start')},
                    skill_trees={'politician': ['first', 'second']}, gcw_ranks={})
        loader = patch.object(sc, 'catalog', return_value=data)
        loader.start()
        self.addCleanup(loader.stop)

    def test_resolution(self):
        plan = sc.resolve('.', self.actor, sc.Settings(profession='Politician'))
        self.assertEqual((plan['level'], plan['roadmap'], plan['skills']), (12, 'medic_1a', ['first', 'second']))
        for change in [dict(level=0), dict(level=91), dict(sex='female'),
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

    def test_existing_character_transition(self):
        settings = sc.Settings(level=1, species='rodian', profession='trader_structures',
                               skill_tree='politician', through_skill='first')
        fields = sc.envelope('.', self.actor, settings, self.scope, 'baseline').decode().split(':')
        self.assertEqual(fields[14:20], ['human_male>rodian_male', 'medic_1a>trader_0b',
                                        '12', '1', 'politician', '1'])
        self.assertEqual(len(fields), 27)
        self.assertEqual(sc.resolve('.', self.actor, replace(settings, level=None))['level'], 12)

    @patch('swg_test_studio.character_body.table', return_value=[
        dict(objectTemplate='object/creature/player/rodian_male.iff', requiredGameFeatures='16')])
    def test_body_transaction(self, _):
        import sqlite3
        from contextlib import contextmanager
        from swg_test_studio.character_body import BodyChange, convert

        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE cluster_list (id,group_id);
            INSERT INTO cluster_list VALUES (3,1);
            CREATE TABLE players (character_object,station_id,character_full_name);
            INSERT INTO players VALUES (99,7,'Example');
            CREATE TABLE object_templates (id,name);
            INSERT INTO object_templates VALUES (10,'object/creature/player/human_male.iff'),
              (20,'object/creature/player/rodian_male.iff');
            CREATE TABLE objects (object_id, object_template_id,deleted);
            INSERT INTO objects VALUES (99,10,0),(100,10,0);
            CREATE TABLE swg_characters (object_id,station_id,cluster_id,character_name,
                                        character_type,enabled,template_id);
            INSERT INTO swg_characters VALUES (99,7,3,'Example',1,'Y',10);
            CREATE TRIGGER stop_update BEFORE UPDATE ON swg_characters
                BEGIN SELECT RAISE(ABORT,'roster unavailable'); END;
        """)

        @contextmanager
        def transaction(change):
            with db:
                db.execute('BEGIN EXCLUSIVE')
                yield db.cursor()

        change = BodyChange(self.actor, sc.Settings(species='rodian'), self.scope.assignment, 3, 1, 16, 10, 20)
        def run(request):
            return convert('.', request, offline_transaction=transaction, current=lambda c: True,
                           retain=lambda cursor, c: True, prepare=lambda cursor, c: True)
        for invalid in [replace(change, features=0), replace(change, group=4),
                        replace(change, actor=replace(self.actor, station=6))]:
            with self.assertRaises(ValueError):
                run(invalid)
        with self.assertRaises(sqlite3.IntegrityError):
            run(change)
        self.assertEqual(db.execute('SELECT object_template_id FROM objects').fetchall(), [(10,), (10,)])
        db.execute('DROP TRIGGER stop_update')
        self.assertEqual(run(change), 'object/creature/player/rodian_male.iff')
        self.assertEqual(db.execute('SELECT object_id,object_template_id FROM objects').fetchall(),
                         [(99, 20), (100, 10)])
        self.assertEqual(db.execute('SELECT object_id,template_id FROM swg_characters').fetchall(), [(99, 20)])
        with self.assertRaises(ValueError):
            run(change)
