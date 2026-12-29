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
        if (args.length != 6 || !args[3].matches("[a-z][a-z0-9_]{0,47}") ||
                !args[4].matches("[a-z][a-z0-9_]{0,47}") || !args[5].matches("[1-9][0-9]?"))
            return "protocol_bot=invalid-options";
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
        if (apply) {
            String marker = "fixture.studio.characterSetup";
            if (hasObjVar(p,marker) || getLevel(p)<1 || getLevel(p)>target ||
                    getPlayerPlayedTime(p)<0 || getPlayerPlayedTime(p)>300)
                return "protocol_bot=invalid-fresh-level";
            setObjVar(p,marker,target);
            if (getLevel(p)!=target && !respec.autoLevelPlayer(p,target,false))
                return "protocol_bot=invalid-progress";
        }
        if (!hasObjVar(p,"fixture.studio.characterSetup") ||
                getIntObjVar(p,"fixture.studio.characterSetup")!=target)
            return "protocol_bot=invalid-setup-receipt";
        return "protocol_bot=character body="+body+" roadmap="+road+" level="+getLevel(p);
    }
}
