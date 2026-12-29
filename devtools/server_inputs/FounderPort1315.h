#pragma once
// Private in-process adapter. One simulation thread. No script or network entry.
#include "Observer1223.h"
#include "serverGame/Client.h"
#include "serverGame/PlayerCreatureController.h"
#include "serverGame/PlayerObject.h"
#include "sharedObject/NetworkIdManager.h"
#include <memory>
#include <thread>
#include <atomic>
#include <set>
#include <chrono>

namespace qa1315 {
using Observer1223::Lease;
using Clock = std::chrono::steady_clock;

// Owned exclusively by the authenticated host. No raw profile or credential.
// The host retires each lifetime permanently on disconnect, replacement,
// loss of authority or migration (including events between calls).
struct Lifetime final {};
struct Receipt {
    std::string role,actor,attempt,generation,nonce,creationReceipt,requestDigest,setupDigest,peer;
    unsigned long long epoch=0;
    std::weak_ptr<Lifetime const> lifetime;
    CreatureObject const *creature=nullptr;
    Client const *client=nullptr;
    PlayerObject const *player=nullptr;
};
struct Dispatch {
    std::string caseId,authorization,measuredBuild,measuredGeneration;
    Lease lease;
    Clock::time_point expires;
    std::thread::id simulation;
    GuildObject const *master=nullptr;
    Receipt founders[2]; // actor then partner, never receipt arrival order
};
struct Host {
    // Return the same immutable signed admission instance only while its
    // original W1 grant, setup receipts, peer epochs and process remain current.
    // Null on missing evidence, stale state, revocation or re-entry.
    virtual std::shared_ptr<Dispatch const> verified() const = 0;
protected:
    ~Host() = default;
};
class FounderPort final : public Observer1223::Port {
    Host const &host;
    std::thread::id const thread;
    std::shared_ptr<Dispatch const> const dispatch;
    mutable std::atomic<bool> failed{false};
    mutable bool reading=false;
    static bool hex(std::string const &s,size_t n) {
        return s.size()==n && s.find_first_not_of("0")!=std::string::npos &&
               s.find_first_not_of("0123456789abcdef")==std::string::npos;
    }
    static bool same(Lease const &a,Lease const &b) {
        return a.request==b.request && a.tester==b.tester && a.recipe==b.recipe &&
               a.attempt==b.attempt && a.generation==b.generation && a.build==b.build &&
               a.id[0]==b.id[0] && a.id[1]==b.id[1];
    }
    static bool exact(Dispatch const &d) {
        auto const &k=d.lease;
        if(d.caseId!="Controller-P11-292" || k.tester!="W2" || k.recipe!="guild292" ||
           k.request!="454647b5afbacfe5e524860b6e4484d8fee7497d1513be8e759682ab205f45bb" ||
           !hex(k.attempt,32) || !hex(k.generation,64) || !hex(k.build,64) ||
           !hex(d.authorization,64) || d.measuredBuild!=k.build || d.measuredGeneration!=k.generation ||
           k.id[0]==k.id[1])return false;
        std::set<std::string> seen{k.attempt,k.generation,d.authorization};
        if(seen.size()!=3)return false;
        for(int i=0;i<2;++i) {
            auto const &r=d.founders[i];
            if(r.role!=(i?"partner":"actor") || r.actor!=k.id[i] || r.actor.empty() ||
               r.actor.front()=='0' || r.actor.size()>19 || r.actor=="1" ||
               (r.actor.size()==19 && r.actor>"9223372036854775807") ||
               r.actor.find_first_not_of("0123456789")!=std::string::npos ||
               r.attempt!=k.attempt || r.generation!=k.generation ||
               !hex(r.nonce,32) || r.nonce==k.attempt || !hex(r.creationReceipt,64) ||
               !hex(r.requestDigest,64) || !hex(r.setupDigest,64) || r.peer.empty() ||
               r.peer.size()>256 || !r.epoch || r.epoch>9007199254740991ULL || r.lifetime.expired() ||
               !r.creature || !r.client || !r.player) return false;
            for(auto s:{&r.actor,&r.nonce,&r.requestDigest,&r.setupDigest,&r.creationReceipt,&r.peer})
                if(!seen.insert(*s).second)return false;
        }
        auto const &a=d.founders[0];auto const &b=d.founders[1];
        return a.client!=b.client &&
            a.creature!=b.creature && a.player!=b.player &&
            (a.lifetime.owner_before(b.lifetime)||b.lifetime.owner_before(a.lifetime));
    }
    bool inspect(Lease const &k) const {
        auto const &d=*dispatch;
        if(thread!=d.simulation || !same(k,d.lease) || Clock::now()>=d.expires) return false;
        auto live=host.verified();
        if(!live || live.get()!=&d || live.owner_before(dispatch) || dispatch.owner_before(live)
            || !exact(d) || failed.load()) return false;
        auto m=ServerUniverse::getInstance().getMasterGuildObject();
        if(!m || m!=d.master || !m->isAuthoritative() || ServerWorld::getSceneId()!="tatooine")return false;
        for(auto const &r:d.founders) {
            // Resolve first. Never dereference a saved pointer to discover its ID.
            auto c=dynamic_cast<CreatureObject const *>(NetworkIdManager::getObjectById(NetworkId(r.actor)));
            if(!c || c!=r.creature || !c->isAuthoritative() || c->getNetworkId().getValueString()!=r.actor)
                return false;
            auto client=c->getClient();
            auto player=PlayerCreatureController::getPlayerObject(c);
            if(!client || client!=r.client || client->isGod() || client->isGodValidated() ||
               !player || player!=r.player || !player->isAuthoritative()) return false;
        }
        return !d.founders[0].lifetime.expired() && !d.founders[1].lifetime.expired() &&
               Clock::now()<d.expires;
    }
    bool reject() const noexcept {failed.store(true);return false;}
public:
    explicit FounderPort(Host const &h):host(h),thread(std::this_thread::get_id()),dispatch(h.verified()) {}
    FounderPort(FounderPort const &)=delete;
    FounderPort &operator=(FounderPort const &)=delete;
    bool current(Lease const &k) const noexcept override {
        if(failed.load() || thread!=std::this_thread::get_id() || !dispatch || reading)return reject();
        reading=true;
        bool ok=false;
        try {ok=inspect(k);} catch(...) {ok=false;}
        reading=false;
        return ok && !failed.load() ? true : reject();
    }
    CreatureObject const *founder(int role) const noexcept override {
        if(role<0 || role>1 || !dispatch){reject();return nullptr;}
        return current(dispatch->lease)?dispatch->founders[role].creature:nullptr;
    }
};
}
