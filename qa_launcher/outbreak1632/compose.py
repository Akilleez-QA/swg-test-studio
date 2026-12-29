"""Offline scratch composition after A1561 and A1579. No installation."""
def extend(loot,tracked):
    def once(text,old,new):
        if text.count(old)!=1:
            raise ValueError('anchor-drift '+old)
        return text.replace(old,new)
    loot=once(loot,'int targetIndex,String target) {','int targetIndex,String target,String[] column) {')
    loot=once(loot,'draw737(corpse,roll,others,percent,i,target);','draw737(corpse,roll,others,percent,i,target,items);')
    loot=once(loot,'t.put("targetIndex",targetIndex);','''if ("outbreak_afflicted_maintenance_boss".equals(t.mob)) {
                t.put("rows",column.length);
                if(column.length==13) for(int j=0;j<13;j++)t.put("row"+j,column[j]);
            }
            t.put("targetIndex",targetIndex);''')
    tracked=once(tracked,'        return n;','''        r.put("eligible1632",n.toString());
        r.put("bag1632",utils.getInventoryContainer(n).toString());
        r.put("level1632",Integer.toString(getLevel(n)));
        return n;''')
    tracked=once(tracked,'        return seen;','''        if(seen!=null) {
            seen.put("actor",s.toString());
            seen.put("request_sha",key);
            for(String field:new String[]{"generation","nonce","created737","npc","eligible1632","bag1632","level1632"})
                if(r.containsKey(field)) seen.put("host_"+field,r.get(field));
        }
        return seen;''')
    return loot,tracked
