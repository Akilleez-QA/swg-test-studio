package script.fixture;
import script.*;
import script.library.*;

/** Dedicated protocol bots in labelled copied schemas only; never a role image. */
public class studio_character extends base_script {
    protected String[] identity(String value, String method) throws InterruptedException {
        value=value.trim();
        if(value.startsWith(method+" ")) value=value.substring(method.length()+1);
        String schema=getConfigSetting("dbProcess","schemaOwner");
        if(!"1".equals(getConfigSetting("GameServer","clientIsolationFixture")) ||
                schema==null || !schema.matches("WGC_[A-F0-9]{12}")) return null;
        String[] fields=value.split(":",-1);
        if(fields.length!=3 || !fields[0].matches("[1-9][0-9]{0,18}") ||
                !fields[1].matches("[1-9][0-9]{0,9}") || !fields[2].matches("Cap[a-z]{12}")) return null;
        return fields;
    }
    protected obj_id player(String[] fields) throws InterruptedException {
        if(fields==null) return null;
        obj_id p=obj_id.getObjId(Long.parseLong(fields[0]));
        if(!isIdValid(p) || !p.isAuthoritative() || !isPlayer(p)) return null;
        if(!fields[2].equals(getPlayerFullName(p)) ||
                Integer.toUnsignedLong(getPlayerStationId(p))!=Long.parseLong(fields[1]) || isGod(p)) return null;
        return p;
    }
    public String studioCharacterSetup(String value) throws InterruptedException {
        return studioCharacter(value, true);
    }
    public String studioCharacterRead(String value) throws InterruptedException {
        return studioCharacter(value, false);
    }
    private String studioCharacter(String value, boolean apply) throws InterruptedException {
        String[] args = value.trim().split(":", -1);
        if (args.length != 11 || !args[3].matches("[a-z][a-z0-9_]{0,47}") ||
                !args[4].matches("[a-z][a-z0-9_]{0,47}") || !args[5].matches("[1-9][0-9]?"))
            return "protocol_bot=invalid-options";
        if (!args[6].matches("[a-z][a-z0-9_]{0,47}") || !args[7].matches("[0-9]{1,3}") ||
                !args[8].matches("imperial|rebel|none") || !args[9].matches("[0-9]{1,2}"))
            return "protocol_bot=invalid-profile";
        String method = apply ? "studioCharacterSetup" : "studioCharacterRead";
        obj_id p = player(identity(args[0]+":"+args[1]+":"+args[2], method));
        if (!isIdValid(p) || !isPlayerConnected(p) || isUsingAdminLogin(p) || getGodLevel(p)!=0 ||
                isIdValid(getGroupObject(p)) || getState(p,STATE_COMBAT)!=0)
            return "protocol_bot=invalid-character";
        String body = getTemplateName(p);
        String road = getSkillTemplate(p);
        int target = Integer.parseInt(args[5]);
        if (!("object/creature/player/"+args[3]+".iff").equals(body) || !args[4].equals(road) ||
                target>90 || dataTableGetInt("datatables/player/player_level.iff",target-1,"level")!=target)
            return "protocol_bot=invalid-character-selection";
        String table = "datatables/skill_template/skill_template.iff";
        int count = Integer.parseInt(args[7]), rank = Integer.parseInt(args[9]);
        String[] skills = new String[0];
        if (!args[6].equals("none")) {
            String list = dataTableGetString(table,args[6],"template");
            String primary = dataTableGetString(table,args[6],"strClassName");
            if (list == null || list.isEmpty() || (primary!=null && !primary.isEmpty()) ||
                    dataTableGetInt(table,args[6],"levelBased")!=0 || count==0)
                return "protocol_bot=invalid-tree";
            skills = list.split(",");
        }
        if (count>skills.length || rank>12 || (rank>0 && args[8].equals("none")))
            return "protocol_bot=invalid-rank";
        for (int i=0;i<count;i++) {
            if (!skills[i].matches("[a-z][a-z0-9_]{0,63}") ||
                    dataTableGetInt("datatables/skill/skills.iff",skills[i],"GOD_ONLY")!=0)
                return "protocol_bot=invalid-skill";
        }
        String[] items = args[10].equals("-") ? new String[0] : args[10].split(",",-1);
        if (items.length>32) return "protocol_bot=invalid-items";
        for (String item:items)
            if (item.length()>160 || !item.matches("object/(tangible|armor|weapon|clothing)/[a-z0-9_/]+[.]iff"))
                return "protocol_bot=invalid-item";
        obj_id inventory = utils.getInventoryContainer(p);
        String prefix = "fixture.studio.loadoutV2";
        if (apply) {
            String marker = "fixture.studio.characterSetup";
            if (hasObjVar(p,marker) || getLevel(p)<1 || getLevel(p)>target ||
                    getPlayerPlayedTime(p)<0 || getPlayerPlayedTime(p)>300)
                return "protocol_bot=invalid-fresh-level";
            if (!isIdValid(inventory) || getVolumeFree(inventory)<items.length ||
                    !setObjVar(p,marker,target)) return "protocol_bot=invalid-inventory";
            if (getLevel(p)!=target && !respec.autoLevelPlayer(p,target,false))
                return "protocol_bot=invalid-progress";
            if (!args[8].equals("none")) {
                String faction=args[8].equals("imperial") ? factions.FACTION_IMPERIAL : factions.FACTION_REBEL;
                int row=factions.getFactionNumber(faction);
                if (row<0 || !factions.joinFaction(p,dataTableGetInt(factions.FACTION_TABLE,row,"pvpFaction")))
                    return "protocol_bot=invalid-allegiance";
            }
            for (int i=0;i<count;i++)
                if (!hasSkill(p,skills[i]) && !grantSkill(p,skills[i])) return "protocol_bot=skill-failed";
            for (int i=0;i<items.length;i++) {
                obj_id item=createObject(items[i],inventory,"");
                if (!isIdValid(item) || !setObjVar(p,prefix+".item"+i,item)) return "protocol_bot=item-failed";
            }
        }
        for (int i=0;i<count;i++) if (!hasSkill(p,skills[i])) return "protocol_bot=missing-skill";
        for (int i=0;i<items.length;i++) {
            obj_id item=getObjIdObjVar(p,prefix+".item"+i);
            if (!isIdValid(item) || !items[i].equals(getTemplateName(item)) || !inventory.equals(getContainedBy(item)))
                return "protocol_bot=missing-item";
        }
        String side=factions.isImperial(p) ? "imperial" : factions.isRebel(p) ? "rebel" : "none";
        if (!hasObjVar(p,"fixture.studio.characterSetup") ||
                getIntObjVar(p,"fixture.studio.characterSetup")!=target)
            return "protocol_bot=invalid-setup-receipt";
        if (!side.equals(args[8])) return "protocol_bot=faction-mismatch";
        int adjustment=0;
        if (apply && rank>0 && pvpGetCurrentGcwRank(p)!=rank) {
            int current=pvpGetCurrentGcwRating(p);
            if (current<0 || dataTableGetInt(factions.GCW_RANK_TABLE,rank-1,"Rank")!=rank)
                return "protocol_bot=invalid-rating";
            adjustment=dataTableGetInt(factions.GCW_RANK_TABLE,rank-1,"MinRating")-current;
            if (adjustment<=0 || adjustment>59999) return "protocol_bot=invalid-adjustment";
        }
        return "protocol_bot=character body="+body+" roadmap="+road+" level="+getLevel(p)+
            " skills="+count+" items="+items.length+" faction="+side+
            " rating="+pvpGetCurrentGcwRating(p)+" rank="+pvpGetCurrentGcwRank(p)+" adjustment="+adjustment;
    }
}
