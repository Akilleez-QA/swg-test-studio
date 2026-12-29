    // P10-404. One fresh disposable Medic. Setup only, no attack or proc injection.
    private static void m404Setup(obj_id s,java.util.Map<String,String> r,String phase) throws Exception {
        String[] p=a766Bound(s,r);
        jedi501Require("W9".equals(p[1]) && "medic404".equals(p[2]) && "setup".equals(r.get("channel"))
            && Thread.holdsLock(a766Runs) && a766Runs.get(s.toString())==r,"m404-scope");
        try {m404Prepare(s,r,phase,p);}
        catch(Exception ex) {
            String stage=r.getOrDefault("m404.stage","entry");
            String why=ex instanceof IllegalStateException?ex.getMessage():null;
            if(why!=null && why.matches("m404-[a-z0-9-]{1,42}"))throw ex;
            throw new IllegalStateException("m404-"+stage+"-"+
                (why!=null && why.matches("[a-z0-9-]{1,24}")?why:"unknown"));
        }
    }
    private static void m404Prepare(obj_id s,java.util.Map<String,String> r,String phase,String[] p) throws Exception {
        final String key="weapon_pistol_02_02",proc="expertise_dueterium_rounds_proc",accuracy="expertise_damage_weapon_"+WEAPON_TYPE_PISTOL;
        final String[] ranks={
            "expertise_me_strength_1","expertise_me_strength_2","expertise_me_strength_3","expertise_me_strength_4",
            "expertise_me_carbine_damage_1","expertise_me_carbine_damage_2","expertise_me_carbine_damage_3","expertise_me_carbine_damage_4",
            "expertise_me_dueterium_rounds_1","expertise_me_agility_1","expertise_me_agility_2","expertise_me_agility_3",
            "expertise_me_humanoid_crits_1","expertise_me_humanoid_crits_2","expertise_me_humanoid_crits_3",
            "expertise_me_agility_4","expertise_me_burst_1"};
        r.put("m404.stage","road");
        jedi501Require(!buff.hasBuff(s) && !combat.isInCombat(s) && getCurrentCommand(s)==0
            && pvpGetType(s)==PVPTYPE_NEUTRAL && pvpGetAlignedFaction(s)==0
            && "medic_1a".equals(getSkillTemplate(s)) && !hasObjVar(s,"npe.skippingTutorial"),"m404-ordinary");
        if("start".equals(phase)){
            for(java.util.Map<String,String> other:a766Runs.values())
                jedi501Require(other==r || !other.containsKey("m404.stage"),"m404-busy");
            if(!m1030Startup(s,r,p))return;
            m915Road(s,r,true,0);
            jedi501Require(!isIdValid(getObjectInSlot(s,"hold_r")) && !isIdValid(getObjectInSlot(s,"hold_l"))
                && getDefaultWeapon(s).equals(getCurrentWeapon(s)),"m404-hands");
            jedi501Require(m915Points(40)>=ranks.length && respec.autoLevelPlayer(s,40,false),"m404-level");
            a766Queue(s,r,"m915-settle",2f);return;
        }
        if("m915-settle".equals(phase)||"m1015-root".equals(phase)||"m404-train".equals(phase)){
            int n=m915Road(s,r,false,0);
            if(n<0)return;
            jedi501Require(n==0 && getLevel(s)==40 && m915Points(40)>=ranks.length,"m404-points");
            if(!"m404-train".equals(phase)){a766Queue(s,r,"m404-train",.5f);return;}
            r.put("m404.stage","train");
            jedi501Require(!hasCommand(s,"me_burst_1") && getEnhancedSkillStatisticModifierUncapped(s,proc)==0
                && getEnhancedSkillStatisticModifierUncapped(s,accuracy)==0,"m404-baseline");
            for(int i=0;i<ranks.length;i++)
                jedi501Require(!hasSkill(s,ranks[i]) && grantSkill(s,ranks[i]) && hasSkill(s,ranks[i]),"m404-rank-"+(i+1));
            a766Queue(s,r,"m404-gun",2f);return;
        }
        r.put("m404.stage","skills");
        jedi501Require(getLevel(s)==40 && hasSkill(s,"expertise") && hasCommand(s,"me_burst_1"),"m404-command");
        for(int i=2;i<=5;i++)jedi501Require(!hasCommand(s,"me_burst_"+i),"m404-upgrade");
        java.util.Set<String> required=new java.util.HashSet<>(java.util.Arrays.asList(ranks));
        for(String name:getSkillListingForPlayer(s))if(name.startsWith("expertise_"))
            jedi501Require(required.remove(name) && hasSkill(s,name),"m404-extra");
        jedi501Require(required.isEmpty(),"m404-missing");
        Vector current=utils.getResizeableStringArrayScriptVar(s,"currentProcList");
        jedi501Require(current!=null && current.size()==1 && current.contains(proc),"m404-proc-list");
        int bonus=getSkillStatisticModifier(s,accuracy),total=getEnhancedSkillStatisticModifierUncapped(s,accuracy);
        int chance=getEnhancedSkillStatisticModifierUncapped(s,proc);
        jedi501Require(chance==5 && getSkillStatisticModifier(s,proc)==5,"m404-proc-mod");
        r.put("m404.stage","supply");
        obj_id bag=utils.getInventoryContainer(s);
        jedi501Require(jedi501Local(bag) && s.equals(getContainedBy(bag)) && !isIdValid(getObjectInSlot(s,"hold_l")),"m404-bag");
        if("m404-gun".equals(phase)){
            jedi501Require(!r.containsKey("weapon") && !isIdValid(getObjectInSlot(s,"hold_r"))
                && getVolumeFree(bag)>=2 && m908Gear(s).equals(r.get("m915.gear")),"m404-stock");
            obj_id gun=script.library.static_item.createNewItemFunction(key,s);
            a766Track(s,r,gun,"weapon");
            a766Once(p[3],"pistol404.id",r.get("sha")+"|"+gun);
            jedi501Require(bag.equals(getContainedBy(gun)),"m404-created");
            a766Queue(s,r,"m404-fit",1f);return;
        }
        r.put("m404.stage","equip");
        obj_id w=a766Object(r,"weapon");
        jedi501Require(key.equals(getStaticItemName(w)) && "object/weapon/ranged/pistol/pistol_cdef_npe.iff".equals(getTemplateName(w))
            && getWeaponType(w)==WEAPON_TYPE_PISTOL && WEAPON_TYPE_PISTOL==2,"m404-pistol");
        combat_engine.weapon_data data=weapons.getNewWeaponData(w);
        if(data==null && "m404-fit".equals(phase) && !utils.hasScriptVar(w,"dctWeaponStats")
            && r.putIfAbsent("m404.cache","1")==null && System.currentTimeMillis()+1000L<Long.parseLong(p[10])) {
            a766Queue(s,r,phase,.5f);return;
        }
        jedi501Require(data!=null && w.equals(data.id) && data.weaponType==WEAPON_TYPE_PISTOL,"m404-record");
        jedi501Require(combat.checkWeaponCerts(s,data,false),"m404-cert");
        jedi501Require(Float.isFinite(data.maxRange) && data.maxRange>0,"m404-range");
        if("m404-fit".equals(phase)){
            jedi501Require(bag.equals(getContainedBy(w)) && !isIdValid(getObjectInSlot(s,"hold_r"))
                && equip(w,s,"hold_r"),"m404-equip");
            a766Queue(s,r,"m404-site",1f);return;
        }
        jedi501Require(w.equals(getCurrentWeapon(s)) && w.equals(getObjectInSlot(s,"hold_r"))
            && s.equals(getContainedBy(w)),"m404-worn");
        r.put("m404.stage","site");
        dictionary row=utils.dataTableGetRow(create.CREATURE_TABLE,"dewback");
        jedi501Require(row!=null,"m404-row-lookup");
        jedi501Require("dewback".equals(row.getString("creatureName")),"m404-row-name");
        jedi501Require("dewback_hue.iff".equals(row.getString("template")),"m404-row-template");
        jedi501Require(row.getInt("BaseLevel")==17,"m404-row-level");
        jedi501Require(row.getInt("isSpecialForces")==0,"m404-row-faction");
        jedi501Require(row.getInt("invulnerable")==0,"m404-row-invulnerable");
        if("m404-site".equals(phase)) {
            if(getHealth(s)<getMaxHealth(s) || getAction(s)<getMaxAction(s)) {a766Queue(s,r,phase,.5f);return;}
            r.put("m404.weapon",w.toString());r.put("m404.gear",m908Gear(s));
            r.put("pair",m403Choose(s));
            location[] pts=jedi664Pair(a766SiteKeys(),r.get("pair"));
            c838Clear(s,pts[0],null);c838Clear(s,pts[1],null);
            a766Place(s,r,pts[0]);
            return;
        }
        r.put("m404.stage","arrival");
        location[] pts=jedi664Pair(a766SiteKeys(),r.get("pair"));
        jedi501Require(w.toString().equals(r.get("m404.weapon")),"m404-arrival-weapon");
        jedi501Require(m908Gear(s).equals(r.get("m404.gear")),"m404-arrival-gear");
        jedi501Require("1".equals(r.get("arrival")),"m404-arrival-move");
        jedi501Require(getHealth(s)>0,"m404-arrival-health");
        jedi501Require(getHealth(s)==getMaxHealth(s),"m404-arrival-hp");
        jedi501Require(getAction(s)==getMaxAction(s),"m404-arrival-action");
        jedi501Require(b825Distance(getWorldLocation(s),pts[0])<=.25,"m404-arrival-position");
        if("arriving".equals(phase)) {
            jedi501Alone(s,null,pts[0]);jedi501Alone(s,null,pts[1]);
            c838Clear(s,pts[0],null);c838Clear(s,pts[1],null);
            jedi501Require(canSee(s,pts[1]),"m404-site-sight");
            jedi501Require(setYaw(s,0f),"m404-site-yaw");
            jedi501Require(!r.containsKey("npc"),"m404-site-tracked");
            r.put("m404.stage","spawn");
            obj_id target=create.object("dewback",pts[1],17,true);
            a766Track(s,r,target,"npc");
            a766Once(p[3],"target404.id",r.get("sha")+"|"+target);
            jedi501Require(isMob(target),"m404-owner-mob");
            jedi501Require("dewback".equals(getCreatureName(target)),"m404-owner-profile");
            jedi501Require(!isIdValid(getMaster(target)),"m404-owner-master");
            jedi501Require(!isIdValid(getOwner(target)) || target.equals(getOwner(target)),"m404-owner-owner");
            jedi501Require(!pet_lib.isPet(target),"m404-owner-pet");
            jedi501Require(!beast_lib.isBeast(target),"m404-owner-beast");
            setHomeLocation(target,pts[1]);setCreatureStatic(target,true);
            a766Queue(s,r,"m404-ready",1f);
            return;
        }
        jedi501Require("m404-ready".equals(phase),"m404-phase");
        r.put("m404.stage","target");
        obj_id n=a766Object(r,"npc");
        jedi501Require(isMob(n),"m404-npc-mob");
        jedi501Require("dewback".equals(getCreatureName(n)),"m404-npc-profile");
        jedi501Require(getLevel(n)==17,"m404-npc-level");
        jedi501Require(!isIdValid(getMaster(n)),"m404-npc-master");
        jedi501Require(!isIdValid(getOwner(n)) || n.equals(getOwner(n)),"m404-npc-owner");
        jedi501Require(!pet_lib.isPet(n),"m404-npc-pet");
        jedi501Require(!beast_lib.isBeast(n),"m404-npc-beast");
        jedi501Require(!isDead(n),"m404-npc-dead");
        jedi501Require(!isIncapacitated(n),"m404-npc-incap");
        jedi501Require(!isInvulnerable(n),"m404-npc-invulnerable");
        jedi501Require(!combat.isInCombat(n),"m404-npc-combat");
        jedi501Require(isInWorldCell(n),"m404-npc-cell");
        jedi501Require(getHealth(n)>0,"m404-npc-health");
        jedi501Require(getHealth(n)==getMaxHealth(n),"m404-npc-hp");
        jedi501Require(!buff.hasBuff(n),"m404-npc-buff");
        jedi501Require(!isOnHateList(n,s),"m404-npc-listed");
        jedi501Require(getHate(n,s)==0,"m404-npc-hate");
        jedi501Require(b825Distance(getWorldLocation(n),pts[1])<=.25,"m404-npc-position");
        jedi501Alone(s,n,pts[0]);jedi501Alone(s,n,pts[1]);
        c838Clear(s,pts[0],n);c838Clear(s,pts[1],n);
        r.put("m404.stage","clear");
        float d=getDistance(s,n),pos=getDistance(getLocation(s),getLocation(n)),reach=data.maxRange;
        jedi501Require(Float.isFinite(d) && d>=0 && d<=reach,"m404-target-distance");
        jedi501Require(pos>=2.5f && pos<=3.5f,"m404-target-position");
        jedi501Require(pvpCanAttack(s,n),"m404-target-legal");
        jedi501Require(canSee(s,n),"m404-target-sight");
        jedi501Require(canSee(n,s),"m404-target-back");
        r.put("m404.stage","receipt");
        a766Ready(s,r,",\"profession\":\"medic_1a\",\"level\":"+getLevel(s)+",\"learned\":17,\"proc\":"+chance
            +",\"procActive\":true,\"burst\":\"me_burst_1\",\"modKey\":\""+accuracy+"\",\"modBase\":"+bonus+",\"modTotal\":"+total
            +",\"weapon\":\""+w+"\",\"staticKey\":\""+key+"\",\"weaponType\":"+getWeaponType(w)+",\"certified\":true"
            +",\"npc\":\""+n+"\",\"npcLevel\":17,\"legalNpc\":true,\"inRange\":true,\"lineOfSight\":true,\"isolated\":true,\"distance\":"+d+",\"positionDistance\":"+pos);
    }
