#ifndef SWG_QA_CURSOR1718_H
#define SWG_QA_CURSOR1718_H
// UI thread only. QA host binds one stable source and destination viewer
// immediately before the original gesture. No widget ownership, IO or dispatch.
namespace Cursor1718
{
    struct Cut {
        long drag, x, y;
        unsigned long long releaseOrdinal;
        bool linked;
        bool started, heartbeat, hoverGood, rendered, dedicated, normalAlias;
        bool released, sameTarget, releaseGood, interrupted;
    };
    struct One {
        Cut cut;
        void const *source, *target, *echo;
        bool armed;
        One() : cut(), source(0), target(0), echo(0), armed(false) {}
        bool bind(void const *packViewer, void const *launcherViewer) {
            if (armed || !packViewer || !launcherViewer || packViewer==launcherViewer) return false;
            source=packViewer; target=launcherViewer; armed=true;
            return true;
        }
        bool active() const { return armed && !cut.interrupted && !cut.released; }
        void change(long serial, void const *from, void const *image) {
            if (cut.released) {
                if (!cut.linked || from || image) cut.interrupted=true;
                source=target=echo=0;
                return;
            }
            if (!active()) return;
            if (cut.started || !image || from!=source || serial<=0) { cut.interrupted=true; return; }
            cut.drag=serial; echo=image; cut.started=true;
        }
        void invalidate() {
            if (!active()) return;
            cut.heartbeat=false; cut.rendered=false; cut.dedicated=false; cut.normalAlias=false;
            cut.hoverGood=false;
        }
        bool matches(long serial, void const *from, void const *image, void const *to) const {
            return cut.started && serial==cut.drag && from==source && image==echo && to==target;
        }
        void beat(long serial, void const *from, void const *image, void const *to, long x, long y, bool good) {
            if (!active()) return;
            if (!matches(serial,from,image,to)) { invalidate(); return; }
            if (!cut.heartbeat || cut.x!=x || cut.y!=y || cut.hoverGood!=good) invalidate();
            cut.x=x; cut.y=y; cut.heartbeat=true; cut.hoverGood=good;
        }
        bool aligned(long serial, void const *from, void const *image, void const *to, long x, long y) const {
            return cut.heartbeat && matches(serial,from,image,to) && cut.x==x && cut.y==y;
        }
        void render(long serial, void const *from, void const *image, void const *under,
                    long x, long y, bool good, bool dedicated, bool alias) {
            if (!active()) return;
            if (!aligned(serial,from,image,under,x,y) || good!=cut.hoverGood) { invalidate(); return; }
            cut.rendered=true; cut.dedicated=dedicated; cut.normalAlias=alias;
        }
        void release(long serial, void const *from, void const *image, void const *to,
                     long x, long y, bool good) {
            if (!armed || cut.interrupted) return;
            if (cut.released) { cut.interrupted=true; return; }
            cut.sameTarget=aligned(serial,from,image,to,x,y);
            cut.releaseGood=good; cut.released=true;
        }
        void link(void const *from, void const *image, void const *context,
                  void const *to, unsigned long long ordinal) {
            if (!armed) return;
            if (!cut.released || cut.interrupted || cut.linked || !cut.releaseGood ||
                !cut.sameTarget || context!=target || to!=target || from!=source ||
                !echo || image!=echo) { cut.interrupted=true; return; }
            cut.releaseOrdinal=ordinal;
            cut.linked=true;
            source=target=echo=0;
        }
        void close() {
            if (!cut.linked) cut.interrupted=true;
            source=target=echo=0;
        }
    };
    // Defined once in UIManager.cpp. Never arm from an inventory action.
    One & observation();
}
#endif
