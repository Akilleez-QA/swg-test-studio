"""Passive hunt cuts only. Apply after A1682 on Studio's verified cumulative bytes."""
from hashlib import sha256

def capture1691(loot, capture1682):
    if sha256(capture1682).hexdigest()!='eaa090968f51ce29af05088df8ea0cfb1a3659b26e86dba108805b859bf8cca5':
        raise ValueError('capture1682 drift')
    if b'capture1691(' in loot:raise ValueError('already staged')
    body=b'\n'.join(line for line in capture1682.splitlines()
                    if not any(k in line for k in (b'e.put("flag"',b'e.put("faction"',b'e.put("rolled"')))
    body=body.replace(b'1682',b'1691').replace(b'"leader"',b'"corpse"')
    end=b'\r\n' if b'\r\n' in loot else b'\n'
    for anchor,addition in (
        (b'    private static boolean addScavengerHuntLoot(obj_id target, obj_id inv, String mobType) throws InterruptedException',body),
        (b'        obj_id part = static_item.createNewItemFunction(item, inv);',b'        capture1691("created", inv, part, item);'),
        (b'        hasLoot |= addStrikeLeaderDisk(target, inv);',b'        capture1691("corpse", inv, null, null);')):
        if loot.count(anchor+end)!=1:raise ValueError('hunt anchor drift')
        extra=addition.replace(b'\n',end)
        replacement=extra+end+anchor if addition is body else anchor+end+extra
        loot=loot.replace(anchor+end,replacement+end,1)
    return loot
