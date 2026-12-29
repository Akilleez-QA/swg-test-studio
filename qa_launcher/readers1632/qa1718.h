#ifndef QA1718_H
#define QA1718_H
#ifdef STUDIO_QA_1718
#include "sharedFoundation/NetworkId.h"
namespace qa1718 {
typedef NetworkId::NetworkIdType Id;
// Studio supplies a one-gesture, UI-thread-only POD in the private host.
// No persistent pointers, packet access, allocation, input or transport hooks.
struct State {
    Id launcher, pack, actualLauncher, actualPack;
    void const *drag;
    void const *destination;
    unsigned long long release, logical, returned;
    unsigned releases, calls;
    bool invalid, resolved;
};
State *active() throw();
unsigned long long ordinal() throw();
struct Icon {
    State *s;
    Icon(void const *drag, void const *dest) throw() : s(active()) {
        if (!s) return;
        if (!dest || s->drag || s->releases++) { s->invalid=true; s=0; return; }
        s->drag=drag;
        s->destination=dest;
        s->release=ordinal();
    }
    ~Icon() throw() {
        if (s) { s->drag=0; s->destination=0; }
    }
};
inline void resolved(void const *drag,void const *dest,Id launcher,Id pack) throw() {
    State *s=active();
    if (!s) return;
    if (s->drag!=drag || s->destination!=dest || s->launcher!=launcher || s->pack!=pack)
        s->invalid=true;
    else s->resolved=true;
}
struct Logical {
    State *s;
    Logical(Id launcher,Id pack) throw() : s(active()) {
        if (!s) return;
        if (!s->drag || !s->resolved || s->launcher!=launcher || s->pack!=pack || s->calls++) {
            s->invalid=true; s=0; return;
        }
        s->actualLauncher=launcher; s->actualPack=pack;
        s->logical=ordinal();
    }
    ~Logical() throw() { if (s) s->returned=ordinal(); }
};
}
#endif
#endif
