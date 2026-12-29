#ifndef STUDIO_WEAR1733_H
#define STUDIO_WEAR1733_H
// Private QA ABI, one UI-thread host. Borrow all arguments synchronously.
// Out of scope active() is null. Never retain a text or object pointer after scope.
namespace Wear1733 {
struct Reader {
    virtual void invalidate(void const *panel) throw()=0;
    virtual bool selected(void const *panel,void const *object) const throw()=0;
    virtual void begin(void const *panel,void const *object,void const *attributes) throw()=0;
    virtual bool formatting(void const *attributes,void const *object,void const *wearer) const throw()=0;
    virtual void line(void const *attributes,void const *object,void const *wearer,
                      char const *key,unsigned long start,unsigned long end) throw()=0;
    virtual void finish(void const *panel,void const *object,void const *attributes,bool ok) throw()=0;
    virtual void assign(void const *panel,void const *object,void const *textWidget,
                        void const *attributes) throw()=0;
    virtual bool tracks(void const *textWidget) const throw()=0;
    virtual void drawn(void const *textWidget,void const *localText,void const *canvas) throw()=0;
};
Reader *active() throw();
}
#endif
