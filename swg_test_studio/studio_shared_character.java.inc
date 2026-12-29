package script.test;

import script.*;
import script.library.factions;
import script.library.gcw;
import script.library.respec;
import script.library.utils;
import script.library.skill;
import script.library.skill_template;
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
                x[2].equals(use) && x[3].matches("baseline|apply|verify|observe"));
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
            boolean reading = x[3].equals("observe");
            String before = reading ? connected(x) : inspect(x, false);
            synchronized (outstanding) {
                require(outstanding.remove(use,x[27]));
            }
            claim(use, data);
            if (reading) {
                require(before.equals(connected(x)));
                return before;
            }
            require(before.equals(inspect(x, false)));
            if (!x[3].equals("apply")) return before;
            return inspect(x, true);
        } catch (Exception bad) {
            return "SC1-denied";
        }
    }

    private static String connected(String[] x) throws Exception {
        valid(x);
        require(x[15].matches("[a-f0-9]{64}"));
        for (int i=16;i<25;i++) require(x[i].equals("-"));
        require(x[26].equals(hash("observe")));
        ProcessHandle process=ProcessHandle.current();
        long started=process.info().startInstant().orElseThrow().toEpochMilli();
        require(started>0 && process.pid()==Long.parseLong(x[14]));
        obj_id p=obj_id.getObjId(Long.parseLong(x[9]));
        require(isIdValid(p) && p.isLoaded() && p.isInitialized() && !p.isBeingDestroyed() &&
                p.isAuthoritative() && p.getProcessId()==Integer.parseInt(x[25]) &&
                isInWorld(p) && isPlayer(p) && isPlayerConnected(p) && getPlayerIdleSeconds(p)>=0 &&
                !isGod(p) && !isUsingAdminLogin(p) && getGodLevel(p)==0 && !isInAdminTable(p));
        require(Integer.toUnsignedLong(getPlayerStationId(p))==Long.parseLong(x[10]) &&
                hash(getPlayerAccountUsername(p).toLowerCase(Locale.ROOT)).equals(x[11]) &&
                hash(getPlayerFullName(p)).equals(x[12]));
        location at=getLocation(p);
        String body=getTemplateName(p), road=getSkillTemplate(p);
        int level=getLevel(p), login=getPlayerLastLoginTime(p);
        require(x[13].equals(at.area) && login>0 && level>0 && level<=90 &&
                body.matches("object/creature/player/[a-z]+_(male|female)[.]iff") &&
                road.matches("[a-z][a-z0-9_]{0,47}"));
        String where="contained";
        if (!isIdValid(at.cell) && !isIdValid(getContainedBy(p))) {
            float yaw=getYaw(p), speed=getMovementSpeed(p);
            require(Float.isFinite(speed) && speed>=0);
            require(Float.isFinite(at.x) && Float.isFinite(at.y) && Float.isFinite(at.z) && Float.isFinite(yaw));
            where="ground:"+at.x+":"+at.y+":"+at.z+":"+yaw+":"+speed;
        }
        return "SC1-connected:"+hash(String.join(":",x))+":"+at.area+":"+body+":"+road+":"+level+
                ":"+login+":"+process.pid()+":"+started+":"+where;
    }

    private static String side(obj_id p) throws InterruptedException {
        return factions.isImperial(p) ? "imperial" : factions.isRebel(p) ? "rebel" : "none";
    }

    private static void valid(String[] x) {
        long now = System.currentTimeMillis()/1000;
        require(Long.parseLong(x[6]) <= now && now < Long.parseLong(x[7]));
    }

    private static String[] path(String road) throws Exception {
        require(road.matches("[a-z][a-z0-9_]{0,47}") &&
                dataTableGetInt(skill_template.TEMPLATE_TABLE,road,"levelBased")==1);
        String[] result = skill_template.getSkillTemplateSkillsByTemplateName(road);
        require(result != null && result.length > 0 && result[0].matches("class_[a-z0-9_]+_phase1_novice"));
        for (String entry : result) require(entry.matches("class_[a-z0-9_]+") &&
                dataTableGetInt("datatables/skill/skills.iff",entry,"GOD_ONLY")==0);
        return result;
    }

    private static String pool(String road) {
        return road.startsWith("trader") ? "crafting" : road.startsWith("entertainer") ? "entertainer" : "combat_general";
    }

    private static int prefix(obj_id p, String[] skills, int target) throws Exception {
        int xp = dataTableGetInt("datatables/player/player_level.iff",target-1,"xp_required");
        int n=0;
        for (String entry : skills) {
            int cost=respec.getSkillXpCost(p,entry);
            require(cost>0);
            if (xp<cost) break;
            xp-=cost;
            n++;
        }
        return Math.max(1,n);
    }

    private static void progress(obj_id p, String from, String to, int level) throws Exception {
        String[] old = path(from), next = path(to);
        int n=prefix(p,next,level);
        // Remove dependents first. Never invoke the NPC respec that wipes unrelated
        // skills, inventory rewards and unrelated XP pools or forces level five.
        if (!from.equals(to) || level<getLevel(p)) {
            resetExpertises(p);
            for (int i=old.length-1; i>=(from.equals(to) ? n : 0); --i) {
                if (hasSkill(p,old[i])) revokeSkillSilent(p,old[i]);
                require(!hasSkill(p,old[i]));
            }
            if (from.startsWith("trader") && !to.startsWith("trader") && hasSkill(p,"class_trader"))
                revokeSkillSilent(p,"class_trader");
        }
        for (String type : new HashSet<>(Arrays.asList(pool(from),pool(to)))) {
            int amount=getExperiencePoints(p,type);
            if (amount>0) grantExperiencePoints(p,type,-amount);
            require(getExperiencePoints(p,type)==0);
        }
        if (!from.equals(to)) {
            setSkillTemplate(p,to);
            require(respec.setRespecVersion(p));
        }
        require(to.equals(getSkillTemplate(p)));
        int remainder=dataTableGetInt("datatables/player/player_level.iff",level-1,"xp_required");
        for (int i=0;i<n;i++) {
            setWorkingSkill(p,next[i]);
            if (!hasSkill(p,next[i])) require(grantSkill(p,next[i]));
            remainder-=respec.getSkillXpCost(p,next[i]);
        }
        setWorkingSkill(p,n==next.length ? "" : next[n]);
        if (to.startsWith("trader") && !hasSkill(p,"class_trader")) require(grantSkill(p,"class_trader"));
        if (remainder>0) grantExperiencePoints(p,pool(to),remainder);
        require(getExperiencePoints(p,pool(to))==Math.max(0,remainder));
        require(setLevel(p,level) && getLevel(p)==level);
        skill.setPlayerStatsForLevel(p,level);
        skill.recalcPlayerPools(p,true);
    }

    private static String innate(String body) {
        require(body.matches("[a-z]+_(male|female)"));
        return "species_"+body.substring(0,body.indexOf('_'));
    }

    private String inspect(String[] x, boolean write) throws Exception {
        valid(x);
        String[] bodies=x[14].split(">",-1), roads=x[15].split(">",-1);
        require(bodies.length<=2 && roads.length<=2);
        String body=bodies[bodies.length-1], road=roads[roads.length-1];
        String oldInnate=innate(bodies[0]), newInnate=innate(body);
        boolean converted=!oldInnate.equals(newInnate);
        require(body.endsWith(bodies[0].substring(bodies[0].indexOf('_'))));
        obj_id p = obj_id.getObjId(Long.parseLong(x[9]));
        require(isIdValid(p) && p.isAuthoritative() && isPlayer(p) && isPlayerConnected(p) &&
                !isGod(p) && !isUsingAdminLogin(p) && getGodLevel(p)==0 && !isInAdminTable(p) &&
                !isIdValid(getGroupObject(p)) && getState(p,STATE_COMBAT)==0);
        require(Integer.toUnsignedLong(getPlayerStationId(p)) == Long.parseLong(x[10]) &&
                hash(getPlayerAccountUsername(p).toLowerCase(Locale.ROOT)).equals(x[11]) &&
                hash(getPlayerFullName(p)).equals(x[12]) && x[13].equals(getLocation(p).area) &&
                ("object/creature/player/"+body+".iff").equals(getTemplateName(p)) &&
                (x[3].equals("verify") ? road : roads[0]).equals(getSkillTemplate(p)));
        if (converted) {
            String actual;
            switch (getSpecies(p)) {
                case SPECIES_MON_CALAMARI: actual="moncal"; break;
                case SPECIES_HUMAN: actual="human"; break;
                case SPECIES_RODIAN: actual="rodian"; break;
                case SPECIES_TWILEK: actual="twilek"; break;
                case SPECIES_BOTHAN: actual="bothan"; break;
                case SPECIES_WOOKIEE: actual="wookiee"; break;
                case SPECIES_TRANDOSHAN: actual="trandoshan"; break;
                case SPECIES_ZABRAK: actual="zabrak"; break;
                case SPECIES_ITHORIAN: actual="ithorian"; break;
                case SPECIES_SULLUSTAN: actual="sullustan"; break;
                default: throw new IllegalArgumentException();
            }
            require(newInnate.equals("species_"+actual));
        }
        int login = getPlayerLastLoginTime(p), prior = Integer.parseInt(x[23]);
        boolean apply = x[3].equals("apply"), verify = x[3].equals("verify");
        require(login > 0 && (apply ? login == prior : login > prior));
        int start = Integer.parseInt(x[16]), target = Integer.parseInt(x[17]);
        require(start > 0 && start <= 90 && target >= 1 && target <= 90 &&
                dataTableGetInt("datatables/player/player_level.iff",target-1,"level")==target &&
                getLevel(p) == (verify ? target : start));
        boolean progression = start!=target || !road.equals(roads[0]);
        if (progression) require(!hasObjVar(p,"clickRespec") && !hasObjVar(p,"npcRespec.inProgress"));
        String[] oldPath=path(roads[0]), newPath=path(road);
        int learned=progression ? prefix(p,newPath,target) : 0;
        if (progression) {
            String xpType=pool(road);
            for (String entry : newPath)
                require(xpType.equals(dataTableGetString("datatables/skill/skills.iff",entry,"XP_TYPE")));
            if (!roads[0].equals(road) && !verify) {
                for (String entry : newPath) require(!hasSkill(p,entry));
            }
        }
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
            state.append(':').append(getSkillTemplate(p));
            ready &= road.equals(getSkillTemplate(p));
            if (progression) {
                for (int i=0;i<newPath.length;i++) {
                    boolean trained=hasSkill(p,newPath[i]);
                    ready &= trained==(i<learned);
                    state.append(':').append(trained);
                }
                if (!road.equals(roads[0])) for (String entry : oldPath) {
                    boolean retained=hasSkill(p,entry);
                    ready &= !retained;
                    state.append(':').append(retained);
                }
                state.append(':').append(getExperiencePoints(p,pool(road)))
                        .append(':').append(getExperiencePoints(p,pool(roads[0])))
                        .append(':').append(getWorkingSkill(p));
                if (!road.equals(roads[0]) || target<start) {
                    TreeSet<String> allocations=new TreeSet<>();
                    for (String entry : getSkillListingForPlayer(p))
                        if (entry.startsWith("expertise_")) allocations.add(entry);
                    state.append(':').append(allocations);
                }
            }
            if (converted) {
                ready &= hasSkill(p,newInnate) && !hasSkill(p,oldInnate);
                state.append(':').append(hasSkill(p,newInnate)).append(':').append(hasSkill(p,oldInnate));
            }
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
            if (converted && (!hasSkill(p,newInnate) || hasSkill(p,oldInnate))) {
                if (hasSkill(p,oldInnate)) revokeSkillSilent(p,oldInnate);
                new script.player.species_innate().OnAttach(p);
                require(hasSkill(p,newInnate) && !hasSkill(p,oldInnate));
            }
            if (progression) progress(p,roads[0],road,target);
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
