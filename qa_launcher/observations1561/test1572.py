from condition1572 import project1572
import unittest

class Condition(unittest.TestCase):
    def test_chain(self):
        gear=dict(count=4,pole='1',bait='2')
        b=dict(subject='3',pole='1',bait='2',cast='1',expires='0',sha='test')
        self.assertIsNone(project1572(gear)['bank_condition'])
        self.assertEqual(project1572(gear,b)['bound_condition'],'Good')
        self.assertIsNone(project1572(gear,b)['selection_event2011'])
        out=project1572(gear,b,dict(b,status='2',stage='selection',event='false'))
        self.assertEqual(out['selection_condition'],'Worn')
        self.assertIs(out['selection_event2011'],False)
        with self.assertRaises(ValueError):project1572(gear,b,dict(b,pole='9'))
