package script.test;

import script.obj_id;
import static script.base_class.*;
import java.util.*;
import java.util.function.BooleanSupplier;

// Outbound only. The trusted login hook keeps one instance per selected login.
// Never attach this class as a script or take message text from a request.
final class ProgressionOwner {
    private final obj_id self;
    private final StudioProgression.Selection selected;
    private final BooleanSupplier sameLogin;
    private final String tuple;
    private boolean ended;

    private ProgressionOwner(obj_id self, StudioProgression.Selection selected, BooleanSupplier sameLogin) {
        this.self=self;
        this.selected=selected;
        this.sameLogin=sameLogin;
        tuple=selected.characterId+"|"+selected.login+"|"+UUID.randomUUID().toString().replace("-","");
    }

    static ProgressionOwner pending(obj_id self, StudioProgression.Selection selected,
                                    BooleanSupplier sameLogin) throws Exception {
        ProgressionOwner owner=new ProgressionOwner(self,selected,sameLogin);
        owner.checkOwner();
        check(selected.roadmap.equals(getSkillTemplate(self)) && selected.level==getLevel(self));
        owner.send("P","");
        return owner;
    }

    private static void check(boolean ok) {
        if(!ok) throw new IllegalStateException("owner-delivery");
    }

    private void checkOwner() throws Exception {
        StudioProgression.identity(self,selected,sameLogin);
        check(self.isLoaded() && self.isInitialized() && !self.isBeingDestroyed() &&
              isInWorld(self) && getPlayerIdleSeconds(self)>=0);
    }

    private void send(String kind,String suffix) throws Exception {
        String frame="STUDIO1|"+kind+"|"+tuple+suffix;
        check(frame.length()<=32767 && frame.matches("[!-~]+"));
        checkOwner();
        sendConsoleMessage(self,frame);
    }

    private static String names(List<String> entries) {
        check(entries.size()<=1024);
        for(String name:entries) check(name.matches("[A-Za-z0-9_]{1,128}"));
        return String.join(",",entries);
    }

    private static String encode(StudioProgression.Result r) {
        check(r.body.matches("object/creature/player/[a-z_]+[.]iff") &&
              r.roadmap.matches("[a-z][a-z0-9_]{0,47}") &&
              r.profession.matches("[a-z][a-z0-9_]{0,47}") &&
              r.working.matches("[a-z0-9_]{0,128}") &&
              r.xpType.matches("combat_general|entertainer|crafting") &&
              r.xp>=0 && r.points>=0 && r.level>=1 && r.level<=90);
        return "|"+r.body+"|"+r.roadmap+"|"+r.profession+"|"+r.level+"|"+r.working+
               "|"+r.xpType+"|"+r.xp+"|"+(r.root?"1":"0")+"|"+r.points+
               "|"+names(r.skills)+"|"+names(r.ranks);
    }

    void complete(StudioProgression.Result result) throws Exception {
        check(!ended);
        ended=true;
        checkOwner();
        String suffix;
        try {
            check(result.characterId.equals(Long.toString(selected.characterId)) && result.login==selected.login);
            suffix=encode(result);
            check(suffix.equals(encode(new StudioProgression.Result(self))) &&
                  suffix.length()+tuple.length()+10<=32767);
        } catch(Exception invalid) {
            send("F","");
            throw invalid;
        }
        send("C",suffix);
    }

    void failed() throws Exception {
        check(!ended);
        ended=true;
        send("F","");
    }

    void invalidate() { ended=true; }
}
