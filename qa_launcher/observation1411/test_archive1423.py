from copy import deepcopy
from hashlib import sha256
import json
from unittest import TestCase
from archive1423 import archived,check

def pin(row):
    return sha256(json.dumps(row,sort_keys=True,separators=(',',':')).encode()).hexdigest()

class Import(TestCase):
    def test_independent_read(self):
        k='W1-1163'
        ref=dict(path='assignments/W1-1163.md',sha256=pin('fixture'))
        row=archived(k,ref)
        state=dict(jobs={k:row},holds={})
        expected=pin(row)
        original=deepcopy(state)
        self.assertEqual(check(state,k,ref,pin,expected),expected)
        self.assertEqual(state,original)
        for changes in [dict(status='collected'),dict(version=2),dict(history=[{}]),
                        dict(attempt='other'),dict(driver_active=True),dict(source={})]:
            new=dict(state,jobs={k:dict(row,**changes)})
            self.assertRaises(ValueError,check,new,k,ref,pin,expected)
            self.assertRaises(ValueError,check,new,k,ref,pin,pin(new['jobs'][k]))
        for change in [dict(holds={k:{}}),dict(fresh825={k:{}}),dict(jobs={k:row,'other':dict(case='1163',status='running')})]:
            self.assertRaises(ValueError,check,dict(state,**change),k,ref,pin,expected)
        self.assertRaises(ValueError,check,state,k,ref,pin,pin('other'))
