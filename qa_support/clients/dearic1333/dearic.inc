    private static String d1335Ordinary(obj_id s,String scene) throws Exception {
        if(!(jedi501Local(s) && isPlayer(s) && isPlayerConnected(s))) return "ordinary-authority";
        if(!isPlayerActive(s)) return "ordinary-inactive";
        if(isGod(s) || getGodLevel(s)!=0 || isUsingAdminLogin(s)) return "ordinary-privilege";
        if(!(isInWorld(s) && isInWorldCell(s) && scene.equals(getLocation(s).area))) return "ordinary-world";
        if(isDead(s) || isIncapacitated(s)) return "ordinary-state";
        if(isIdValid(getMountId(s)) || isIdValid(getGroupObject(s)) || isIdValid(space_transition.getContainingShip(s)))
            return "ordinary-attached";
        if(isInSecureTrade(s) || factions.isPVPStatusChanging(s) || pvpHasAnyTempEnemyFlags(s)) return "ordinary-conflict";
        if(hasObjVar(s,"clickRespec") || hasObjVar(s,"npcRespec.inProgress") || utils.hasScriptVar(s,"respec.conceal")
            || hasObjVar(s,"teleportFixup") || hasObjVar(s,"qaFlight343") || hasObjVar(s,"qaFlight0325")) return "ordinary-busy";
        if(getState(s,STATE_SITTING_ON_CHAIR)!=0 || !(getPosture(s)==POSTURE_UPRIGHT || getPosture(s)==POSTURE_SITTING))
            return "ordinary-posture";
        if(combat.isInCombat(s)) return "ordinary-combat";
        if(!jedi501Local(getPlayerObject(s))) return "ordinary-authority";
        if(hasCondition(s,CONDITION_INVULNERABLE) || (getCondition(s)&CONDITION_INVULNERABLE)!=0) return "ordinary-condition";
        return isInvulnerable(s) || isAggroImmune(s) ? "ordinary-immunity" : null;
    }

    private static String d1335XYZ(location q) throws Exception {
        jedi501Require(q!=null && Float.isFinite(q.x) && Float.isFinite(q.y) && Float.isFinite(q.z)
            && !isIdValid(q.cell) && getCurrentSceneName().equals(q.area),"dearic-world");
        return "["+q.x+","+q.y+","+q.z+"]";
    }
    private static void d1335Quiet() throws Exception {
        String ev=getCurrentUniverseWideEvents();
        jedi501Require(ev!=null && !ev.toLowerCase(java.util.Locale.ROOT).matches(".*(race|dearic|invasion|celebrat).*")
            && !holiday.isEndgameEnabled() && !script.library.gcw.invasionIsValidAndEngaged(),"dearic-event");
    }
    private static location d1335Ground(float x,float z) throws Exception {
        float y=getHeightAtLocation(x,z);
        location q=new location(x,y,z,getCurrentSceneName());
        d1335XYZ(q);
        jedi501Require(y!=0 && !isBelowWater(q),"dearic-ground");
        location g=getGoodLocationAvoidCollidables(2f,2f,new location(x-1,y,z-1,q.area),
            new location(x+1,y,z+1,q.area),false,false,2f);
        jedi501Require(g!=null && !isIdValid(g.cell) && q.area.equals(g.area) && g.x==x && g.z==z
            && Math.abs(y-g.y)<=.25,"dearic-footing");
        return q;
    }
    private static void d1335Sweep(obj_id s,float radius,location a,location b,boolean before,boolean sight) throws Exception {
        d1335XYZ(a);d1335XYZ(b);
        double dx=(double)b.x-a.x,dz=(double)b.z-a.z,sq=dx*dx+dz*dz;
        jedi501Require(sq<=2.25 && Float.isFinite(radius) && radius>=0,"dearic-length");
        int count=Math.max(1,(int)Math.ceil(Math.sqrt(sq)*4));
        float body=Math.max(.6f,radius);
        location prev=null;
        for(int k=0;k<=count;k++){
            location q=d1335Ground((float)(a.x+dx*k/count),(float)(a.z+dz*k/count));
            if(k==0 || k==count)jedi501Require(b825Distance(q,k==0?a:b)<=.12,"dearic-height");
            if(prev!=null)jedi501Require(Math.abs(prev.y-q.y)<=.25,"dearic-slope");
            if(before)for(float h:new float[]{.7f,1.3f})
                jedi501Require(!getCollidesWithObject(new location(q.x,q.y+h,q.z,q.area),.65f),"dearic-solid");
            prev=q;
        }
        obj_id[] near=getObjectsInRange(a,32f),crowd=getCreaturesInRange(b,16f);
        jedi501Require(near!=null && crowd!=null,"dearic-query");
        for(obj_id o:crowd)jedi501Require(!before && s.equals(o),"dearic-traffic");
        for(obj_id o:near){
            if(!before && s.equals(o))continue;
            jedi501Require(jedi501Local(o) && o.isInitialized(),"dearic-local");
            if(!isInWorldCell(o) || (!before && s.equals(getTopMostContainer(o))))continue;
            location u=getWorldLocation(o);
            d1335XYZ(u);
            float r=getObjectCollisionRadius(o);
            double t=sq==0?0:Math.min(1,Math.max(0,((u.x-a.x)*dx+(u.z-a.z)*dz)/sq));
            jedi501Require(isInWorld(o) && !isIdValid(getContainedBy(o)) && Float.isFinite(r) && r>=0
                && Math.hypot(u.x-a.x-t*dx,u.z-a.z-t*dz)>body+r,"dearic-blocked");
        }
        if(sight && sq>0)jedi501Require(canSee(s,new location(b.x,b.y+1.5f,b.z,b.area)),"dearic-sight");
    }
    private static boolean d1335Stop(int n){return n==35 || n==62 || n==79 || n==106;}
    private static location d1335Point(int n) throws Exception {
        jedi501Require(n>=0 && n<=106 && "talus".equals(getCurrentSceneName()),"dearic-point");
        int[] x={44,88,56,70,88},z={-3002,-3010,-3024,-3040,-3010},moves={34,26,16,26};
        for(int i=0;i<4;i++){
            if(n<=moves[i])return d1335Ground((float)(x[i]+(x[i+1]-x[i])*(double)n/moves[i]),
                (float)(z[i]+(z[i+1]-z[i])*(double)n/moves[i]));
            n-=moves[i]+1;
        }
        return d1335Ground(88,-3010);
    }
    private static location d1335Pose(obj_id s,location want,boolean rest) throws Exception {
        String why=d1335Ordinary(s,want.area);
        jedi501Require(why==null,why);
        location q=getLocation(s),w=getWorldLocation(s);
        d1335XYZ(q);d1335XYZ(w);d1335XYZ(want);
        jedi501Require(getCurrentCommand(s)==0 && getPosture(s)==POSTURE_UPRIGHT && !isIdValid(getContainedBy(s))
            && (!rest || getLocomotion(s)==LOCOMOTION_STANDING) && getState(s,STATE_SWIMMING)==0
            && !isOnAFloor(s) && !isBelowWater(q) && !isBelowWater(w) && !hasObjVar(s,"npe.skippingTutorial")
            && pvpGetAlignedFaction(s)==0 && pvpGetType(s)==PVPTYPE_NEUTRAL
            && b825Distance(q,w)<=.12 && b825Distance(q,want)<=.12 && b825Distance(w,want)<=.12,"dearic-pose");
        return q;
    }
    private static String[] d1335Permit(java.nio.file.Path dir,String id) throws Exception {
        String raw=j745Read(dir,"request.permit");
        String[] p=a766Parse(raw,j745Read(dir,"creation.proof"),id,System.currentTimeMillis());
        jedi501Require("W3".equals(p[1]) && "dearic1194".equals(p[2]) && id.equals(p[3])
            && raw.equals(j745Read(dir,"setup.used")),"dearic-scope");
        return p;
    }
    private static String d1335Pack(location q){return q.x+"|"+q.y+"|"+q.z;}
    private static location d1335Parse(String packed,String area){
        String[] a=packed.split("[|]",-1);
        return new location(Float.parseFloat(a[0]),Float.parseFloat(a[1]),Float.parseFloat(a[2]),area);
    }
    private static String d1335Origin(java.nio.file.Path d) throws Exception {
        String out=j745Read(d,"dearic.out");
        String[] a=out.split("[|]",-1);
        jedi501Require(a.length==5 && a[4].equals(jedi501Seal(j745Read(d,"request.permit"))),"dearic-origin");
        return out;
    }
    private static String d1335Request(java.nio.file.Path d,boolean back) throws Exception {
        String out=d1335Origin(d);
        if(!back)return out;
        String req=j745Read(d,"dearic.back");
        jedi501Require(req.equals(jedi501Seal(out)+"|"+jedi501Seal(j745Read(d,"dearic.land"))+"|"
            +jedi501Seal(j745Read(d,"read.106.json"))+"|"+jedi501Seal(j745Read(d,"read.107.used")))
            && j745Read(d,"read.107.used").equals(j745Read(d,"read.107.arm")),"dearic-return");
        return req;
    }
    // Planet-local only. No caller-supplied position, response or move.
    public static int d1335Planet(obj_id self,dictionary data) throws InterruptedException {
        try {
            String scene=getCurrentSceneName();
            boolean back="tatooine".equals(scene);
            if(data==null || !(back || "talus".equals(scene)) || !self.equals(getSelf())
                || !self.equals(getPlanetByName(scene)) || !jedi501Local(self))return SCRIPT_CONTINUE;
            String id=data.getString("subject");
            java.nio.file.Path d=a766Dir(id);
            d1335Permit(d,id);
            String pin=jedi501Seal(d1335Request(d,back)),label=back?"dearic.home":"dearic.in";
            jedi501Require(pin.equals(data.getString("pin")) && java.nio.file.Files.notExists(d.resolve(label),jedi501No),"dearic-used");
            String reply;
            try {
                String out=d1335Origin(d);
                float radius=Float.parseFloat(out.split("[|]")[3]);
                d1335Quiet();
                location q=back?d1335Parse(out,scene):d1335Point(0);
                d1335Sweep(null,radius,q,q,true,false);
                reply=d1335Pack(q)+"|"+System.currentTimeMillis();
            } catch(Exception stop){
                String why=stop.getMessage();
                reply=why!=null && why.matches("dearic-[a-z-]+")?why:"dearic-unknown";
            }
            a766Once(id,label,pin+"|"+reply);
        } catch(Exception closed){ /* sender holds without a matched receipt */ }
        return SCRIPT_CONTINUE;
    }
    private static location d1335Receipt(java.nio.file.Path d,boolean back,long max) throws Exception {
        String[] a=j745Read(d,back?"dearic.home":"dearic.in").split("[|]",-1);
        jedi501Require(a[0].equals(jedi501Seal(d1335Request(d,back))),"dearic-pin");
        if(a.length==2 && a[1].matches("dearic-[a-z-]+"))throw new IllegalStateException(a[1]);
        jedi501Require(a.length==5,"dearic-receipt");
        long age=System.currentTimeMillis()-Long.parseLong(a[4]);
        location q=d1335Parse(a[1]+"|"+a[2]+"|"+a[3],back?"tatooine":"talus");
        jedi501Require(age>=0 && age<=max && Float.isFinite(q.y) && (back?
            d1335Pack(q).equals(d1335Pack(d1335Parse(d1335Origin(d),"tatooine"))):q.x==44 && q.z==-3002),"dearic-stale");
        return q;
    }
    private static void d1335Send(obj_id s,java.util.Map<String,String> r,boolean back) throws Exception {
        String id=s.toString();
        java.nio.file.Path d=a766Dir(id);
        location q=d1335Pose(s,back?d1335Point(106):getLocation(s),true);
        d1335Sweep(s,getObjectCollisionRadius(s),q,q,false,false);
        String raw=back?jedi501Seal(d1335Origin(d))+"|"+jedi501Seal(j745Read(d,"dearic.land"))+"|"
            +jedi501Seal(c838Record(r,"read.106.json"))+"|"+jedi501Seal(c838Record(r,"read.107.used")):
            d1335Pack(q)+"|"+getObjectCollisionRadius(s)+"|"+r.get("sha");
        obj_id planet=getPlanetByName(back?"tatooine":"talus");
        jedi501Require(isIdValid(planet),"dearic-planet");
        a766Once(id,back?"dearic.back":"dearic.out",raw);
        dictionary msg=new dictionary();
        msg.put("subject",id);msg.put("pin",jedi501Seal(raw));
        r.put("sent",Long.toString(System.currentTimeMillis()));
        messageTo(planet,"dearic1335Probe",msg,0f,false);
        a766Queue(s,r,back?"d-back":"d-out",.1f);
    }
    private static void d1335Arrival(obj_id s) {
        try {
            if(!jedi501Local(s) || !isPlayer(s) || !s.equals(getSelf()))return;
            String scene=getLocation(s).area;
            boolean back="tatooine".equals(scene);
            if(!back && !"talus".equals(scene))return;
            String id=s.toString(),label=back?"dearic.home":"dearic.in";
            if(!java.nio.file.Files.isRegularFile(a766Root.resolve(id).resolve(label),jedi501No))return;
            java.nio.file.Path dir=a766Dir(id);
            if(!java.nio.file.Files.notExists(dir.resolve(back?"dearic.end":"dearic.land"),jedi501No))return;
            dictionary msg=new dictionary();
            msg.put("pin",jedi501Seal(j745Read(dir,label)));
            if(!hasMessageTo(s,"dearic1335Claim"))messageTo(s,"dearic1335Claim",msg,.5f,false);
        } catch(Exception closed){ /* no authority */ }
    }
    public int dearic1335Claim(obj_id self,dictionary data) throws InterruptedException {
        synchronized(a766Runs){
            String id=self.toString();
            if(data==null || !jedi501Local(self) || !isPlayer(self) || !self.equals(getSelf()) || a766Runs.containsKey(id))return SCRIPT_CONTINUE;
            java.util.Map<String,String> r=null;
            try {
                java.nio.file.Path d=a766Dir(id);
                String[] p=d1335Permit(d,id);
                String scene=getCurrentSceneName();
                boolean back="tatooine".equals(scene);
                String pin=jedi501Seal(j745Read(d,back?"dearic.home":"dearic.in"));
                jedi501Require((back || "talus".equals(scene)) && scene.equals(getLocation(self).area)
                    && pin.equals(data.getString("pin")) && a766Runs.size()<10,"dearic-link");
                location q=d1335Receipt(d,back,30000);
                if(!isPlayerConnected(self) || !isPlayerActive(self)){
                    messageTo(self,"dearic1335Claim",data,.5f,false);return SCRIPT_CONTINUE;
                }
                for(java.util.Map<String,String> other:a766Runs.values())
                    jedi501Require(!p[7].equals(other.get("nonce")) && p[5].equals(other.get("generation")),"collision");
                r=new java.util.HashMap<>();
                String raw=j745Read(d,"request.permit");
                r.put("permit",raw);r.put("sha",jedi501Seal(raw));r.put("channel",back?"read.107":"setup");
                r.put("expires",p[10]);r.put("nonce",p[7]);r.put("generation",p[5]);
                r.put("origin",d1335Origin(d));r.put("want",d1335Pack(q));
                a766Bound(self,r);
                a766Once(id,back?"dearic.end":"dearic.land",pin);
                a766Runs.put(id,r);
                a766Queue(self,r,back?"d-end":"d-land",.5f);
            } catch(Exception stop){if(r!=null)a766Close(self,r,stop);}
        }
        return SCRIPT_CONTINUE;
    }
    private static void d1335Tick(obj_id s,java.util.Map<String,String> r,String phase) throws Exception {
        String[] p=a766Bound(s,r);
        jedi501Require(Thread.holdsLock(a766Runs) && r==a766Runs.get(s.toString()) && "W3".equals(p[1])
            && "dearic1194".equals(p[2]),"dearic-role");
        boolean start="start".equals(phase),out="d-out".equals(phase),back="d-back".equals(phase);
        boolean home="d-end".equals(phase),landing="d-land".equals(phase);
        String scene=start || out || home?"tatooine":"talus";
        jedi501Require(scene.equals(getCurrentSceneName()),"dearic-scene");
        d1335Quiet();
        if(start || home || landing){
            String why=d1335Ordinary(s,scene);
            if("ordinary-immunity".equals(why) || "ordinary-condition".equals(why)){
                a766Queue(s,r,phase,.5f);return;
            }
            jedi501Require(why==null,why);
        }
        if(start){jedi501Require(System.currentTimeMillis()-Long.parseLong(p[9])<180000L,"dearic-admission");d1335Send(s,r,false);return;}
        java.nio.file.Path dir=a766Dir(s.toString());
        if(out || back){
            jedi501Require(System.currentTimeMillis()-Long.parseLong(r.get("sent"))<=15000,"dearic-time");
            if(java.nio.file.Files.notExists(dir.resolve(back?"dearic.home":"dearic.in"),jedi501No)){
                a766Queue(s,r,phase,.1f);return;
            }
            location q=d1335Receipt(dir,back,2000);
            location origin=d1335Pose(s,back?d1335Point(106):d1335Parse(d1335Origin(dir),scene),true);
            d1335Sweep(s,getObjectCollisionRadius(s),origin,origin,false,false);
            jedi501Require(Float.compare(getObjectCollisionRadius(s),Float.parseFloat(d1335Origin(dir).split("[|]")[3]))==0,"dearic-body");
            a766Bound(s,r);
            jedi501Require(d1335Pack(q).equals(d1335Pack(d1335Receipt(dir,back,2000))),"dearic-drift");
            jedi501Require(a766Runs.remove(s.toString(),r),"dearic-transfer");
            warpPlayer(s,q.area,q.x,q.y,q.z,null,0,0,0,"",true);
            return;
        }
        jedi501Require(home || landing || "d-step".equals(phase),"dearic-phase");
        int n=home?107:landing?0:Integer.parseInt(r.get("index"));
        String label=r.get("channel");
        jedi501Require(n>=0 && n<=107 && (n==0?"setup":"read."+n).equals(label)
            && d1335Origin(dir).equals(r.get("origin")),"dearic-order");
        if(!home && !landing){
            String cmd=c838Arm(r,label);
            if(cmd==null){a766Queue(s,r,phase,.1f);return;}
            String prior=c838Record(r,n==1?"setup.json":"read."+(n-1)+".json");
            jedi501Require(cmd.equals("A766|"+r.get("sha")+"|"+p[7]+"|"+jedi501Seal(prior)+"|"+n),"dearic-arm");
            c838Used(r,label,cmd);
            if(n==107){c838Proof(r,"read.107");d1335Send(s,r,true);return;}
        }
        location want=d1335Parse(r.get("want"),scene);
        location at=d1335Pose(s,want,home || landing || d1335Stop(n));
        if(!home)jedi501Require(b825Distance(at,d1335Point(n))<=.12,"dearic-track");
        if(n==62)jedi501Require(Math.hypot(at.x-425,at.z+3000)<=400,"dearic-circle");
        location prev=home || landing?at:d1335Parse(r.get("last"),scene);
        d1335Sweep(s,getObjectCollisionRadius(s),prev,at,false,false);
        String action=home?"done":n==106?"return":d1335Stop(n+1)?"stop":"walk";
        location next=null;
        if(n<106){
            next=d1335Stop(n+1)?at:d1335Point(n+1);
            d1335Sweep(s,getObjectCollisionRadius(s),at,next,false,true);
            r.put("last",d1335Pack(at));r.put("want",d1335Pack(next));
        }
        String local=d1335XYZ(at),world=d1335XYZ(getWorldLocation(s));
        String origin="["+r.get("origin").split("[|]")[0]+","+r.get("origin").split("[|]")[1]+","+r.get("origin").split("[|]")[2]+"]";
        String fields=",\"scene\":\""+scene+"\",\"parent\":\"0\",\"cell\":\"0\",\"index\":"+n
            +",\"x\":"+at.x+",\"y\":"+at.y+",\"z\":"+at.z+",\"posture\":"+getPosture(s)
            +",\"local\":"+local+",\"world\":"+world+",\"world_xyz\":"+world+",\"home_xyz\":"+origin
            +",\"ground\":true,\"cleared\":true,\"quiet\":true,\"obstruction\":false,\"visibility\":null"
            +",\"action\":\""+action+"\",\"next_xyz\":"+(next==null?"null":d1335XYZ(next));
        a766Bound(s,r);
        String result=c838Ready(r,label,fields);
        if(home){a766Close(s,r,null);return;}
        if(landing)r.put("ready",result);
        r.put("index",Integer.toString(n+1));r.put("channel","read."+(n+1));
        a766Queue(s,r,"d-step",.1f);
    }
