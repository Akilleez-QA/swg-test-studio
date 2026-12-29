#ifndef STUDIO_FIELD1722_H
#define STUDIO_FIELD1722_H
// Dormant private QA host ABI. active() returns null outside one bound
// UI-thread view. Never retain widget addresses after invalidation.
namespace Field1722 {
struct View {
    virtual void begin(void const *page,int tree,long tab) throw()=0;
    virtual void cell(void const *box,int tier,int grid) throw()=0;
    virtual void element(void const *box,void const *image,void const *style,
                         bool icon,char const *key) throw()=0;
    virtual void finish(void const *page) throw()=0;
    virtual void forget(void const *page) throw()=0;
    virtual void preview(void const *page,int tree,char const *base,char const *selected,
                         char const *parent,char const *parentBase,int points,
                         void const *rankText,void const *requirements) throw()=0;
    // Match only the registered widgets and the exact current frame.
    virtual bool tracks(void const *widget) const throw()=0;
    virtual void image(void const *widget,void const *style,bool ready,void const *canvas) throw()=0;
    virtual void text(void const *widget,void const *localText,void const *canvas) throw()=0;
};
View *active() throw();
}
#endif
