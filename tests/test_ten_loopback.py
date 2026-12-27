"""Ten-item order, verification and cleanup tests using only Studio's in-memory double."""
import unittest
from unittest.mock import patch

if __package__:
    from . import test_decor_runner as support
else:
    import test_decor_runner as support
from swg_test_studio import agent_fixture


def ten_rows():
    """Synthetic protocol values only. No design, real target or approval is supplied."""
    return [
        [template, str(column * 2), '0', z, heading]
        for column in range(-2, 3)
        for template, z, heading in ((support.TABLE, '2', '0'), (support.CHAIR, '4', '180'))
    ]


class TenItemLoopback(unittest.TestCase):
    def run_fixture(self, fixture):
        with patch.object(agent_fixture, 'run_live', side_effect=AssertionError('offline only')) as live:
            result = support.run(fixture, placements=ten_rows())
            live.assert_not_called()
        return result

    def test_ten_creates_and_twenty_distinct_ordered_reads(self):
        fixture = support.Fixture()
        result = self.run_fixture(fixture)
        self.assertTrue(result['ok'] and result['pose_verified'] and result['restored'])
        self.assertEqual([result[name] for name in ('requested', 'created', 'checked')], [10] * 3)
        self.assertEqual(result['cleanup']['destroyed'], 10)
        self.assertFalse(fixture.pieces)
        self.assertEqual(fixture.ops.count('scenarioBegin'), 1)
        self.assertEqual(fixture.ops.count('scenarioEnd'), 1)
        calls = [event for event in fixture.calls if event['op'] in ('createInCell', 'scenarioPose', 'scenarioEnd')]
        self.assertEqual([c['op'] for c in calls], ['createInCell', 'scenarioPose'] * 10
                         + ['scenarioPose'] * 10 + ['scenarioEnd'])
        self.assertEqual([c['args'] for c in calls if c['op'] == 'createInCell'],
                         [[name, support.BUILDING, support.ROOM, *values] for name, *values in ten_rows()])
        ids = [e['args'][1] for e in calls if e['op'] == 'scenarioPose']
        self.assertEqual(len(set(ids)), 10)
        self.assertEqual(ids[:10], ids[10:])

    def test_last_pose_changed(self):
        fixture = support.edit('scenarioPose', 20, y='0.01')
        result = self.run_fixture(fixture)
        self.assertFalse(result['ok'])
        self.assertEqual(result['checked'], 9)
        self.assertTrue(result['restored'])
        self.assertFalse(fixture.pieces)

    def test_lost_receipt_does_not_reissue_the_create_or_attempt_unconfirmed_cleanup(self):
        def interrupt(op, number, reply):
            if op == 'createInCell' and number == 10:
                raise RuntimeError('missing test reply')
        fixture = support.Fixture(interrupt)
        result = self.run_fixture(fixture)
        self.assertFalse(result['ok'] or result['restored'])
        self.assertEqual(result['created'], 9)
        self.assertEqual(len(fixture.pieces), 10)
        self.assertEqual(fixture.ops.count('createInCell'), 10)
        self.assertNotIn('scenarioEnd', fixture.ops)


if __name__ == '__main__':
    unittest.main()
