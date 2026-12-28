"""Bounded pre-action classification at all three operator boundaries."""
import unittest
import fresh_dialog as d
import fresh_medic as medic
import fresh_palace as palace
import test_fresh_medic, test_fresh_scout, test_fresh_palace

class Categories(unittest.TestCase):
    def test_exact_only(self):
        r=dict(reason="producer-mismatch",template="message",callback="chronicles",event="create")
        self.assertEqual(d.project(r),r)
        for row in [None,{},dict(r,extra=True),dict(r,page=4),*(dict(r,**{k:"private"}) for k in r)]:
            with self.assertRaises(ValueError):d.project(row)

    def test_pre_action_only(self):
        r=dict(reason="unknown-callback",template="other",callback="other",event="create")
        h=test_fresh_medic.Fresh()
        h.setUp()
        row=dict(h.setup756,phase="blocked",issue="context-page",dialog=r)
        self.assertEqual(medic._setup(row),row)
        with self.assertRaises(ValueError):medic._setup(dict(row,phase="learned"))
        a=test_fresh_palace.Fresh()
        a.setUp()
        row=dict(a.progress,phase=None,cohort="unclassified",stage="approach",before=None,
                 issue="dialog-blocked",dialog=r)
        self.assertEqual(palace._report(row,None,0,[]),row)
        with self.assertRaises(ValueError):palace._report(dict(row,issue=None),None,0,[])
        f=test_fresh_scout.FreshScout()
        f.setUp()
        f.status.update(no_open_prompts=False,eligible=False,reason="prompt-unknown",dialog=r)
        self.assertEqual(f.operate()["dialog"],r)
        self.assertEqual(len(f.sent),1)
        f.record.assert_not_called()
