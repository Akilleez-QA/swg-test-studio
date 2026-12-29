#pragma once
// Private QA only. Construct, call and destroy on the simulation thread.
// Host owns the verified scope, dispatch, founder lifetimes and concrete Port.
// Destroy this member FIRST. No native entry from a packet or script.
#include "Observer1223.h"

namespace Observer1223 {
class Lifecycle1315 final {
    Lease const expected;
    Port const &port;
    bool tried=false, attached=false, closed=false, signalled=false;
    bool same(Lease const &k) const {
        return k.request==expected.request && k.tester==expected.tester &&
            k.recipe==expected.recipe && k.build==expected.build &&
            k.attempt==expected.attempt && k.generation==expected.generation &&
            k.id[0]==expected.id[0] && k.id[1]==expected.id[1];
    }
    bool current() const {
        return attached && !closed && watch().port==&port &&
               same(watch().key) && watch().founders();
    }
    bool hold() noexcept { close(); return false; }
public:
    // expected comes from Pair1223.observe's verified owner order, never JS.
    Lifecycle1315(Lease const &scope, Port const &p):expected(scope),port(p) {}
    Lifecycle1315(Lifecycle1315 const &)=delete;
    Lifecycle1315 &operator=(Lifecycle1315 const &)=delete;
    ~Lifecycle1315() noexcept { close(); }
    void close() noexcept {
        if(closed)return;
        closed=true;
        if(attached && watch().port==&port) Observer1223::close();
        attached=false;
    }
    // port1223.bind only from beforeMenu(actor,declare) after session.members.
    bool attach(Lease const &k) noexcept {
        if(closed || tried)return hold();
        tried=true;
        try {
            if(!same(k) || watch().spent || watch().port || !port.current(expected))return hold();
            attached=Observer1223::attach(expected,port);
            if(!attached || !current())return hold();
            return true;
        } catch(...) { return hold(); }
    }

    // Private post-update gate, outside GuildObject iteration. Call from the
    // normal settled simulation turn, never from a room notice or a timer.
    // allow only enables the existing winner lane's next authenticated credit
    // observation. No frame construction, cursor buffering or projection here.
    // true means continue (including waiting), never a credit verdict.
    template<class Enable> bool afterUpdate(Enable &&allow) noexcept {
        if(closed)return false;
        if(!attached)return true;
        try {
            Watch &w=watch();
            if(w.port!=&port || !w.valid())return hold();
            if(w.stage!=Watch::applied)return true;
            int const i=w.winner;
            if((i!=0 && i!=1) || w.serial!=1 || w.mask!=3 || w.reads!=3 ||
               !current())return hold();
            if(!w.scores(i,1,0)){
                if(!signalled && w.scores(i,0,0))return true;
                return hold();
            }
            if(!signalled){
                signalled=true;
                if(!allow(i) || !current())return hold();
            }
            return true;
        } catch(...) { return hold(); }
    }

    // port1223.read supplies a fresh empty typed sink. Discard it on false.
    template<class Sink> bool project(std::string const &role,std::string const &kind,Sink &out) noexcept {
        try {
            if(!current() || (role!="actor" && role!="partner"))return hold();
            if(kind=="credit"){
                Watch const &w=watch();
                if(!signalled || w.stage!=Watch::applied || w.winner!=(role=="actor"?0:1))
                    return hold();
            } else if(kind!="mutual")return hold();
            if(!Observer1223::project(role,kind,out) || !current())return hold();
            return true;
        } catch(...) { return hold(); }
    }
};
}
