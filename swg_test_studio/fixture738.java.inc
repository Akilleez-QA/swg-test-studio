// Generated only into a private, disposable base_player build. No player command.
// All handles, nonce and receipts stay local to the protected QA spool.
private static final String S738_DIRECTORY = "studio738-@SCOPE@";
private static final String S738_OWNER = "@OWNER@";
private static final String S738_KEY = "item_event_lifeday_bandolier";
private static final String S738_TEMPLATE = "object/tangible/wearables/bandolier/lifeday_08_bandolier.iff";
private static final Object S738_LOCK = new Object();
private static String s738Prefix, s738Session, s738Inventory;
private static long s738Bag, s738Item, s738Expiry, s738Next;
private static int s738Free, s738State;
private static boolean s738Closed;

private static void s738Require(boolean value) {
    if (!value) throw new IllegalStateException("SWG-738 hold");
}
private static String s738Digest(String value) throws Exception {
    byte[] b = java.security.MessageDigest.getInstance("SHA-256")
        .digest(value.getBytes(java.nio.charset.StandardCharsets.UTF_8));
    StringBuilder out = new StringBuilder();
    for (byte digit : b) out.append(String.format("%02x", digit & 255));
    return out.toString();
}
private static java.nio.file.Path s738Path(String leaf) throws Exception {
    java.nio.file.Path dir = java.nio.file.Paths.get(S738_DIRECTORY);
    s738Require(java.nio.file.Files.isDirectory(dir, java.nio.file.LinkOption.NOFOLLOW_LINKS)
        && java.nio.file.Files.getPosixFilePermissions(dir).equals(
            java.nio.file.attribute.PosixFilePermissions.fromString("rwx------")));
    return dir.resolve(leaf);
}
private static String s738Read(String leaf) throws Exception {
    java.nio.file.Path file = s738Path(leaf);
    if (java.nio.file.Files.notExists(file, java.nio.file.LinkOption.NOFOLLOW_LINKS)) return null;
    s738Require(java.nio.file.Files.isRegularFile(file,java.nio.file.LinkOption.NOFOLLOW_LINKS)
        && java.nio.file.Files.size(file) <= 1024 && java.nio.file.Files.getPosixFilePermissions(file)
            .equals(java.nio.file.attribute.PosixFilePermissions.fromString("rw-------")));
    return new String(java.nio.file.Files.readAllBytes(file), java.nio.charset.StandardCharsets.US_ASCII);
}
private static void s738Write(String leaf, String text) throws Exception {
    java.nio.file.Path file = s738Path(leaf);
    java.nio.file.Files.createFile(file,java.nio.file.attribute.PosixFilePermissions.asFileAttribute(
        java.nio.file.attribute.PosixFilePermissions.fromString("rw-------")));
    java.nio.file.Files.write(file,text.getBytes(java.nio.charset.StandardCharsets.US_ASCII),
                              java.nio.file.StandardOpenOption.WRITE);
}
private static boolean s738Actor(obj_id self) throws Exception {
    return self != null && self.getValue()>0 &&
        S738_OWNER.equals(s738Digest("@SCOPE@:" + self.getValue()));
}
private static long s738Value(obj_id id) {
    return id == null ? 0L : id.getValue();
}
private static void s738Live(obj_id id) throws Exception {
    s738Require(id!=null && id.getValue()>0 && isIdValid(id) && exists(id) && id.isAuthoritative());
}
private static obj_id s738Resolve(obj_id self) throws Exception {
    s738Live(self);
    s738Require(!s738Closed && s738Actor(self) && isPlayer(self) && isPlayerConnected(self)
        && !isGod(self) && System.currentTimeMillis() < s738Expiry);
    obj_id bag = script.library.utils.getInventoryContainer(self);
    s738Live(bag);
    s738Require(s738Value(getContainedBy(bag))==self.getValue() && getContainerType(bag)==2
        && (s738Bag==0 || s738Bag==bag.getValue()));
    return bag;
}
private static void s738Walk(obj_id parent, int depth, java.util.TreeMap<Long,String> entries) throws Exception {
    s738Require(depth <= 20);
    obj_id[] objects = getContents(parent);
    s738Require(objects!=null);
    for (obj_id item : objects) {
        s738Live(item);
        long id=item.getValue();
        String template=getTemplateName(item);
        s738Require(template!=null && !template.isEmpty() && !entries.containsKey(id)
            && s738Value(getContainedBy(item))==parent.getValue() && entries.size()<4096);
        int kind=getContainerType(item);
        s738Require(kind>=0);
        String key=getStaticItemName(item);
        s738Require(!S738_KEY.equals(key) || id==s738Item);
        entries.put(id, id+"|"+parent.getValue()+"|"+s738Value(getOwner(item))+"|"+template+
            "|"+key+"|"+getStaticItemVersion(item)+"|"+kind);
        if (kind!=0) s738Walk(item,depth+1,entries);
    }
}
private static String s738Snapshot(obj_id bag, boolean withItem) throws Exception {
    java.util.TreeMap<Long,String> entries=new java.util.TreeMap<Long,String>();
    s738Walk(bag,0,entries);
    if (withItem) s738Require(s738Item>0 && entries.remove(s738Item)!=null);
    else s738Require(!entries.containsKey(s738Item));
    return s738Digest(entries.values().toString());
}
private static obj_id s738Check(obj_id self) throws Exception {
    obj_id bag=s738Resolve(self);
    s738Require(s738Item>0 && s738Inventory.equals(s738Snapshot(bag,true)));
    obj_id item=obj_id.getObjId(s738Item);
    s738Live(item);
    s738Require(item.getValue()==s738Item && s738Value(getContainedBy(item))==s738Bag
        && s738Value(getOwner(item))==self.getValue() && S738_KEY.equals(getStaticItemName(item))
        && S738_TEMPLATE.equals(getTemplateName(item)) && getStaticItemVersion(item)==1
        && getContainerType(item)==2);
    obj_id[] children=getContents(item);
    s738Require(children!=null && children.length==0);
    return item;
}
private static void s738Report(String step, obj_id self, String children) throws Exception {
    s738Write(step+".receipt", s738Prefix+" "+s738Session+" "+step+" "+self.getValue()+" "+
        s738Bag+" "+s738Item+" "+s738Inventory+" "+s738Free+" "+children+" "+System.currentTimeMillis());
}
private static boolean s738Consume(String step) throws Exception {
    String request=s738Read(step+".permit");
    if (request==null) return false;
    String expected=s738Prefix+" "+s738Session+" "+step+" "+s738Item+" "+s738Inventory+" ";
    s738Require(request.startsWith(expected));
    long cutoff=Long.parseLong(request.substring(expected.length()));
    s738Require(System.currentTimeMillis()<cutoff && cutoff<=s738Expiry);
    s738Write(step+".used",s738Digest(request));
    return true;
}
private void s738Login(obj_id self) {
    synchronized(S738_LOCK) {
        try {
            if (!s738Actor(self)) return;
            if (s738State!=0 || s738Closed) { s738Closed=true; return; }
            String permit=s738Read("arm.permit");
            if (permit==null) return;
            s738Require(permit.matches("@SCOPE@ [a-f0-9]{32} [a-f0-9]{64} [0-9]{13}"));
            s738Expiry=Long.parseLong(permit.substring(permit.lastIndexOf(' ')+1));
            long now=System.currentTimeMillis();
            s738Require(now<s738Expiry && s738Expiry-now<=900000L);
            s738Prefix=permit;
            s738Session=java.util.UUID.randomUUID().toString().replace("-","");
            s738Write("arm.used",s738Digest(permit));
            s738State=1;
            s738Next=now+1000L;
            s738Require(messageTo(self,"studio738Deferred",null,2.0f,false));
        } catch (Exception refused) { s738Closed=true; }
    }
}
private void s738Logout(obj_id self) {
    synchronized(S738_LOCK) {
        try { if (s738Actor(self) && s738State!=0) s738Closed=true; }
        catch(Exception refused) { s738Closed=true; }
    }
}
public int studio738Deferred(obj_id self, dictionary ignored) throws InterruptedException {
    synchronized(S738_LOCK) {
        try {
            if (s738Closed || s738State==0 || !s738Actor(self)) return SCRIPT_CONTINUE;
            long now=System.currentTimeMillis();
            s738Require(now>=s738Next && now-s738Next<=15000L);
            obj_id bag=s738Resolve(self);
            if (s738State==1) {
                s738Bag=bag.getValue();
                s738Free=getVolumeFree(bag);
                s738Require(s738Free>0);
                s738Inventory=s738Snapshot(bag,false);
                s738Report("ready",self,"baseline");
                s738State=2;
            } else if (s738State==2 && s738Consume("issue")) {
                s738Require(s738Free==getVolumeFree(bag) && s738Inventory.equals(s738Snapshot(bag,false)));
                java.util.TreeMap<Long,String> before=new java.util.TreeMap<Long,String>();
                s738Walk(bag,0,before);
                s738Require(s738Inventory.equals(s738Digest(before.values().toString())));
                s738Resolve(self);
                obj_id created=script.library.static_item.createNewItemFunction(S738_KEY,bag);
                s738Live(created);
                s738Item=created.getValue();
                s738Require(!before.containsKey(s738Item) && s738Item!=s738Bag && s738Item!=self.getValue());
                s738Write("new-id.receipt",s738Prefix+" "+s738Session+" "+s738Item);
                s738Check(self);
                s738Report("issued",self,"0");
                s738State=3;
            } else if (s738State==3 && s738Consume("inspect")) {
                s738Check(self);
                s738Report("before",self,"0");
                s738State=4;
            } else if (s738State==4 && s738Consume("checked")) {
                s738Check(self);
                s738Report("after",self,"0");
                s738State=5;
            } else if (s738State==5 && s738Consume("remove")) {
                obj_id exactItem=s738Check(self);
                s738Require(destroyObject(exactItem));
                s738Report("pending",self,"0");
                s738State=6;
            } else if (s738State==6) {
                obj_id checked=obj_id.getObjId(s738Item);
                s738Require(checked!=null && checked.getValue()==s738Item && !exists(checked)
                    && s738Free==getVolumeFree(bag) && s738Inventory.equals(s738Snapshot(bag,false)));
                s738Report("absent",self,"absent");
                s738Closed=true;
            }
            if (!s738Closed) {
                s738Next=System.currentTimeMillis()+500L;
                s738Require(messageTo(self,"studio738Deferred",null,1.0f,false));
            }
        } catch (Exception refused) {
            s738Closed=true;
            try { s738Write("hold",Integer.toString(s738State)); } catch (Exception unavailable) { }
        }
    }
    return SCRIPT_CONTINUE;
}
