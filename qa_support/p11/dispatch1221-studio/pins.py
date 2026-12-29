import os
"""Compare only the public QA inputs that the staged adapters consume."""
from pathlib import Path
from hashlib import sha256
from dispatch import COMBINED,GUILD_ONLY,SPECS,need

ROOT=Path(os.environ['STUDIO_TEST_INPUTS'])
def check(rel,digest):
    need(sha256((ROOT/rel).read_bytes()).hexdigest()==digest,rel)
for suffix,pins in [('',GUILD_ONLY),('combined/',COMBINED)]:
    for name,pin in zip(('input.json','auto766.java.inc','player_utility.java'),pins):
        check('W4/auto1221/'+suffix+name,pin)
for _,_,_,sources in SPECS.values():
    for case,pin in sources.items():
        check('implementation/'+case+'/TEST.md',pin)
check('W8/a1221/guild1221.mjs','57798a59319f87f6be35538148580da4dee917446a2e03d198d2dab452974ce6')
check('W8/a1220/guild292.mjs','3fe7253aac408883fef0b9949954ef704c9223ef24ff1964e9bc154181f9414d')
check('W3/a1221/cursor.mjs','10b9fc05dbe30d778464b31b687a597b638ac20bcae2e47ae65553379771c510')
check('W3/a1220/score247.py','22af4b5119a81d78ae8afcccb9b5040b83a65506aefb7de90000990b2e54c0e6')
check('W2/a1221/targets.java.inc','dea4a5d914c8fc44d19365f5aa18ac83dd51f7ac520a863624c7fb27fd98c245')
print('Matched W4 inputs, four ticket definitions and five observer/target inputs. No release.')
