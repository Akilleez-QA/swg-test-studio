"""Apply only to the verified A325 QA component, never to stock scripts."""
from recipe import TRIALS, need, sha256

BASE='91cc3b0a259ad993f5b52a95a6bca3385414f1bfc18d8e521874f6d218c3e207'

def adapt(raw):
    need(sha256(raw).hexdigest()==BASE)
    source=raw.decode("ascii")
    names=',\n            '.join('"'+s+'"' for s in TRIALS)
    def replace(a,b):
        nonlocal source
        need(source.count(a)==1)
        source=source.replace(a,b)
    replace('boolean freshBaselineAndNoEarnedProgress()', '''boolean signedCreationTrialsMatch(obj_id actor) throws Exception;
        boolean freshBaselineAndNoEarnedProgress()''')
    replace('&& permit.freshBaselineAndNoEarnedProgress()', '''&& permit.signedCreationTrialsMatch(p)
            && permit.freshBaselineAndNoEarnedProgress()''')
    replace('("regular".equals(variant) || "b".equals(variant))','"regular".equals(variant)')
    replace('v946Require(open != null && done != null && done.length == 0, "quest-history");',
            '''v946Require(open != null && done != null && done.length == 9, "quest-history");
        java.util.Set<Integer> trials = new java.util.HashSet<>();
        for (String key : new String[] {
            '''+names+'''
        }) {
            int id = v946Id(key);
            v946Require(trials.add(id) && questIsQuestComplete(id,p)
                && !questIsQuestActive(id,p), "trial-state");
        }
        for (int id : done) v946Require(trials.remove(id), "trial-history");
        v946Require(trials.isEmpty(), "trial-missing");''')
    return source.encode("ascii")
