"""Source-only QA overlay for the published 894 projector. No standalone entry."""
from hashlib import sha256

DEVICE = "6633d3c43749be6b6c2ce0ae6b4328d32b2ba571b43e752a50ca702b7b33c4de"
PERK = "b55cee109ac1a51550d2fc27cef1af44f406032bdf67b591492d533a30f6ad08"
HOOK = r'''
    // QA only. Bind to one admitted synchronous playTrick frame. No lookup by tier.
    public static void observe1700(String phase, obj_id player, obj_id device, obj_id target,
            int tier, Boolean bonus, string_id feedback, obj_id existing) {
        try {
            boolean bound=false; // BOUND_1700 original actor, projector, NPC and callback lifetime
            if (!bound) return;
            java.util.Map<String,Object> e=new java.util.LinkedHashMap<>();
            e.put("phase",phase);
            e.put("actor",player.toString());
            e.put("authority",player.isAuthoritative());
            e.put("tier",tier);
            if (device!=null) {
                e.put("device",device.toString());
                e.put("target",target.toString());
            }
            if ("award".equals(phase)) {
                e.put("bonus",bonus);
                e.put("hand",buff.hasBuff(player,"scary_halloween_hand"));
                e.put("endgame",holiday.isEndgameActive());
                e.put("moonConfigured",holiday.getMoonFestivalYear()!=null);
                e.put("moonRunning",holiday.isUniverseEventRunning("halloween"));
            } else if ("feedback".equals(phase)) {
                e.put("feedback","@"+feedback.getTable()+":"+feedback.getAsciiId());
                e.put("existing",isIdValid(existing)?existing.toString():null);
            } else {
                obj_id bag=utils.getInventoryContainer(player);
                e.put("bag",bag.toString());
                boolean present=hasObjVar(player,COUNTER);
                e.put("counterPresent",present);
                e.put("counter",present?Integer.valueOf(getIntObjVar(player,COUNTER)):null);
                obj_id[] all=getInventoryAndEquipment(player);
                java.util.Map<String,Integer> coins=new java.util.LinkedHashMap<>();
                boolean complete=all!=null && all.length<=1024 && bag.isAuthoritative();
                if (complete) for (obj_id item:all) {
                    if (!isIdValid(item) || !exists(item)) {complete=false; break;}
                    if (!"item_event_halloween_coin".equals(getStaticItemName(item))) continue;
                    int count=getCount(item);
                    if (!item.isAuthoritative() || count<0 || coins.put(item.toString(),count)!=null) {
                        complete=false; break;
                    }
                }
                e.put("coins",coins);
                e.put("complete",complete);
            }
            // APPEND_1700 synchronous parent observation only
        } catch (Exception unavailable) {
            // GAP_1700 retain incomplete observation, never retry or affect payout
        }
    }
'''

def overlay(device, perk):
    if (sha256(device).hexdigest(), sha256(perk).hexdigest()) != (DEVICE, PERK):
        raise ValueError("894 source drift or duplicate")
    def insert(data, line, extra, before=False):
        anchor = (line + "\r\n").encode()
        if data.count(anchor) != 1:
            raise ValueError("894 handler anchor")
        addition = (extra + "\n").replace("\n", "\r\n").encode()
        return data.replace(anchor, addition + anchor if before else anchor + addition)
    device = insert(device, '            if (scariestChance == trick)',
        '            event_perk.observe1700("before",player,self,target,-1,null,null,null);', True)
    for tier in (1, 2):
        device = insert(device, f'                event_perk.giveProjectorTreat(player, {tier});',
            f'                event_perk.observe1700("after",player,self,target,{tier},null,null,null);')
    device = insert(device, '                doAnimationAction(target, "dismiss");',
        '                event_perk.observe1700("after",player,self,target,0,null,null,null);')
    perk = insert(perk, '    public static void giveProjectorTreat(obj_id player, int quality) throws InterruptedException',
                  HOOK.rstrip(), True)
    perk = insert(perk, '        giveTreat(player, quality, spookyHand);',
        '        observe1700("award",player,null,null,quality,spookyHand,null,null);', True)
    perk = insert(perk, '            sendSystemMessage(player, message);',
        '            observe1700("feedback",player,null,null,quality,spookyHand,message,halloweenCoins);')
    return device, perk


def measure(rows):
    """One already bound frame. Never select or filter by the rolled tier."""
    phases = [r["phase"] for r in rows]
    if phases not in (["before","after"], ["before","award","feedback","after"]):
        raise ValueError("missing or duplicate projector phase")
    first, last = rows[0], rows[-1]
    if (any(not first[k] or first[k] != last[k] for k in ("actor","device","target","bag"))
        or any(r["actor"] != first["actor"] or r["authority"] is not True for r in rows)):
        raise ValueError("authority or actor/object drift")
    tier = last["tier"]
    if (type(tier) is not int or tier not in (0,1,2) or first["tier"] != -1
        or any(type(r["tier"]) is not int or r["tier"] != tier for r in rows[1:])
        or (len(rows)==2) != (tier==0)):
        raise ValueError("inconsistent projector branch")
    def counts(r):
        coins = r["coins"]
        if (r["complete"] is not True or type(coins) is not dict or
            any(not k or type(v) is not int or v<0 for k,v in coins.items())):
            raise ValueError("incomplete coin inventory")
        c = r["counter"]
        if r["counterPresent"] is False and c is None:
            c = 0
        elif r["counterPresent"] is not True or type(c) is not int or c < 0:
            raise ValueError("unknown daily counter")
        return sum(coins.values()), c
    a, b = counts(first), counts(last)
    before, after = first["coins"], last["coins"]
    changed = {k for k in before.keys() | after.keys() if before.get(k)!=after.get(k)}
    result = dict(tier=tier, inventoryDelta=b[0]-a[0], dailyDelta=b[1]-a[1],
                  counterPresent=[first["counterPresent"],last["counterPresent"]],
                  payout=None, hand=None, feedback=None)
    if tier==0:
        if not changed:
            result.update(payout=0)
        return result
    award, sent = rows[1:3]
    flags = {k:award[k] for k in ("bonus","hand","endgame","moonConfigured","moonRunning")}
    if any(type(x) is not bool for x in flags.values()) or type(sent["feedback"]) is not str:
        raise ValueError("missing award state")
    prior = sent["existing"]
    result.update(flags, feedback=sent["feedback"], existing=prior is not None)
    if prior is None:
        attributable = not before and len(after)<=1
    else:
        attributable = prior in before and prior in after and changed <= {prior}
    if attributable:
        result.update(payout=b[0]-a[0])
    return result
