#pragma once
// Creation transaction only. No API accepting a live character or quest list.
// Host supplies PlayerQuestData, NetworkId and a trusted, exclusive pending
// creation. Rows are staged before commit, never inserted into a live actor.
#ifdef SWG_STUDIO_QA_CREATION
#include <set>
#include <vector>
#include <utility>
namespace studio1355 {
template<class Creation>
bool seed(Creation & birth) {
    static char const * const keys[] = {
        "quest/som_kenobi_collectors_business_1",
        "quest/som_kenobi_cursed_shard_2",
        "quest/som_kenobi_hidden_treasure_2",
        "quest/som_kenobi_historian_2",
        "quest/som_kenobi_moral_choice_1",
        "quest/som_kenobi_reunite_shard_3",
        "quest/som_kenobi_samaritan_1",
        "quest/som_kenobi_serpent_shard_1",
        "quest/som_kenobi_symbiosis_1"
    };
    if (!birth.verifiedUncommittedSolo("W6-946-vartonis","vartonis946","regular")
        || !birth.emptyQuestHistory() || !birth.noPendingRewards()) return false;
    typedef std::pair<unsigned int, PlayerQuestData> Row;
    std::vector<Row> rows;
    std::set<unsigned int> ids;
    for (unsigned i=0; i<9; ++i) {
        unsigned const id=birth.loadedQuestId(keys[i]);
        if (!id || !ids.insert(id).second || !birth.exactQuestName(id,keys[i]))
            return false;
        PlayerQuestData q(NetworkId::cms_invalid);
        q.complete();
        if (!q.isCompleted() || q.hasReceivedReward()) return false;
        rows.push_back(Row(id,q));
    }
    // The host binds the spent intent, empty history, actor and assignment
    // atomically. A false result must never lead to a second submission.
    return birth.stageCreationTrialsOnce(rows);
}
}
#endif
