#ifdef STUDIO_QA_1718
#include "scope1725.h"
namespace {
    // One private host instance per original capture. Never reuse this slot.
    qa1718::State state1725;
    scope1725::Order order1725;
    const scope1725::Order max1725=9007199254740991ULL;
    bool spent1725, open1725;
    void clear1725() throw() {
        open1725=false;
        Cursor1718::One &cursor=Cursor1718::observation();
        cursor.close();
        cursor.armed=false;
        state1725.drag=0;
        state1725.destination=0;
    }
}
qa1718::State *qa1718::active() throw() {
    if (!scope1725::studio::onUIThread() || !open1725) return 0;
    if (state1725.invalid || !scope1725::studio::current()) {
        state1725.invalid=true;
        clear1725();
        return 0;
    }
    return &state1725;
}
unsigned long long qa1718::ordinal() throw() {
    if (!active()) return 0;
    if (order1725>=max1725) {
        state1725.invalid=true;
        clear1725();
        return 0;
    }
    return ++order1725;
}
scope1725::Scope::Scope() throw() : owns(false) {
    if (!studio::onUIThread() || spent1725) return;
    spent1725=true;
    void const *from=0;
    void const *to=0;
    if (!studio::takeOriginal(state1725.launcher,state1725.pack,from,to,order1725)
        || !studio::current() || state1725.launcher<=0 || state1725.pack<=0
        || state1725.launcher==state1725.pack || order1725>=max1725
        || !Cursor1718::observation().bind(from,to)) {
        state1725.invalid=true;
        clear1725();
        return;
    }
    open1725=true;
    owns=true;
}
scope1725::Scope::~Scope() throw() {
    if (owns) {
        state1725.invalid=true;
        clear1725();
    }
}
bool scope1725::Scope::finish(Sample &out) throw() {
    out=Sample();
    if (!owns || !studio::onUIThread()) return false;
    // Finish only after unwinding Icon and Logical. Premature close cannot certify a call.
    qa1718::State &s=state1725;
    if (!qa1718::active() || s.drag || s.destination) s.invalid=true;
    owns=false;
    clear1725();
    Cursor1718::One const &cursor=Cursor1718::observation();
    out.closed=!s.drag && !s.destination && !cursor.source && !cursor.target && !cursor.echo;
    out.cut=cursor.cut;
    out.actualLauncher=s.actualLauncher;
    out.actualPack=s.actualPack;
    out.release=s.release;
    out.logical=s.logical;
    out.returned=s.returned;
    out.releases=s.releases;
    out.calls=s.calls;
    out.resolved=s.resolved;
    out.invalid=s.invalid || !out.closed;
    if (out.cut.linked && (!out.release || out.cut.releaseOrdinal!=out.release))
        out.cut.interrupted=true;
    return true; // Copy available, never a transport or gameplay result.
}
#endif
