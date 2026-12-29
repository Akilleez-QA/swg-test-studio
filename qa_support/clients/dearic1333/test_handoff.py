import unittest
from handoff import digest,check_transfer
class Bridge(unittest.TestCase):
    def test_pair(self):
        permit='A766|W3|dearic1194|42|a|b|c|d|100|101|600101|e'
        out='5|6|7|0.4|'+digest(permit)
        incoming=digest(out)+'|44|10|-3002|150'
        arm='|'.join(['A766',digest(permit),'d',digest('D'),'107'])
        back='|'.join(map(digest,(out,digest(incoming),'D',arm)))
        home=digest(back)+'|5|6|7|400000'
        f={'dearic.out':out,'dearic.in':incoming,'dearic.land':digest(incoming),
            'read.106.json':'D','read.107.used':arm,'read.107.arm':arm,
            'dearic.back':back,'dearic.home':home,'dearic.end':digest(home)}
        check_transfer(f,permit,[5,6,7],True)
        for k in f:
            self.assertRaises(ValueError,check_transfer,{**f,k:'changed'},permit,[5,6,7],True)
        for old,new in [('W3','W7'),('600101','600102')]:
            self.assertRaises(ValueError,check_transfer,f,permit.replace(old,new),[5,6,7],True)
