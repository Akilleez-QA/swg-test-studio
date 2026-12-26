"""Exercise only the extracted Studio release and an offline decoration plan."""
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# No user site, repository on sys.path, active checkout or prepared server.
PROBE = """
from pathlib import Path
import sys

root = Path(sys.argv[1])
sys.path.insert(0, str(root))
from swg_test_studio import agent_fixture, backend, decor_rehearsal, server_tools
from swg_test_studio.fixture_ops import scenario

assert server_tools.verified_tool_root() == root / 'devtools'
assert agent_fixture.REGISTRY.fixture_of['createInCell'] == scenario.FIXTURE
assert {'scenario', 'character', 'multi'} <= agent_fixture.REGISTRY.families.keys()
assert callable(decor_rehearsal.run)
for name, module in tuple(sys.modules.items()):
    if name == 'swg_test_studio' or name.startswith('swg_test_studio.'):
        assert Path(module.__file__).resolve().is_relative_to(root), name

def step(key, op, args, **extra):
    return {'id': key, 'action': 'agent_fixture',
            'options': dict(role='actor', op=op, args=args, **extra)}

suite = {'format': 'swg-test-studio', 'schema_version': 1, 'id': 'room_plan',
         'title': 'Decoration plan', 'category': 'functional', 'roles': ['actor'],
         'review': {'approved': True, 'recording': None, 'unsupported': []},
         'steps': [step('open', 'scenarioBegin', ['study']),
                   step('chair', 'createInCell',
                        ['object/tangible/furniture/all/frn_all_chair_wooden_s1.iff',
                         '1234', 'livingroom', '0.5', '0', '2', '90'], scenario='study'),
                   step('close', 'scenarioEnd', ['study'])]}
env = {'name': 'Offline review', 'bindings': {'actor': 'tester'}, 'profile': 'restoration'}
result = backend.plan(suite, env)
assert result['profile'] == 'restoration'
assert result['effects']['agent_fixture_scenarios_all_ended']
assert result['effects']['agent_fixture_scenarios'][0]['used'] == ['chair']
"""


class DecorationReleaseTests(unittest.TestCase):
    def build(self, root, path, *, ok=True):
        p = subprocess.run([sys.executable, "-B", str(root / "build_release.py"), "--output", str(path)],
                           cwd=path.parent, text=True, capture_output=True, check=False)
        if ok:
            self.assertEqual(p.returncode, 0, p.stderr)
        else:
            self.assertNotEqual(p.returncode, 0)
            self.assertFalse(path.exists())
        return p

    def test_extracted_fixture_plan_and_rebuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            archive, clean = folder / "release.zip", folder / "unpacked"
            self.build(ROOT, archive)
            with zipfile.ZipFile(archive) as z:
                self.assertEqual(len(z.namelist()), len(set(z.namelist())))
                self.assertIn("docs/fixture-scenario.md", z.namelist())
                self.assertIn("docs/decor-rehearsal.md", z.namelist())
                self.assertIn("docs/restoration-profile.md", z.namelist())
                self.assertIn("swg_test_studio/decor_rehearsal.py", z.namelist())
                z.extractall(clean)
            p = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", PROBE, str(clean)],
                               cwd=folder, text=True, capture_output=True, check=False)
            self.assertEqual(p.returncode, 0, p.stderr)

            # Adjacent working files must not leak into a release or register additional families.
            for name in ("fixture_ops/private.py", "drafts/local.py",
                         "examples/room.json", "collections/local.json", "private/notes.md"):
                extra = clean / "swg_test_studio" / name
                extra.parent.mkdir(exist_ok=True)
                extra.write_text("unlisted", encoding="utf-8")
            (clean / "docs/private.md").write_text("unlisted", encoding="utf-8")
            repeat = folder / "repeat.zip"
            self.build(clean, repeat)
            self.assertEqual(archive.read_bytes(), repeat.read_bytes())

            (clean / "swg_test_studio/fixture_ops/scenario.py").unlink()
            failure = self.build(clean, folder / "missing.zip", ok=False)
            self.assertIn("scenario.py", failure.stderr)
