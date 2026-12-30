// The Python runner inserts the dsrc declarations at the marked locations.
// Stub only the game APIs, message transport and downstream registry storage.
import java.lang.reflect.Method;
import java.util.HashMap;

public class WaypointCommandTest {
    static class Player {
        // @PLAYER@
    }
    static class GuildMaster {
        // @GUILD@
    }
    static class CityMaster {
        // @CITY@
    }
    static class guild {
        // @PERMISSIONS@
    }
    static class waypoint_registry_rules {
        // @RULES@
    }
    static class waypoint_registry {
        // @REGISTRY@

        static void handle(obj_id self, boolean cityList, dictionary params) {
            check(self == (expectedCity ? CITY_MASTER : GUILD_MASTER), "wrong destination");
            check(cityList == expectedCity, "wrong master registry");
            check(delivered == null, "duplicate delivery");
            delivered = params;
        }
    }

    static final int SCRIPT_CONTINUE = 7;
    static class dictionary extends HashMap<String, Object> {}
    static class obj_id {
        final long id;
        obj_id(long id) { this.id = id; }
        long getValue() { return id; }
    }
    static class location { String area = "test"; }
    static final obj_id ACTOR = new obj_id(1), OTHER = new obj_id(2);
    static final obj_id GUILD_MASTER = new obj_id(3), CITY_MASTER = new obj_id(4);
    static final obj_id OWN = new obj_id(5000000001L);
    static final location POINT = new location();
    static final int GUILD = 10, CITY = 20;
    static final int MEMBER = guild.GUILD_PERMISSION_MEMBER, WAR = guild.GUILD_PERMISSION_WAR;
    static boolean leader, mayor, citizen, militia, disbanded;
    static int permissions, members;
    static boolean expectedCity, noGuild;
    static String feedback;
    static int reads, cases;
    static String label;
    static dictionary delivered;

    static void check(boolean ok, String detail) {
        if (!ok) throw new AssertionError(label + ": " + detail);
    }

    static obj_id getMasterGuildObject() { return GUILD_MASTER; }
    static obj_id getMasterCityObject() { return CITY_MASTER; }
    static boolean isIdValid(obj_id id) { return id != null && id.id > 0; }
    static int getGuildId(obj_id player) { return player == ACTOR && !noGuild ? GUILD : 0; }
    static boolean guildExists(int id) { return id == GUILD && !disbanded; }
    static int guildGetCountMembersOnly(int id) { return members; }
    static int guildGetMemberPermissions(int id, obj_id who) { return who == ACTOR ? permissions : 0; }
    static obj_id guildGetLeader(int id) { return leader ? ACTOR : OTHER; }
    static int getCitizenOfCityId(obj_id who) { return citizen && who == ACTOR ? CITY : 0; }
    static int[] getAllCityIds() { return new int[]{CITY + 1, CITY}; }
    static obj_id cityGetLeader(int id) { return mayor && id == CITY ? ACTOR : OTHER; }
    static boolean cityExists(int id) { return id == CITY && !disbanded; }
    static class city {
        static boolean isTheCityMayor(obj_id who, int id) { return who == cityGetLeader(id); }
        static boolean isCitizenOfCity(obj_id who, int id) { return who == ACTOR && citizen; }
        static boolean isMilitiaOfCity(obj_id who, int id) { return who == ACTOR && militia; }
    }
    static void sendSystemMessageTestingOnly(obj_id player, String message) {
        check(player == ACTOR, "wrong recipient");
        check(feedback == null && message != null, "duplicate or empty feedback");
        feedback = message;
    }
    static obj_id[] getWaypointsInDatapad(obj_id player) {
        check(player == ACTOR, "wrong datapad");
        reads++;
        return new obj_id[]{null, OWN};
    }
    static location getWaypointLocation(obj_id id) {
        check(id == OWN, "wrong location source");
        return POINT;
    }
    static String getWaypointName(obj_id id) {
        check(id == OWN, "wrong name source");
        return "point";
    }
    static void messageTo(obj_id to, String method, dictionary params, float delay,
                          boolean persistent) throws InterruptedException {
        check(method.equals("requestWaypointRegistry"), "unexpected master handler");
        check(delay == 0 && !persistent, "unexpected delivery options");
        check(to == CITY_MASTER || to == GUILD_MASTER, "unknown master");
        int result = to == CITY_MASTER
            ? new CityMaster().requestWaypointRegistry(to, params)
            : new GuildMaster().requestWaypointRegistry(to, params);
        check(result == SCRIPT_CONTINUE, "master return value");
    }

    static void run(String scenario, boolean cityList, String hook, String params,
                    String action, int expectedReads) throws Exception {
        label = (cityList ? "City " : "Guild ") + scenario;
        expectedCity = cityList;
        delivered = null;
        feedback = null;
        reads = 0;
        // Dispatch the hook named by the command table. No target is required.
        Method handler = Player.class.getMethod(hook, obj_id.class, obj_id.class,
                                                String.class, float.class);
        Object result = handler.invoke(new Player(), ACTOR, null, params, 0.0f);
        check(result.equals(SCRIPT_CONTINUE), "player return value");
        check(reads == expectedReads, "unexpected datapad access");
        if ("denied".equals(action)) {
            String expectedMessage = cityList ? "You must belong to a player city."
                : "Guild waypoints require a guild with at least 10 members.";
            check(expectedMessage.equals(feedback), "missing or incorrect denial");
            action = null;
        } else {
            check(feedback == null, "unexpected notice");
        }
        if (action == null) {
            check(delivered == null, "unexpected request");
        } else {
            dictionary expected = new dictionary();
            expected.put("actor", ACTOR);
            expected.put("registry", cityList ? CITY : GUILD);
            expected.put("action", action);
            if (action.equals("add")) {
                expected.put("name", "point");
                expected.put("location", POINT);
            }
            check(expected.equals(delivered), "missing or incorrect " + action + " request");
        }
        cases++;
    }

    public static void main(String[] hooks) throws Exception {
        for (boolean cityList : new boolean[]{false, true}) {
            String hook = hooks[cityList ? 1 : 0];
            leader = mayor = militia = disbanded = false;
            permissions = MEMBER;
            citizen = true;
            members = 10;
            run("empty", cityList, hook, "", "list", 0);
            run("null", cityList, hook, null, "list", 0);
            run("whitespace", cityList, hook, " \t ", "list", 0);
            run("ordinary member upload", cityList, hook, "5000000001", null, 0);
            disbanded = true;
            run("disbanded", cityList, hook, "", "denied", 0);
            disbanded = false;
            citizen = false;
            permissions = 0;
            run("outsider", cityList, hook, "", "denied", 0);
            if (!cityList) {
                noGuild = true;
                run("no guild", false, hook, "", "denied", 0);
                noGuild = false;
                permissions = WAR;
                run("war without membership", false, hook, "", "denied", 0);
                permissions = MEMBER;
                members = 9;
                run("small guild", false, hook, "", "denied", 0);
                leader = true;
                run("small guild leader", false, hook, "", "denied", 0);
                members = 10;
                permissions = 0;
            }
            // A mayor may be absent from the ordinary citizen roster.
            mayor = leader = true;
            run("leader", cityList, hook, "", "list", 0);
            run("leader upload", cityList, hook, "5000000001", "add", 1);
            mayor = leader = false;
            citizen = militia = true;
            permissions = MEMBER | WAR;
            run("administrator list", cityList, hook, "", "list", 0);
            run("administrator upload", cityList, hook, " 5000000001 ", "add", 1);
            run("foreign waypoint", cityList, hook, "5000000002", null, 1);
            run("embedded waypoint data", cityList, hook, "5000000001 forged", null, 1);
        }
        System.out.println("Guild and City server waypoint routes passed " + cases + " cases");
    }
}
