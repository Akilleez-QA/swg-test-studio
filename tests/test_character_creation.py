"""Offline provisioning contract. No game connections or active fixtures."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio import characters, backend, capabilities, cli


def tables(root):
    sku = root / 'dsrc/sku.0'
    shared = sku / 'sys.shared/compiled/game/datatables'
    def write(name, text):
        path = shared / (name+'.tab')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    write('creation/racial_mods', 'male_template\tfemale_template\ns\ts\nhuman_male\thuman_female\n')
    write('creation/profession_mods','profession\ns\nscience_medic\ncrafting_artisan\n')
    write('player/player_level','level\ni\n1\n2\n')
    write('skill_template/skill_template',
          'templateName\tstrClassName\tstartingTemplateName\tlevelBased\ttemplate\ns\ts\ts\tb\ts\n'
          'medic_1a\tmedic\tmedic\t1\tclass_medic_phase1_novice,next\n'
          'trader_0a\ttrader\ttrader\t1\tclass_domestics_phase1_novice,next\n')
    players = sku / 'sys.server/compiled/game/object/creature/player'
    players.mkdir(parents=True)
    for sex in ('male','female'):
        (players / ('human_'+sex+'.tpf')).touch()


class CharacterCreation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        tables(self.root)

    def test_reject_unsupported_or_reused_before_any_launch(self):
        opts = characters.catalog(self.root)
        spec = dict(level=1, profession="medic", species="human")
        for change in (dict(level=True),dict(level=3),dict(sex="unknown"),
                       dict(profession="trader"),dict(species="../human"),dict(level=None)):
            with self.assertRaises(ValueError):
                characters.resolve(opts, {"member":"free"}, {"member":dict(spec,**change)})
        with self.assertRaises(ValueError):
            characters.resolve(opts, dict(first="same",second="same"),dict(first=spec,second=spec))

    def test_direct_profile(self):
        opts=characters.catalog(self.root)
        opts['skill_trees']={'secondary':['social_a','social_b']}
        opts['gcw_ranks']={'rebel':{'officer':dict(rank=3,rating=200)}}
        item='object/tangible/kit.iff'
        path=self.root/'dsrc/sku.0/sys.server/compiled/game/object/tangible/kit.tpf'
        path.parent.mkdir(parents=True)
        path.touch()
        spec=dict(level=2,profession='secondary',base_profession='medic',species='human',
                  gcw_rank='officer',through_skill='social_a',items=[item,item])
        def resolve(**change):
            return characters.resolve(opts,{'actor':'fresh'},{'actor':dict(spec,**change)},self.root)['fresh'][1]
        profile=resolve()
        self.assertEqual(profile['skills'],['social_a'])
        self.assertEqual(profile['items'],[item,item])
        self.assertEqual((profile['faction'],profile['rating']),('rebel',200))
        for bad in [dict(through_skill='invalid'),dict(items=['object/tangible/../kit.iff']),
                    dict(items=['object/tangible/absent.iff']),dict(faction='imperial')]:
            with self.assertRaises(ValueError):
                resolve(**bad)

    def test_queue_preflight_and_two_separate_creation_and_readback_sessions(self):
        data = capabilities.compose([dict(id="draft",suite="peer_menu",
            characters=dict(first=dict(level=2,profession="medic",species="human",sex="female"),
                            second=dict(level=1,profession="trader_domestics",species="human")))],2)
        path = self.root / "draft.json"
        path.write_text(json.dumps(data))
        env = dict(backend.environment_template(), bindings=dict(first="left",second="right"))
        config = self.root / "env.json"
        config.write_text(json.dumps(env))
        calls = []
        (self.root / "protocol-driver").mkdir()
        def driver(argv, **kw):
            calls.append((argv[argv.index("--bot")+1], "--create" in argv,
                          argv[argv.index("--character-options")+1:][:4]))
            if '--create' in argv:
                slot = argv[argv.index("--bot")+1]
                (self.root / "protocol-driver" / (slot + ".json")).write_bytes(slot.encode())
            else:
                self.assertIn('--verify-registry',argv)
            return subprocess.CompletedProcess(argv,0)
        with patch.object(characters.sys,'platform','linux'), patch.dict(os.environ,SWG_PULL_BOARD=""), \
                patch.object(characters,'source_folder',return_value=self.root), \
                patch.object(characters, 'Path', return_value=self.root.parent / self.root.name), \
                patch.object(characters.subprocess,'run',side_effect=driver), patch.object(cli,'emit') as emit:
            status = cli.main(['--workspace',str(self.root),'create-characters',
                               '--environment',str(config),'--file',str(path)])
        self.assertEqual(status,0,emit.call_args)
        self.assertEqual(calls,[(slot,create,fields)
            for slot,fields in [('left',['2','medic','human','female']),
                                ('right',['1','trader_domestics','human','male'])]
            for create in (True,False)])

    @unittest.skipUnless(os.name == 'posix', 'Linux fixture driver')
    def test_driver_offline(self):
        # Importing the guarded driver binds a source checkout for that process only.
        env = dict(os.environ, SWG_STUDIO_SERVER_SOURCE=str(self.root))
        subprocess.run([sys.executable,'-B',__file__,'probe',str(self.root)],check=True,
                       env=dict(env,PYTHONPATH=str(Path(__file__).resolve().parents[1])))


def probe(root):
    sys.path.insert(0,str(characters.verified_tool_root() / 'zones'))
    import protocol_driver as d
    binary = root / 'driver'
    binary.write_bytes(b'fixture')
    helper = root / 'fixture/classes/script/fixture/studio_character.class'
    helper.parent.mkdir(parents=True)
    helper.write_bytes(b'fixture.studio.loadoutV2')
    reads = []
    def dispatch(argv, **kwargs):
        if 'sha256sum' in argv:
            return hashlib.sha256(helper.read_bytes()).hexdigest()
        if 'botCharacterVersion' in argv:
            return 'character-v2'
        if 'botCharacterSetup' in argv or 'botCharacterRead' in argv:
            reads.append(argv[5])
            assert argv[-8:] == ['human_female','medic_1a','2','none','0','none','0','-']
            return 'protocol_bot=character body=object/creature/player/human_female.iff roadmap=medic_1a level=2 skills=0 items=0 faction=none rating=-1 rank=0 adjustment=0'
        return ''
    class Peer:
        def __init__(self,*args):
            self.events=[dict(event='authenticated',station_id='12')]
            if '--create' in sys.argv:
                self.events.append(dict(event='created',character='123'))
        def wait(self,*args):
            return dict(character='123')
        def close(self):
            pass
    d.Session=Peer
    d.run=dispatch
    d.validate_binary=lambda x:(binary,{})
    d.replay_lock=lambda *args:contextlib.nullcontext()
    d.fixture=lambda x:('isolated','schema',{'game':dict(Id='game',Image='image')})
    d.settled=lambda *a,**kw:dict(worker=1)
    d.finish_peer=lambda *args:0
    d.saved=lambda *args:{}
    d.unloaded=lambda *args:None
    d.time.sleep=lambda _:None
    args=['driver','--folder',str(root),'--binary',str(binary),'--bot','fresh',
          '--character-options','2','medic','human','female']
    for flags in (['--create'],[]):
        if not flags:
            flags = ['--verify-registry',hashlib.sha256((root/'protocol-driver/fresh.json').read_bytes()).hexdigest()]
        with patch.object(sys,'argv',args+flags):
            d.main()
    configs = list((root / 'protocol-driver').glob('*/driver.cfg'))
    assert len(configs)==2
    assert any('body=human_female' in c.read_text() and 'roadmap=medic_1a' in c.read_text() for c in configs)
    assert reads==['botCharacterSetup','botCharacterRead']
    # A fresh, approved change is followed only by reads, including on reconnect.
    calls=[]
    def profile_reply(argv,**kw):
        calls.append(argv[5])
        assert argv[-5:]==['secondary','1','rebel','3','object/tangible/kit.iff']
        rank = '1 rating=0 adjustment=200' if len(calls)==1 else '3 rating=200 adjustment=0'
        return ('protocol_bot=character body=object/creature/player/human_female.iff roadmap=medic_1a '
                'level=2 skills=1 items=1 faction=rebel rank='+rank)
    d.run=profile_reply
    spec=dict(tree='secondary',skills=['social_a'],faction='rebel',rank=3,rating=200,
              items=['object/tangible/kit.iff'],level=2,body='human_female',roadmap='medic_1a')
    for apply in (True, False):
        assert d.character_state('isolated',dict(player='123',station=12,character='Capabcdefghijkl'),
                                 spec,apply)['rank']=='3'
    assert calls==['botCharacterSetup','botCharacterRead','botCharacterRead']


if __name__ == '__main__' and sys.argv[1:2] == ['probe']:
    probe(Path(sys.argv[2]))
