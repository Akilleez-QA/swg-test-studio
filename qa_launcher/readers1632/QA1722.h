#ifndef QA1722_WHEEL_H
#define QA1722_WHEEL_H
#include "UITableModelDefault.h"

// One static client image, one UI thread, one externally bound presentation.
// No callback opens a scope. No UI object is retained in the returned sample.
namespace QA1722 {
enum { MaxText=128, MaxRows=256 };
enum Fault { None, Unbound, Overlap, Identity, Order, Limit, Ambiguous, Text, Unavailable };
struct Sample {
    unsigned long long frame, revision;
    int level, rows, visualRow;
    bool learned, nodeSeen, modelSeen, commandSeen, drawSeen;
    unsigned short label[MaxText+1], drawn[MaxText+1];
    Fault fault;
    // No visibility, clipping or presentation assertion is made by this type.
};
namespace detail {
struct State {
    const void *owner, *player, *table;
    const UITableModelDefault *model;
    const UIData *cell;
    Sample out;
    unsigned draws;
    bool rebuilding;
};
inline State *&active() throw() {
#if defined(_MSC_VER)
    static __declspec(thread) State *value=0;
#else
    static thread_local State *value=0;
#endif
    return value;
}
inline void fail(State &s, Fault fault) throw() {
    if(s.out.fault==None) s.out.fault=fault;
}
template<class T> inline bool key(T const &v, char const *name) {
    unsigned i=0;
    for(;name[i];++i) if(i>=v.size() || v[i]!=name[i]) return false;
    return i==v.size();
}
template<class T> inline bool copyText(unsigned short *to,T const &from) {
    if(!from.size() || from.size()>MaxText) return false;
    for(unsigned i=0;i<from.size();++i) {
        unsigned code=static_cast<unsigned>(from[i]);
        if(!code || code>65535u) return false;
        to[i]=static_cast<unsigned short>(code);
    }
    to[from.size()]=0;
    return true;
}
}
class Scope {
    detail::State state;
    Scope(Scope const &);
    Scope &operator=(Scope const &);
public:
    Scope(const void *owner,const void *player,const void *table,
          unsigned long long frame,unsigned long long revision) throw() : state() {
        state.out.visualRow=-1;
        if(detail::active()) {
            detail::fail(*detail::active(),Overlap);
            state.out.fault=Overlap;
            return;
        }
        if(!owner || !player || !table || !frame || !revision) {state.out.fault=Unbound;return;}
        state.owner=owner;state.player=player;state.table=table;
        state.out.frame=frame;state.out.revision=revision;
        detail::active()=&state;
    }
    ~Scope() throw() {if(detail::active()==&state) detail::active()=0;}
    Sample finish() throw() {
        if(detail::active()!=&state) detail::fail(state,Unbound);
        else detail::active()=0;
        if(state.rebuilding || !state.out.modelSeen || !state.out.nodeSeen)
            detail::fail(state,Unavailable);
        return state.out;
    }
};
inline bool watching(const void *owner) throw() {
    detail::State *s=detail::active();
    return s && s->out.fault==None && s->owner==owner;
}
inline bool watchingTable(const void *table) throw() {
    detail::State *s=detail::active();
    return s && s->out.fault==None && s->table==table;
}
inline void invalidate(const void *owner,const void *table,const UITableModelDefault *model) throw() {
    if(!watching(owner)) return;
    detail::State &s=*detail::active();
    if(!model || table!=s.table) {detail::fail(s,Identity);return;}
    if(s.model) {detail::fail(s,Ambiguous);return;}
    s.model=model;s.rebuilding=true;
}
template<class K,class T> inline void row(const void *owner,const void *table,
    const UITableModelDefault *model,const UIData *cell,K const &cmd,T const &label) throw() {
    if(!watching(owner)) return;
    detail::State &s=*detail::active();
    try {
        if(s.table!=table || model!=s.model || !cell || !detail::key(cmd,"me_drag_1"))
            {detail::fail(s,Identity);return;}
        if(!s.rebuilding || s.cell) {detail::fail(s,Ambiguous);return;}
        if(!detail::copyText(s.out.label,label)) {detail::fail(s,Text);return;}
        s.cell=cell;s.out.commandSeen=true;
    } catch(...) {detail::fail(s,Unavailable);}
}
template<class K> inline void sorted(const void *owner,const void *table,
    const UITableModelDefault *model,K const &skill,int count) throw() {
    if(!watching(owner)) return;
    detail::State &s=*detail::active();
    try {
        if(!s.rebuilding || table!=s.table || model!=s.model ||
           !detail::key(skill,"class_medic_phase1_04")) {detail::fail(s,Order);return;}
        if(count<0 || count>MaxRows || (!count && s.cell)) {detail::fail(s,Limit);return;}
        s.out.rows=count;s.rebuilding=false;s.out.modelSeen=true;
    } catch(...) {detail::fail(s,Unavailable);}
}
template<class T> inline void node(const void *owner,const void *player,int level,
    const void *page,const void *icon,T const &skill,bool learned) throw() {
    if(!watching(owner)) return;
    detail::State &s=*detail::active();
    try {
        if(!detail::key(skill,"class_medic_phase1_04")) return;
        if(!page || !icon || player!=s.player || level<0) {detail::fail(s,Identity);return;}
        if(s.out.nodeSeen) {detail::fail(s,Ambiguous);return;}
        s.out.nodeSeen=true;s.out.level=level;s.out.learned=learned;
    } catch(...) {detail::fail(s,Unavailable);}
}
template<class T,class Canvas> inline void draw(const void *table,const UITableModel *model,
    int visualRow,int col,T const &text,Canvas const &) throw() {
    if(!watchingTable(table)) return;
    detail::State &s=*detail::active();
    try {
        if(!s.out.modelSeen || model!=s.model || col!=1 || visualRow<0 || visualRow>=s.out.rows)
            {detail::fail(s,Order);return;}
        if(++s.draws>MaxRows) {detail::fail(s,Limit);return;}
        if(!s.cell) return;
        const UIData *cell=s.model->GetCellDataVisual(visualRow,col,UITableTypes::CT_text);
        if(!cell) {detail::fail(s,Unavailable);return;}
        if(cell!=s.cell) return;
        if(s.out.drawSeen) {detail::fail(s,Ambiguous);return;}
        if(!detail::copyText(s.out.drawn,text)) {detail::fail(s,Text);return;}
        s.out.drawSeen=true;s.out.visualRow=visualRow;
    } catch(...) {detail::fail(s,Unavailable);}
}
}
#endif
