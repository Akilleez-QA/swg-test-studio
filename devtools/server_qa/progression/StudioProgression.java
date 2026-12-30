package script.test;

import script.obj_id;
import script.library.respec;
import script.library.skill;
import script.library.skill_template;
import static script.base_class.*;
import java.util.*;
import java.util.function.BooleanSupplier;

// Internal game-thread operation only. No console, script handler or target lookup.
final class StudioProgression {
    private static final String LEVELS = "datatables/player/player_level.iff";
    private static final String SKILLS = "datatables/skill/skills.iff";
    private static final String RANKS = "datatables/expertise/expertise.iff";

    static final class Selection {
        final String mode, account, name, scene, body, roadmap;
        final long characterId, createdId;
        final int station, login, level;
        Selection(String mode, long characterId, long createdId, String account, int station,
                  String name, String scene, String body, int login, String roadmap, int level) {
            this.mode=mode; this.characterId=characterId; this.createdId=createdId;
            this.account=account; this.station=station; this.name=name; this.scene=scene;
            this.body=body; this.login=login; this.roadmap=roadmap; this.level=level;
        }
    }

    static final class Target {
        final String body, roadmap, expertise;
        final int level;
        Target(String body, String roadmap, int level, String expertise) {
            this.body=body; this.roadmap=roadmap; this.level=level; this.expertise=expertise;
        }
    }

    static final class Result {
        final String characterId, body, roadmap, profession, working, xpType;
        final int level, login, points, xp;
        final boolean root;
        final List<String> skills, ranks;
        Result(obj_id p) throws Exception {
            characterId=Long.toString(p.getValue());
            body=getTemplateName(p);
            roadmap=getSkillTemplate(p);
            profession=profession(roadmap);
            working=getWorkingSkill(p);
            xpType=pool(roadmap);
            xp=getExperiencePoints(p,xpType);
            level=getLevel(p);
            login=getPlayerLastLoginTime(p);
            skills=List.copyOf(new TreeSet<>(Arrays.asList(getSkillListingForPlayer(p))));
            root=skills.contains("expertise");
            List<String> trained=new ArrayList<>();
            for(String s:skills) if(s.startsWith("expertise_")) trained.add(s);
            ranks=List.copyOf(trained);
            points=budget(level)-ranks.size();
        }
    }

    private static void check(boolean condition,String reason) {
        if(!condition) throw new IllegalStateException(reason);
    }

    private static void identity(obj_id p,Selection s,BooleanSupplier current) throws Exception {
        check(current.getAsBoolean() && isIdValid(p) && p.getValue()==s.characterId &&
            s.characterId>1 && (("create".equals(s.mode) && s.createdId==s.characterId) ||
            ("modify".equals(s.mode) && s.createdId==0)), "selection");
        check(p.isAuthoritative() && isPlayer(p) && isPlayerConnected(p) &&
            !isGod(p) && !isUsingAdminLogin(p) && getGodLevel(p)==0 && !isInAdminTable(p) &&
            !isDead(p) && !isIncapacitated(p) && !isIdValid(getGroupObject(p)) &&
            getState(p,STATE_COMBAT)==0, "ordinary-session");
        check(s.login>0 && getPlayerLastLoginTime(p)==s.login && s.station!=0 && s.station!=-1 &&
            getPlayerStationId(p)==s.station && s.account.matches("[A-Za-z0-9_-]{1,64}") &&
            s.account.equalsIgnoreCase(getPlayerAccountUsername(p)) && s.name.equals(getPlayerFullName(p)) &&
            s.scene.equals(getLocation(p).area) && s.body.equals(getTemplateName(p)), "owner");
    }

    private static int budget(int level) throws Exception {
        check(level>=1 && level<=90,"level");
        int points=0;
        for(int i=0;i<level;i++) {
            check(dataTableGetInt(LEVELS,i,"level")==i+1,"level-table");
            int amount=dataTableGetInt(LEVELS,i,"expertise_points");
            check(amount>=0,"point-table");
            points=Math.addExact(points,amount);
        }
        return points;
    }

    private static String profession(String road) throws Exception {
        check(road.matches("[a-z][a-z0-9_]{0,47}") &&
            dataTableGetInt(skill_template.TEMPLATE_TABLE,road,"levelBased")==1,"primary");
        String key=dataTableGetString(skill_template.TEMPLATE_TABLE,road,"strClassName");
        if("trader".equals(key)) {
            String first=skill_template.getSkillTemplateSkillsByTemplateName(road)[0];
            check(first.matches("class_[a-z0-9_]+_phase1_novice"),"specialty");
            return "trader_"+first.substring(6,first.length()-14);
        }
        check(key!=null && !key.isEmpty() &&
            !dataTableGetString(skill_template.TEMPLATE_TABLE,road,"startingTemplateName").isEmpty(),"starter");
        return key;
    }

    private static String pool(String road) {
        return road.startsWith("trader_")?"crafting":road.startsWith("entertainer_")?"entertainer":"combat_general";
    }

    private static final class Path {
        final String[] entries;
        final String pool, working;
        final int count, xp;
        Path(obj_id p,String road,int level) throws Exception {
            profession(road);
            pool=pool(road);
            entries=skill_template.getSkillTemplateSkillsByTemplateName(road);
            check(entries.length>0 && entries[0].matches("class_[a-z0-9_]+_phase1_novice"),"roadmap");
            int rest=dataTableGetInt(LEVELS,level-1,"xp_required"), learned=0;
            check(rest>=0,"xp-table");
            Set<String> seen=new HashSet<>();
            for(String entry:entries) {
                int cost=respec.getSkillXpCost(p,entry);
                check(cost>0 && seen.add(entry) && entry.matches("class_[a-z0-9_]+") &&
                    dataTableGetInt(SKILLS,entry,"GOD_ONLY")==0 &&
                    pool.equals(dataTableGetString(SKILLS,entry,"XP_TYPE")),"skill-table");
                if(learned==seen.size()-1 && rest>=cost) { rest-=cost; learned++; }
            }
            count=Math.max(1,learned);
            xp=rest;
            working=count==entries.length?"":entries[count];
        }
    }

    static Result apply(obj_id self,Selection s,Target t,BooleanSupplier current) throws Exception {
        identity(self,s,current);
        Result before=new Result(self);
        check(s.level==before.level && s.roadmap.equals(before.roadmap),"starting-state");
        check(s.body.equals(t.body) && s.body.matches("object/creature/player/[a-z_]+[.]iff"),"body");
        boolean clean="root-only".equals(t.expertise);
        check(clean || "preserve".equals(t.expertise),"expertise-policy");
        boolean change=!s.roadmap.equals(t.roadmap);
        boolean progress=change || s.level!=t.level;
        check(!change || "modify".equals(s.mode),"creation-roadmap");
        int points=budget(t.level);
        boolean root=t.level>9;
        check(root || (!clean && !before.root),"root-conflict");
        Path old=new Path(self,s.roadmap,s.level), next=new Path(self,t.roadmap,t.level);
        List<String> keep=clean?List.of():before.ranks;
        check(keep.size()<=points && (keep.isEmpty() || before.root),"expertise-budget");
        Set<String> trees=new HashSet<>(Arrays.asList(dataTableGetString(
            skill_template.TEMPLATE_TABLE,t.roadmap,"expertiseTrees").split(",")));
        for(String rank:keep) {
            int row=dataTableSearchColumnForString(rank,"NAME",RANKS);
            check(row>=0 && trees.contains(Integer.toString(dataTableGetInt(RANKS,row,"TREE"))) &&
                dataTableGetInt(RANKS,row,"PREREQ_LEVEL")<=t.level,"incompatible-rank");
        }
        Set<String> unchanged=new HashSet<>(before.skills);
        unchanged.removeAll(Arrays.asList(old.entries));
        if(s.roadmap.startsWith("trader_")) unchanged.remove("class_trader");
        if(clean) { unchanged.removeAll(before.ranks); unchanged.remove("expertise"); }
        if(change) {
            for(String entry:next.entries) check(!before.skills.contains(entry),"existing-target-skills");
            if(!old.pool.equals(next.pool)) check(getExperiencePoints(self,next.pool)==0,"target-xp");
        }
        identity(self,s,current);
        if(clean && !before.ranks.isEmpty()) {
            resetExpertises(self);
            check(new Result(self).ranks.isEmpty(),"reset");
        }
        if(progress) {
            for(int i=old.entries.length-1;i>=(change?0:next.count);i--) {
                String entry=old.entries[i];
                if(hasSkill(self,entry)) revokeSkillSilent(self,entry);
                check(!hasSkill(self,entry),"revoke");
            }
            if(old.pool.equals("crafting") && !next.pool.equals("crafting") && hasSkill(self,"class_trader"))
                revokeSkillSilent(self,"class_trader");
            int xp=getExperiencePoints(self,old.pool);
            if(xp>0) grantExperiencePoints(self,old.pool,-xp);
            check(getExperiencePoints(self,old.pool)==0,"clear-roadmap-xp");
            if(change) {
                setSkillTemplate(self,t.roadmap);
                check(t.roadmap.equals(getSkillTemplate(self)) && respec.setRespecVersion(self),"profession");
            }
            for(int i=0;i<next.count;i++) {
                String entry=next.entries[i];
                setWorkingSkill(self,entry);
                if(!hasSkill(self,entry)) check(grantSkill(self,entry),"train");
            }
            setWorkingSkill(self,next.working);
            if(next.pool.equals("crafting") && !hasSkill(self,"class_trader"))
                check(grantSkill(self,"class_trader"),"trader");
            if(next.xp>0) grantExperiencePoints(self,next.pool,next.xp);
            check(getExperiencePoints(self,next.pool)==next.xp && setLevel(self,t.level),"progression");
            skill.setPlayerStatsForLevel(self,t.level);
            skill.recalcPlayerPools(self,true);
        }
        if(root && !hasSkill(self,"expertise")) check(grantSkill(self,"expertise"),"root");
        identity(self,s,current);
        Result after=new Result(self);
        check(after.level==t.level && after.roadmap.equals(t.roadmap) && after.root==root &&
            after.ranks.equals(keep) && after.points==points-keep.size() &&
            after.skills.containsAll(unchanged),"readback");
        for(int i=0;i<next.entries.length;i++)
            check(after.skills.contains(next.entries[i])==(i<next.count),"progression-readback");
        if(change) for(String entry:old.entries) check(!after.skills.contains(entry),"prior-roadmap");
        check(after.skills.contains("class_trader")==next.pool.equals("crafting"),"trader-readback");
        if(progress) check(after.xp==next.xp && next.working.equals(after.working) &&
            (old.pool.equals(next.pool) || getExperiencePoints(self,old.pool)==0),"xp-readback");
        check(current.getAsBoolean(),"assignment-ended");
        return after;
    }
}
