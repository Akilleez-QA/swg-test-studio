#pragma once
#include "Host1319.h"
#include <functional>
#include <utility>

namespace qa1315 {
// Private simulation-side member. The supervisor must own the callable
// until close and destroy this member on the same turn thread.
class Applied1324 final {
    std::thread::id const thread;
    Binding1319 binding;
    std::function<bool(int)> enable;
    bool registered=false,attached=false,fired=false,running=false,closed=false;
    std::atomic<bool> failed{false};
    bool valid() const noexcept {
        return std::this_thread::get_id()==thread && !failed.load() && !closed && !running;
    }
    bool reject() noexcept { failed.store(true);return false; }
public:
    explicit Applied1324(Simulation1319 const &s)
        :thread(std::this_thread::get_id()),binding(s) {}
    Applied1324(Applied1324 const &)=delete;
    Applied1324 &operator=(Applied1324 const &)=delete;
    bool onApplied(std::function<bool(int)> allow) noexcept {
        if(!valid() || registered || !allow)return reject();
        registered=true;
        enable=std::move(allow);
        return true;
    }
    // Only after the supervisor has matched the incoming lease to the
    // immutable dispatch and both ordinary guild creations are confirmed.
    bool attachVerified() noexcept {
        if(!valid() || !registered || attached)return reject();
        running=true;
        attached=binding.attach();
        running=false;
        return (attached && valid()) || reject();
    }
    // Call after normal guild processing on each settled simulation turn.
    // Waiting is not a frame. The lifecycle alone decides when to signal.
    bool afterUpdate() noexcept {
        if(!valid() || !registered)return reject();
        running=true;
        bool ok=binding.afterUpdate([this](int index) {
            if(failed.load() || !attached || fired || (index!=0 && index!=1))return false;
            fired=true;
            return enable(index) && !failed.load();
        });
        running=false;
        return (ok && valid()) || reject();
    }
    template<class Sink>
    bool project(std::string const &role,std::string const &kind,Sink &out) noexcept {
        if(!valid() || !attached || (kind=="credit" && !fired))return reject();
        running=true;
        bool ok=binding.project(role,kind,out);
        running=false;
        return (ok && valid()) || reject();
    }
    void close() noexcept {
        if(thread!=std::this_thread::get_id() || running){reject();return;}
        if(closed)return;
        closed=true;
        binding.close();
        enable=nullptr;
    }
    ~Applied1324() noexcept { close(); }
};
}
