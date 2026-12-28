// BANNER636A1851. No command, no city or player writes. Only the normal
// inventory item and its original menu script participate in the test.
private static final String B636_SCOPE="@SCOPE@", B636_OWNER="@OWNER@";
private static final String B636_KEY="item_pgc_jedi_banner";
private static final String B636_TEMPLATE="object/tangible/furniture/decorative/banner_jedi.iff";
private static final Object B636_LOCK=new Object();
private static String b636Arm,b636Session,b636Base,b636Point;
private static long b636Bag,b636Item,b636Expires,b636Due,b636Issued;
private static int b636Stage,b636Free,b636City;
private static boolean b636Closed;

private static void b636Need(boolean ok) {
    if (!ok) throw new IllegalStateException("Banner sample unavailable");
}
private static String b636Hash(String text) throws Exception {
    byte[] bytes=java.security.MessageDigest.getInstance("SHA-256")
        .digest(text.getBytes(java.nio.charset.StandardCharsets.UTF_8));
    StringBuilder out=new StringBuilder();
    for (byte b:bytes) out.append(String.format("%02x",b & 255));
    return out.toString();
}
private static java.nio.file.Path b636Path(String leaf) throws Exception {
    java.nio.file.Path folder=java.nio.file.Paths.get("studio636-"+B636_SCOPE);
    b636Need(java.nio.file.Files.isDirectory(folder,java.nio.file.LinkOption.NOFOLLOW_LINKS)
        && java.nio.file.Files.getPosixFilePermissions(folder).equals(
            java.nio.file.attribute.PosixFilePermissions.fromString("rwx------")));
    return folder.resolve(leaf);
}
private static String b636Read(String key) throws Exception {
    java.nio.file.Path file=b636Path(key+".permit");
    if (java.nio.file.Files.notExists(file,java.nio.file.LinkOption.NOFOLLOW_LINKS)) return null;
    b636Need(java.nio.file.Files.isRegularFile(file,java.nio.file.LinkOption.NOFOLLOW_LINKS)
        && java.nio.file.Files.size(file)<=1024 && java.nio.file.Files.getPosixFilePermissions(file)
            .equals(java.nio.file.attribute.PosixFilePermissions.fromString("rw-------")));
    return new String(java.nio.file.Files.readAllBytes(file),java.nio.charset.StandardCharsets.US_ASCII);
}
private static void b636Write(String leaf,String value) throws Exception {
    java.nio.file.Path tmp=b636Path(leaf+".writing");
    java.nio.file.Files.createFile(tmp,java.nio.file.attribute.PosixFilePermissions.asFileAttribute(
        java.nio.file.attribute.PosixFilePermissions.fromString("rw-------")));
    java.nio.file.Files.write(tmp,value.getBytes(java.nio.charset.StandardCharsets.US_ASCII),
        java.nio.file.StandardOpenOption.WRITE);
    try (java.nio.channels.FileChannel file=java.nio.channels.FileChannel.open(
            tmp,java.nio.file.StandardOpenOption.WRITE)) { file.force(true); }
    java.nio.file.Files.move(tmp,b636Path(leaf));
}
private static boolean b636Actor(obj_id self) throws Exception {
    return self!=null && self.getValue()>0 && B636_OWNER.equals(b636Hash(B636_SCOPE+":"+self.getValue()));
}
private static void b636Live(obj_id object) throws Exception {
    b636Need(isIdValid(object) && exists(object) && object.isAuthoritative());
}
private static long b636Id(obj_id id) {
    return id==null ? 0L : id.getValue();
}
private static obj_id b636Site(obj_id self) throws Exception {
    b636Live(self);
    b636Need(b636Actor(self) && isPlayer(self) && isPlayerConnected(self) && !isGod(self)
        && !script.library.combat.isInCombat(self) && isInWorldCell(self));
    location here=getLocation(self);
    b636Need(here!=null && "tatooine".equals(here.area) && !isIdValid(here.cell)
        && Float.isFinite(here.x) && Float.isFinite(here.y) && Float.isFinite(here.z));
    int current=getCityAtLocation(here,0);
    b636Need(current<=0 && getCityAtLocation(here,32)<=0 && !cityExists(current) && !script.library.city.isTheCityMayor(self,current)
        && getRegionsWithBuildableAtPoint(here,script.library.regions.BUILD_FALSE)==null);
    obj_id[] nearby=getPlayerCreaturesInRange(here,32.0f);
    b636Need(nearby!=null && nearby.length==1 && b636Id(nearby[0])==self.getValue());
    String key="character_builder.used_item_giver";
    boolean present=hasObjVar(self,key);
    String where=b636Hash(b636Session+":"+here.area+":"+here.x+":"+here.y+":"+here.z+":"+
        getYaw(self)+":"+present+":"+(present ? getIntObjVar(self,key) : 0));
    if (b636Point==null) { b636Point=where; b636City=current; }
    b636Need(b636Point.equals(where) && b636City==current);
    obj_id bag=script.library.utils.getInventoryContainer(self);
    b636Live(bag);
    b636Need(getContainerType(bag)==2 && b636Id(getContainedBy(bag))==self.getValue()
        && (b636Bag==0 || b636Bag==bag.getValue()));
    return bag;
}
private static String b636Inventory(obj_id bag,boolean issued) throws Exception {
    obj_id[] children=getContents(bag);
    b636Need(children!=null);
    java.util.TreeMap<Long,String> entries=new java.util.TreeMap<Long,String>();
    boolean found=false;
    for (obj_id o:children) {
        b636Live(o);
        long id=o.getValue();
        b636Need(id>0 && b636Id(getContainedBy(o))==b636Bag);
        if (id==b636Item) { b636Need(!found && issued); found=true; continue; }
        String key=getStaticItemName(o), path=getTemplateName(o);
        b636Need(path!=null && !B636_KEY.equals(key) && !B636_TEMPLATE.equals(path)
            && entries.put(id,id+"|"+path+"|"+key+"|"+b636Id(getOwner(o)))==null);
    }
    b636Need(found==issued);
    return b636Hash(entries.values().toString());
}
private static obj_id b636Exact(obj_id self,obj_id bag) throws Exception {
    obj_id item=obj_id.getObjId(b636Item);
    b636Live(item);
    b636Need(item.getValue()==b636Item && b636Item>0 && b636Id(getContainedBy(item))==b636Bag
        && b636Id(getTopMostContainer(item))==self.getValue()
        && (!isIdValid(getOwner(item)) || b636Id(getOwner(item))==self.getValue())
        && B636_KEY.equals(getStaticItemName(item)) && B636_TEMPLATE.equals(getTemplateName(item))
        && getIntObjVar(item,"city_id")==0 && !hasObjVar(item,"returnObjectToOwner")
        && script.library.city.checkCity(item,false)==0 && b636Inventory(bag,true).equals(b636Base));
    if (getContainerType(item)!=0) {
        obj_id[] contents=getContents(item);
        b636Need(contents!=null && contents.length==0);
    }
    return item;
}
private static String b636Receipt(String stage,obj_id self) {
    return b636Arm+" "+b636Session+" "+stage+" "+self.getValue()+" "+b636Bag+" "+b636Item+" "+
        b636Base+" "+b636Free+" "+b636Point+" "+b636City+" false false";
}
private static void b636Report(String stage,obj_id self) throws Exception {
    b636Write(stage+".receipt",b636Receipt(stage,self));
}
private void b636Login(obj_id self) {
    synchronized(B636_LOCK) {
        try {
            if (!b636Actor(self) || b636Closed || b636Stage!=0) return;
            String arm=b636Read("arm");
            if (arm==null) return;
            b636Need(arm.matches(B636_SCOPE+" [a-f0-9]{32} [a-f0-9]{64} [a-f0-9]{64} [a-f0-9]{32} [0-9]{13}"));
            b636Expires=Long.parseLong(arm.substring(arm.lastIndexOf(' ')+1));
            long now=System.currentTimeMillis();
            b636Need(now<b636Expires && b636Expires-now<=900000L);
            b636Arm=arm;
            b636Session=java.util.UUID.randomUUID().toString().replace("-","");
            b636Write("arm.used",b636Hash(arm));
            b636Stage=1;
            b636Due=now+1000L;
            b636Need(messageTo(self,"studio636Deferred",null,2.0f,false));
        } catch(Exception refused) { b636Closed=true; }
    }
}
private void b636Logout(obj_id self) {
    synchronized(B636_LOCK) {
        try { if (b636Actor(self)) b636Closed=true; }
        catch (Exception refused) { b636Closed=true; }
    }
}
public int studio636Deferred(obj_id self,dictionary ignored) throws InterruptedException {
    synchronized(B636_LOCK) {
        try {
            if (b636Closed || b636Stage==0 || !b636Actor(self)) return SCRIPT_CONTINUE;
            long now=System.currentTimeMillis();
            b636Need(now>=b636Due);
            obj_id bag=b636Site(self);
            if (b636Stage==1) {
                b636Bag=bag.getValue();
                b636Free=getVolumeFree(bag);
                b636Need(b636Free>0);
                b636Base=b636Inventory(bag,false);
                b636Report("ready",self);
                b636Stage=2;
            } else if (b636Stage==2) {
                String permit=b636Read("issue");
                if (permit!=null) {
                    b636Need(now+60000L<b636Expires && permit.equals("issue "+b636Hash(b636Receipt("ready",self)))
                        && b636Free==getVolumeFree(bag) && b636Inventory(bag,false).equals(b636Base));
                    obj_id[] before=getContents(bag);
                    b636Need(before!=null);
                    b636Write("issue.used",b636Hash(permit));
                    obj_id fresh=script.library.static_item.createNewItemFunction(B636_KEY,bag);
                    b636Live(fresh);
                    b636Item=fresh.getValue();
                    b636Write("new-id.receipt",b636Receipt("returned",self));
                    for (obj_id o:before) b636Need(o.getValue()!=b636Item);
                    b636Need(b636Item!=b636Bag && b636Item!=self.getValue());
                    b636Issued=now;
                    b636Stage=3;
                } else if (now>=b636Expires) b636Closed=true;
            } else if (b636Stage==3) {
                obj_id item=b636Exact(self,bag);
                if (hasScript(item,"systems.city.city_furniture")) {
                    b636Report("issued",self);
                    b636Stage=4;
                } else if (now-b636Issued>=10000L) b636Stage=5;
            } else if (b636Stage==4) {
                String remove=b636Read("remove");
                if (("remove "+b636Hash(b636Receipt("issued",self))).equals(remove)
                    || now-b636Issued>=45000L || now>=b636Expires) b636Stage=5;
            }
            if (b636Stage==5) {
                obj_id exact=b636Exact(self,bag);
                b636Need(destroyObject(exact));
                b636Stage=6;
            } else if (b636Stage==6) {
                obj_id old=obj_id.getObjId(b636Item);
                if (old!=null && old.getValue()==b636Item && !exists(old)
                    && getVolumeFree(bag)==b636Free && b636Inventory(bag,false).equals(b636Base)) {
                    b636Report("absent",self);
                    b636Point=null;
                    b636Closed=true;
                } else b636Need(now-b636Issued<90000L);
            }
            if (!b636Closed) {
                b636Due=System.currentTimeMillis()+500L;
                b636Need(messageTo(self,"studio636Deferred",null,1.0f,false));
            }
        } catch (Exception refused) {
            b636Closed=true;
            try { b636Write("hold",Integer.toString(b636Stage)); } catch(Exception unavailable) { }
        }
    }
    return SCRIPT_CONTINUE;
}
