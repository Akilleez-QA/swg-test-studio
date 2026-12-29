#ifndef STUDIO_SCOPE_1725_H
#define STUDIO_SCOPE_1725_H
#ifdef STUDIO_QA_1718
#include "qa1718.h"
#include "Cursor1718.h"
namespace scope1725 {
    typedef unsigned long long Order;
    // Private scalar copy only. Neither State nor widget addresses cross this boundary.
    struct Sample {
        qa1718::Id actualLauncher, actualPack;
        Order release, logical, returned;
        unsigned releases, calls;
        bool invalid, resolved, closed;
        Cursor1718::Cut cut;
    };
    class Scope {
        bool owns;
        Scope(Scope const &);
        Scope & operator=(Scope const &);
    public:
        Scope() throw();
        ~Scope() throw();
        bool finish(Sample &out) throw();
    };
    // Supplied only by the trusted original Studio UI host. No default grant.
    // UI-thread-only, synchronous, nonthrowing, no reentry. Consume once.
    namespace studio {
        bool onUIThread() throw();
        bool takeOriginal(qa1718::Id &launcher,qa1718::Id &pack,
                          void const *&packViewer,void const *&launcherViewer,
                          Order &lastObserved) throw();
        bool current() throw();
    }
}
#endif
#endif
