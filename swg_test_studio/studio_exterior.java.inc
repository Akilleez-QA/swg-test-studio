package script.test;

import script.*;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.nio.file.attribute.*;
import java.security.*;
import java.security.spec.X509EncodedKeySpec;
import java.util.*;
import static java.nio.charset.StandardCharsets.UTF_8;
import static java.nio.file.LinkOption.NOFOLLOW_LINKS;
import static java.nio.file.StandardOpenOption.*;

public class studio_exterior extends base_script {
    private static final Path ROOT = Paths.get("@DIRECTORY@");

    private static void require(boolean ok) {
        if (!ok) throw new IllegalArgumentException();
    }

    private static String hash(String text) throws Exception {
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(text.getBytes(UTF_8));
        StringBuilder out = new StringBuilder();
        for (byte b : digest) out.append(String.format(Locale.ROOT, "%02x", b & 255));
        return out.toString();
    }

    private static byte[] read(Path file) throws Exception {
        require(ROOT.equals(ROOT.toRealPath()) &&
                Files.getPosixFilePermissions(ROOT, NOFOLLOW_LINKS).equals(PosixFilePermissions.fromString("rwx------")));
        PosixFileAttributes a = Files.readAttributes(file, PosixFileAttributes.class, NOFOLLOW_LINKS);
        require(a.isRegularFile() && a.size() > 0 && a.size() < 10000 &&
                a.owner().equals(Files.getOwner(ROOT, NOFOLLOW_LINKS)) &&
                a.permissions().equals(PosixFilePermissions.fromString("rw-------")) &&
                Integer.valueOf(1).equals(Files.getAttribute(file, "unix:nlink", NOFOLLOW_LINKS)));
        try (FileChannel f = FileChannel.open(file, READ, NOFOLLOW_LINKS)) {
            ByteBuffer b = ByteBuffer.allocate((int)a.size());
            while (b.hasRemaining()) require(f.read(b) > 0);
            require(f.size() == a.size());
            return b.array();
        }
    }

    private static String[] authenticate(byte[] data, String use) throws Exception {
        String[] lines = new String(data, UTF_8).split("\n", -1);
        require(lines.length == 2);
        PublicKey key = KeyFactory.getInstance("RSA").generatePublic(
                new X509EncodedKeySpec(Base64.getDecoder().decode("@PUBLIC@")));
        require(((java.security.interfaces.RSAPublicKey) key).getModulus().bitLength() >= 2048);
        Signature check = Signature.getInstance("SHA256withRSA");
        check.initVerify(key);
        check.update(lines[0].getBytes(UTF_8));
        require(check.verify(Base64.getDecoder().decode(lines[1])));
        String[] x = lines[0].split(":", -1);
        require(x.length == 28 && x[0].equals("sc1") && x[1].equals("@DEPLOYMENT@") &&
                x[2].equals(use) && x[3].matches("survey|outbound|return|heading"));
        for (int i : new int[]{4,5,8,11,12,26,27}) require(x[i].matches("[a-f0-9]{64}"));
        return x;
    }

    private static void claim(String use, byte[] data) throws Exception {
        Path file = ROOT.resolve(use+".spent");
        byte[] mark = hash(new String(data, UTF_8)).getBytes(UTF_8);
        try (FileChannel f = FileChannel.open(file, EnumSet.of(CREATE_NEW, WRITE),
                PosixFilePermissions.asFileAttribute(PosixFilePermissions.fromString("rw-------")))) {
            ByteBuffer b = ByteBuffer.wrap(mark);
            while (b.hasRemaining()) require(f.write(b) > 0);
            f.force(true);
        }
        try (FileChannel d = FileChannel.open(ROOT, READ)) { d.force(true); }
        require(Arrays.equals(mark, read(file)) && Arrays.equals(data, read(ROOT.resolve(use+".permit"))));
    }

    // A signed use is valid in exactly one class lifetime. Neither a restored
    // permit nor a missing ledger entry can recreate the original challenge.
    private static final Map<String,String> outstanding = new LinkedHashMap<>();
    private static final SecureRandom random = new SecureRandom();

    public String challenge(String input) {
        String use = input.trim().replaceFirst("^challenge +", "");
        if (!use.matches("[a-f0-9]{64}")) return "SC1-denied";
        synchronized (outstanding) {
            if (outstanding.containsKey(use)) return "SC1-denied";
            if (outstanding.size() >= 256) outstanding.remove(outstanding.keySet().iterator().next());
            byte[] bytes = new byte[32];
            random.nextBytes(bytes);
            String nonce = String.format(Locale.ROOT,"%064x",new java.math.BigInteger(1,bytes));
            outstanding.put(use,nonce);
            return "SC1-open:"+use+":"+nonce;
        }
    }

    public String withdraw(String input) {
        String use = input.trim().replaceFirst("^withdraw +", "");
        synchronized (outstanding) {
            String nonce = outstanding.remove(use);
            if (nonce == null) return "SC1-denied";
            try {
                return "SC1-withdrawn:"+use+":"+hash(nonce);
            } catch (Exception bad) {
                return "SC1-denied";
            }
        }
    }

    private static float[] numbers(String text) {
        String[] parts=text.split(",",-1);
        require(parts.length==4);
        float[] v=new float[4];
        for(int i=0;i<4;i++){
            v[i]=Float.parseFloat(parts[i]);
            require(Float.isFinite(v[i]));
        }
        return v;
    }

    private static obj_id source(String[] x) throws Exception {
        obj_id p=obj_id.getObjId(Long.parseLong(x[9]));
        require(isIdValid(p) && p.isLoaded() && p.isInitialized() && !p.isBeingDestroyed() &&
                p.isAuthoritative() && p.getProcessId()==Integer.parseInt(x[25]) &&
                isInWorld(p) && isPlayer(p) && isPlayerConnected(p) && getPlayerIdleSeconds(p)>=0 &&
                !isGod(p) && !isUsingAdminLogin(p) && getGodLevel(p)==0 && !isInAdminTable(p));
        require(Integer.toUnsignedLong(getPlayerStationId(p))==Long.parseLong(x[10]) &&
                hash(getPlayerAccountUsername(p).toLowerCase(Locale.ROOT)).equals(x[11]) &&
                hash(getPlayerFullName(p)).equals(x[12]) && getPlayerLastLoginTime(p)==Integer.parseInt(x[20]));
        location at=getLocation(p);
        float[] from=numbers(x[17]);
        require(at.area.equals(x[13]) && !isIdValid(at.cell) && !isIdValid(getContainedBy(p)) &&
                at.x==from[0] && at.y==from[1] && at.z==from[2] && getYaw(p)==from[3]);
        return p;
    }

    // Equal corral and object radii leave exactly zero lateral search.
    // A result requires successful terrain lookup and a clear static sphere.
    private static String ground(location q, float radius) throws Exception {
        float h=getHeightAtLocation(q.x,q.z);
        if(!Float.isFinite(h) || h==0) return "-";
        location hit=getValidLocation(q,radius,q,radius);
        if(hit==null || !q.area.equals(hit.area) || isIdValid(hit.cell) || hit.x!=q.x || hit.z!=q.z || hit.y!=h) return "-";
        return Float.toString(h);
    }

    // Only aggregate local candidates. Missing bounds or missing residency
    // never turn an empty range query into a claim of complete coverage.
    private static String nearby(location at,float r,obj_id viewer) throws Exception {
        float range=6*r;
        obj_id[] objects=getObjectsInRange(at,range), creatures=getCreaturesInRange(at,range);
        Set<Long> ids=new HashSet<>();
        int overlaps=0, uncertain=0;
        for(obj_id[] group:new obj_id[][]{objects,creatures}) {
            if(group==null){ uncertain++; continue; }
            for(obj_id other:group) {
                if(!isIdValid(other)){ uncertain++; continue; }
                if(!ids.add(other.getValue())) continue;
                if(!other.isLoaded() || !other.isInitialized() || other.isBeingDestroyed() ||
                        !isInWorld(other)){ uncertain++; continue; }
                location pos=getLocation(other);
                if(pos==null || !at.area.equals(pos.area) || isIdValid(pos.cell) ||
                        !Float.isFinite(pos.x) || !Float.isFinite(pos.y) || !Float.isFinite(pos.z)){
                    uncertain++; continue;
                }
                if(viewer!=null && other.getValue()==viewer.getValue() &&
                        pos.x==at.x && pos.y==at.y && pos.z==at.z) continue;
                float size=getObjectCollisionRadius(other);
                if(!Float.isFinite(size) || size<=0){ uncertain++; continue; }
                double dy=Math.max(0,Math.max(at.y-pos.y,pos.y-(at.y+4*r)));
                if(Math.hypot(Math.hypot(pos.x-at.x,pos.z-at.z),dy)<=r+size) overlaps++;
            }
        }
        return overlaps+","+uncertain;
    }

    private static String survey(location at, float radius, obj_id viewer, long start) throws Exception {
        require(Float.isFinite(radius*6) && Float.isFinite(at.y+4*radius));
        StringJoiner heights=new StringJoiner(",");
        String center=ground(at,radius);
        heights.add(center);
        boolean water=isWaterInRect(at.x-radius,at.z-radius,at.x+radius,at.z+radius);
        if(!center.equals("-")) water |= isBelowWater(new location(at.x,Float.parseFloat(center),at.z,at.area));
        for(int i=0;i<8;i++) {
            double angle=i*Math.PI/4;
            float x=at.x+(float)Math.cos(angle)*radius, z=at.z+(float)Math.sin(angle)*radius;
            require(Float.isFinite(x) && Float.isFinite(z));
            String h=x==at.x && z==at.z ? "-" : ground(new location(x,at.y,z,at.area),radius);
            heights.add(h);
            if(!h.equals("-")) water |= isBelowWater(new location(x,Float.parseFloat(h),z,at.area));
        }
        // Keep the original center sphere. Four circumscribed spheres
        // additionally cover a cylinder of radius r and height 4r.
        StringBuilder hits=new StringBuilder();
        for(int i=0;i<=4;i++){
            location probe=new location(at.x,i==0 ? at.y : at.y+(i-.5f)*radius,at.z,at.area);
            float bound=i==0 ? radius : Math.nextUp((float)(Math.sqrt(1.25)*radius));
            hits.append(getCollidesWithObject(probe,bound) ? "1" : "0");
        }
        region[] regions=getRegionsAtPoint(at);
        StringJoiner names=new StringJoiner(",");
        if(regions!=null) for(region r:regions)
            names.add(Base64.getEncoder().encodeToString(r.getName().getBytes(UTF_8)));
        String encoded=names.toString();
        require(encoded.length()<4096);
        String sight="-", actor="-";
        if(viewer!=null){
            float size=getObjectCollisionRadius(viewer), speed=getMovementSpeed(viewer);
            int posture=getPosture(viewer);
            location from=getLocation(viewer);
            require(at.area.equals(from.area) && !isIdValid(from.cell) && !isIdValid(at.cell));
            if(Float.isFinite(size) && size>0 && !center.equals("-") && !ground(from,size).equals("-"))
                sight=Boolean.toString(canSee(viewer,at));
            actor=(Float.isFinite(size)&&size>0 ? Float.toString(size) : "-")+","+
                  (posture<0 ? "-" : Integer.toString(posture))+","+
                  (Float.isFinite(speed)&&speed>0 ? Float.toString(speed) : "-");
        }
        return start+":"+center+":"+(hits.charAt(0)=='1')+":"+water+":"+sight+":"+
                (encoded.isEmpty() ? "-" : encoded)+":F2:"+heights+":"+hits+":"+
                nearby(at,radius,viewer)+":"+actor;
    }

    private static long check(String[] x) throws Exception {
        long now=System.currentTimeMillis()/1000;
        require(Long.parseLong(x[6])<=now && now<Long.parseLong(x[7]));
        require(x[18].matches("[a-z][a-z0-9_]{0,63}") && !isSpaceScene() &&
                hash(getClusterName()).equals(x[16]) && x[15].matches("[0-9a-f]{64}"));
        boolean measuring=x[3].equals("survey");
        require(getCurrentSceneName().equals(measuring ? x[18] : x[13]));
        ProcessHandle jvm=ProcessHandle.current();
        long start=jvm.info().startInstant().orElseThrow().toEpochMilli();
        require(jvm.pid()==Long.parseLong(x[14]) && start>0);
        if(!measuring || x[13].equals(x[18])) {
            require(start==Long.parseLong(x[21]));
            source(x);
        }
        return start;
    }

    public String runPermit(String input) {
        try {
            String use=input.trim().replaceFirst("^runPermit +","");
            require(use.matches("[a-f0-9]{64}"));
            byte[] data=read(ROOT.resolve(use+".permit"));
            String[] x=authenticate(data,use);
            require(x[26].equals(hash("studio_exterior/"+x[3])));
            check(x);
            float[] v=numbers(x[19]);
            require(v[3]>0);
            location at=new location(v[0],v[1],v[2],x[18]);
            synchronized(outstanding){ require(outstanding.remove(use,x[27])); }
            claim(use,data);
            long start=check(x);
            String reply="EX1:"+hash(String.join(":",x))+":";
            if(x[3].equals("survey")) {
                String facts=survey(at,v[3],x[13].equals(x[18]) ? source(x) : null,start);
                check(x);
                return reply+facts;
            }
            obj_id p=source(x);
            require(getPosture(p)==POSTURE_UPRIGHT && !isDead(p) && !isIncapacitated(p) && getState(p,STATE_COMBAT)==0 &&
                    getState(p,STATE_SWIMMING)==0 && getState(p,STATE_RIDING_MOUNT)==0 &&
                    !isIdValid(getMountId(p)) && getMovementSpeed(p)==0 && x[24].matches("[a-f0-9]{64}"));
            if(x[3].equals("heading")) {
                float yaw=Float.parseFloat(x[23]);
                require(x[18].equals(x[13]) && Float.isFinite(yaw) && Math.abs(yaw)<=360 && setYaw(p,yaw));
            } else {
                require(x[22].matches("[a-f0-9]{64}") && Long.parseLong(x[23])>0);
                if(x[13].equals(x[18])) {
                    require(start==Long.parseLong(x[23]) && !getCollidesWithObject(at,v[3]) &&
                            !isWaterInRect(at.x-v[3],at.z-v[3],at.x+v[3],at.z+v[3]));
                }
                warpPlayer(p,at.area,at.x,at.y,at.z,obj_id.NULL_ID,0,0,0);
            }
            return reply+"requested";
        } catch(Exception denied) {
            return "SC1-denied";
        }
    }
}
