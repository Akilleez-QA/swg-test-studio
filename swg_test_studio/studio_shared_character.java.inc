package script.test;

import script.*;
import script.library.factions;
import script.library.gcw;
import script.library.respec;
import script.library.utils;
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

public class studio_shared_character extends base_script {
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
                x[2].equals(use) && x[3].matches("baseline|apply|verify"));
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

    public String runPermit(String input) {
        try {
            String use = input.trim().replaceFirst("^runPermit +", "");
            require(use.matches("[0-9a-f]{64}"));
            byte[] data = read(ROOT.resolve(use+".permit"));
            String[] x = authenticate(data, use);
            String before = inspect(x, false);
            synchronized (outstanding) {
                require(outstanding.remove(use,x[27]));
            }
            claim(use, data);
            require(before.equals(inspect(x, false)));
            if (!x[3].equals("apply")) return before;
            return inspect(x, true);
        } catch (Exception bad) {
            return "SC1-denied";
        }
    }

    private static String side(obj_id p) throws InterruptedException {
        return factions.isImperial(p) ? "imperial" : factions.isRebel(p) ? "rebel" : "none";
    }

    private static void valid(String[] x) {
        long now = System.currentTimeMillis()/1000;
        require(Long.parseLong(x[6]) <= now && now < Long.parseLong(x[7]));
    }

    private String inspect(String[] x, boolean write) throws Exception {
        valid(x);
        obj_id p = obj_id.getObjId(Long.parseLong(x[9]));
        require(isIdValid(p) && p.isAuthoritative() && isPlayer(p) && isPlayerConnected(p) &&
                !isGod(p) && !isUsingAdminLogin(p) && getGodLevel(p)==0 && !isInAdminTable(p) &&
                !isIdValid(getGroupObject(p)) && getState(p,STATE_COMBAT)==0);
        require(Integer.toUnsignedLong(getPlayerStationId(p)) == Long.parseLong(x[10]) &&
                hash(getPlayerAccountUsername(p).toLowerCase(Locale.ROOT)).equals(x[11]) &&
                hash(getPlayerFullName(p)).equals(x[12]) && x[13].equals(getLocation(p).area) &&
                ("object/creature/player/"+x[14]+".iff").equals(getTemplateName(p)) &&
                x[15].equals(getSkillTemplate(p)));
        int login = getPlayerLastLoginTime(p), prior = Integer.parseInt(x[23]);
        boolean apply = x[3].equals("apply"), verify = x[3].equals("verify");
        require(login > 0 && (apply ? login == prior : login > prior));
        int start = Integer.parseInt(x[16]), target = Integer.parseInt(x[17]);
        require(start > 0 && target >= start && target <= 90 &&
                dataTableGetInt("datatables/player/player_level.iff",target-1,"level")==target &&
                getLevel(p) == (verify ? target : start));
        int count = Integer.parseInt(x[19]), rank = Integer.parseInt(x[21]);
        String[] skills = {};
        if (!x[18].equals("none")) {
            String table = "datatables/skill_template/skill_template.iff";
            String primary = dataTableGetString(table,x[18],"strClassName");
            require(count > 0 && (primary == null || primary.isEmpty()) && dataTableGetInt(table,x[18],"levelBased")==0);
            String[] list = dataTableGetString(table,x[18],"template").split(",");
            require(count <= list.length);
            skills = Arrays.copyOf(list, count);
        }
        require(count == skills.length && hash(String.join(",",skills)).equals(x[26]));
        for (String s : skills) require(s.matches("[a-z][a-z0-9_]{0,63}") &&
                dataTableGetInt("datatables/skill/skills.iff",s,"GOD_ONLY")==0);
        String oldSide = side(p);
        require(x[20].matches("imperial|rebel|none") &&
                (oldSide.equals("none") || x[20].equals("none") || x[20].equals(oldSide)));
        if (x[18].startsWith("space_pilot_") && !oldSide.equals("none"))
            require(x[18].equals("space_pilot_neutral") || x[18].equals("space_pilot_"+oldSide));
        require(rank==0 || (rank>=1 && rank<=12 && !x[20].equals("none") &&
                dataTableGetInt(factions.GCW_RANK_TABLE,rank-1,"Rank")==rank));
        String[] items = x[22].equals("-") ? new String[0] : x[22].split(",",-1);
        require(items.length <= 32);
        obj_id inv = utils.getInventoryContainer(p);
        require(isIdValid(inv));
        Map<String,Integer> needed = new TreeMap<>();
        for (String item : items) {
            require(item.matches("object/(tangible|armor|weapon|clothing)/[a-z0-9_/]+[.]iff"));
            needed.put(item,needed.getOrDefault(item,0)+1);
        }
        String request = hash(String.join(":",x));
        for (int pass=0; pass<=1; pass++) {
            valid(x);
            boolean ready = getLevel(p)==target && (x[20].equals("none") || x[20].equals(side(p))) &&
                    (rank==0 || rank==pvpGetCurrentGcwRank(p));
            StringBuilder state = new StringBuilder(x[8]).append(':').append(getLevel(p))
                    .append(':').append(side(p)).append(':').append(pvpGetCurrentGcwRank(p));
            for (String s : skills) {
                boolean has = hasSkill(p,s);
                ready &= has;
                state.append(':').append(has);
            }
            List<String> missing = new ArrayList<>();
            Map<String,Integer> stock = new TreeMap<>();
            if (items.length > 0) {
                obj_id[] contents = getContents(inv);
                require(contents != null);
                for (obj_id id : contents) {
                    String template = getTemplateName(id);
                    if (needed.containsKey(template) && inv.equals(getContainedBy(id)))
                        stock.put(template,stock.getOrDefault(template,0)+1);
                }
                for (String item : needed.keySet()) {
                    int n = stock.getOrDefault(item,0);
                    state.append(':').append(n);
                    for (; n<needed.get(item); n++) missing.add(item);
                }
                ready &= missing.isEmpty();
            }
            String observed = hash(state.toString());
            if (pass==0 && (apply || verify)) require(observed.equals(x[24]));
            if (!write || pass==1) {
                if (verify || pass==1) require(ready);
                return "SC1:"+request+":"+login+":"+getLevel(p)+":"+side(p)+":"+
                        pvpGetCurrentGcwRank(p)+":"+observed+":"+(ready ? "1":"0");
            }
            require(apply && !ready && (missing.isEmpty() || getVolumeFree(inv)>=missing.size()));
            if (target!=start) require(respec.autoLevelPlayer(p,target,false) && getLevel(p)==target);
            if (!x[20].equals("none") && oldSide.equals("none")) {
                int row=factions.getFactionNumber(x[20].equals("imperial") ? factions.FACTION_IMPERIAL : factions.FACTION_REBEL);
                require(row>=0 && factions.joinFaction(p,dataTableGetInt(factions.FACTION_TABLE,row,"pvpFaction"))
                        && side(p).equals(x[20]));
            }
            if (rank>0) {
                int current=pvpGetCurrentGcwRank(p);
                require(current>=1 && current<=12);
                while (current!=rank) {
                    valid(x);
                    if (current<rank) gcw.increaseGcwRatingToNextRank(p);
                    else gcw.decreaseGcwRatingToPreviousRank(p);
                    current += Integer.signum(rank-current);
                    require(pvpGetCurrentGcwRank(p)==current);
                }
            }
            for (String s : skills) {
                valid(x);
                if (!hasSkill(p,s)) require(grantSkill(p,s));
            }
            for (String item : missing) {
                valid(x);
                obj_id id=createObject(item,inv,"");
                require(isIdValid(id) && inv.equals(getContainedBy(id)) && item.equals(getTemplateName(id)));
            }
        }
        throw new IllegalStateException();
    }
}
