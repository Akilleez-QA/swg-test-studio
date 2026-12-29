        obj_id planet=holiday.getEndgameStateObject();
        jedi501Require(isIdValid(planet) && planet.getValue()>1 && planet.equals(getPlanetByName("tatooine")),"wayfar-planet-id");
        String out=run.get("sha")+"|"+planet+"|"+System.currentTimeMillis();
        String pin=jedi501Seal(out);
        run.put("wayfar.out",out);
        w1439Write(p[3],"wayfar.out",out);
        dictionary msg=new dictionary();
        msg.put("subject",p[3]);
        msg.put("pin",pin);
        jedi501Require(messageTo(planet,"wayfar1439Probe",msg,0f,false),"wayfar-send");
        a766Queue(self,run,"wayfar-return",.1f);
    }
    private static String w1439Verify(String id,obj_id planet,String pin,long now) throws Exception {
        java.nio.file.Path d=a766Dir(id);
        String raw=j745Read(d,"request.permit");
        String[] p=a766Parse(raw,j745Read(d,"creation.proof"),id,now);
        String out=j745Read(d,"wayfar.out");
        String[] parts=out.split("[|]",-1);
        jedi501Require("W2".equals(p[1]) && "wayfar1163".equals(p[2]) && id.equals(p[3])
            && raw.equals(j745Read(d,"setup.used")) && java.nio.file.Files.notExists(d.resolve("setup.json"),jedi501No)
            && parts.length==3 && parts[0].equals(jedi501Seal(raw)) && pin.equals(jedi501Seal(out))
            && isIdValid(planet) && planet.getValue()>1 && parts[1].equals(planet.toString())
            && planet.equals(holiday.getEndgameStateObject()) && "tatooine".equals(getCurrentSceneName()),"wayfar-request");
        long sent=Long.parseLong(parts[2]);
        jedi501Require(sent>=Long.parseLong(p[9]) && sent<=now && now-sent<=5000L && now<Long.parseLong(p[10]),"wayfar-expired");
        return out;
    }
    public static int w1439Planet(obj_id self,dictionary msg) throws InterruptedException {
        try {
            if(msg==null || !self.equals(getSelf()) || !self.equals(getPlanetByName("tatooine"))
                || !jedi501Local(self) || !"tatooine".equals(getCurrentSceneName()))return SCRIPT_CONTINUE;
            String id=msg.getString("subject"),pin=msg.getString("pin");
            if(!a766Digest(pin))return SCRIPT_CONTINUE;
            String out=w1439Verify(id,self,pin,System.currentTimeMillis());
            w1439Write(id,"wayfar.used",pin);
            obj_id planet=self;
            String result;
            try {
                jedi501Require("false".equals(getConfigSetting("GameServer","lifeday"))
                    && getConfigSetting("GameServer","lifedayYear")==null,"wayfar-config");
@@SNAPSHOT@@
                jedi501Require(year==null && !active && "false".equals(getConfigSetting("GameServer","lifeday"))
                    && getConfigSetting("GameServer","lifedayYear")==null,"wayfar-disabled");
                result=marker+"|"+at+"|"+member+"|null|false|"+pending;
            } catch(Exception hold) {
                String reason=hold.getMessage();
                result=reason!=null && reason.matches("wayfar-[a-z-]{1,32}")?reason:"wayfar-unknown";
            }
            jedi501Require(self.equals(getSelf()) && jedi501Local(self)
                && out.equals(w1439Verify(id,self,pin,System.currentTimeMillis()))
                && pin.equals(j745Read(a766Dir(id),"wayfar.used")),"wayfar-binding");
            w1439Write(id,"wayfar.in",pin+"|"+result);
        } catch(Exception closed) { /* No matching evidence means hold. */ }
        return SCRIPT_CONTINUE;
    }
    private static void w1439Return(obj_id self,java.util.Map<String,String> run) throws Exception {
        String id=self.toString();
        jedi501Require(Thread.holdsLock(a766Runs) && a766Runs.get(id)==run
            && "wayfar-return".equals(run.get("phase")) && "setup".equals(run.get("channel"))
            && "1".equals(run.get("wayfar1394.used")) && !run.containsKey("token")
            && !run.containsKey("ready") && !run.containsKey("arm")
            && jedi577Ordinary(self)==null && !hasObjVar(self,"npe.skippingTutorial"),"wayfar-return");
        String[] p=a766Bound(self,run);
        jedi501Require("W2".equals(p[1]) && "wayfar1163".equals(p[2]) && id.equals(p[3])
            && p[5].equals(run.get("generation")) && p[7].equals(run.get("nonce"))
            && jedi501Seal(run.get("permit")).equals(run.get("sha")),"wayfar-actor");
        obj_id planet=holiday.getEndgameStateObject();
        String out=run.get("wayfar.out"),pin=jedi501Seal(out);
        jedi501Require(out.equals(w1439Verify(id,planet,pin,System.currentTimeMillis())),"wayfar-origin");
        java.nio.file.Path d=a766Dir(id);
        if(java.nio.file.Files.notExists(d.resolve("wayfar.in"),jedi501No)) {
            a766Queue(self,run,"wayfar-return",.1f);
            return;
        }
        String raw=j745Read(d,"wayfar.in");
        String[] a=raw.split("[|]",-1);
        jedi501Require(pin.equals(j745Read(d,"wayfar.used")) && pin.equals(a[0]),"wayfar-pin");
        if(a.length==2 && a[1].matches("wayfar-[a-z-]{1,32}"))throw new IllegalStateException(a[1]);
        jedi501Require(a.length==7 && a[1].matches("-?[1-9][0-9]{0,18}") && a[2].matches("[1-9][0-9]{12}")
            && a[3].matches("true|false") && "null".equals(a[4]) && "false".equals(a[5])
            && a[6].matches("-1|0|[1-9][0-9]{0,2}"),"wayfar-format");
        long marker=Long.parseLong(a[1]),at=Long.parseLong(a[2]);
        boolean member=Boolean.parseBoolean(a[3]),active=false;
        String year=null;
        int pending=Integer.parseInt(a[6]);
        long now=System.currentTimeMillis();
        jedi501Require(marker!=1 && marker!=-1 && marker!=planet.getValue() && marker!=self.getValue()
            && pending<=730 && at>=Long.parseLong(out.split("[|]")[2]) && at<=now
            && raw.equals(j745Read(d,"wayfar.in")) && out.equals(w1439Verify(id,planet,pin,now))
            && java.util.Arrays.equals(p,a766Bound(self,run)) && jedi577Ordinary(self)==null,"wayfar-drift");
@@FIELDS@@
    }
