#include <cassert>
#include <string>
struct NetworkId {enum {cms_invalid};};
struct PlayerQuestData {
    bool completed;
    explicit PlayerQuestData(int):completed(false){}
    void complete(){completed=true;}
    bool isCompleted()const{return completed;}
    bool hasReceivedReward()const{return false;}
};
#define SWG_STUDIO_QA_CREATION
#include "BirthTrials.h"
struct Synthetic {
    bool fresh=true,empty=true,pending=false,duplicate=false,mismatch=false;
    unsigned calls=0,staged=0;
    bool verifiedUncommittedSolo(std::string key,std::string recipe,std::string variant){
        return fresh&&!staged&&key=="W6-946-vartonis"&&recipe=="vartonis946"&&variant=="regular";
    }
    bool emptyQuestHistory(){return empty;}
    bool noPendingRewards(){return !pending;}
    unsigned loadedQuestId(char const *){return duplicate?1:++calls;}
    bool exactQuestName(unsigned,char const *){return !mismatch;}
    bool stageCreationTrialsOnce(std::vector<std::pair<unsigned,PlayerQuestData> > const& rows){
        assert(rows.size()==9);
        for(auto const& row:rows)assert(row.second.isCompleted()&&!row.second.hasReceivedReward());
        return ++staged==1;
    }
};
int main(){
    Synthetic ok;
    assert(studio1355::seed(ok)&&!studio1355::seed(ok)&&ok.staged==1);
    for(int i=0;i<5;i++){
        Synthetic bad;
        bad.fresh=i!=0;bad.empty=i!=1;bad.pending=i==2;bad.duplicate=i==3;bad.mismatch=i==4;
        assert(!studio1355::seed(bad)&&!bad.staged);
    }
}
