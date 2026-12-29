"""Build the bounded W3 variant from the inactive C766 host."""
from integrate import adapt


def build(base):
    sources=adapt(base)
    def edit(file,old,new):
        if sources[file].count(old)!=1:raise ValueError('unexpected creation workflow')
        sources[file]=sources[file].replace(old,new)
    f='fresh_create.py'
    edit(f,'    if _imperial(t):','    if _imperial(t) or (t.get("id")=="Controller-P13-367" and t.get("tester")=="W3" and t.get("recipe")=="entertainer367"):')
    edit(f,'def create(ticket, private_dir, library):','def create(ticket, private_dir, library, *, renew=None, collisions=None):')
    edit(f,'return _create(ticket, private_dir, library)','return _create(ticket, private_dir, library, renew=renew, collisions=collisions)')
    edit(f,'*, anchor=None, seen=()):','*, anchor=None, seen=(), renew=None, collisions=None):')
    edit(f,'            if response["status"]=="created":','''            if (ticket["id"]=="Controller-P13-367" and ticket.get("recipe")=="entertainer367"
                    and ticket["tester"]=="W3" and callable(renew) and collisions==[]):
                names={name}
                while response==dict(status="rejected",reason="creation-refused",refusal="name-in-use"):
                    collisions.append("name-in-use")
                    if len(names)>=3:break
                    # Each completed worker closed its peer. Next worker must
                    # authenticate the same account with an empty roster again.
                    candidate=_name(ticket)
                    if candidate in names or not re.fullmatch("[A-Z][a-z]{9}",candidate):break
                    renew()
                    verify()
                    _ticket(ticket)
                    if time.time()>=ticket["expires"]:break
                    private=dict(private,name=candidate)
                    _exclusive(fd,stem+".next"+str(len(names)),private)
                    names.add(candidate)
                    verify()
                    started=int(time.time()*1000)
                    response=_invoke(library,private)
                    verify()
            if response["status"]=="created":''')
    edit('fresh_operator.py','        birth=fresh_create.create(task_ticket,folder,lib)','''        if j.get("phase1443") is True and case=="Controller-P13-367":
            result["name_refusals"]=[]
            birth=fresh_create.create(task_ticket,folder,lib,renew=lambda:q.check(*args),
                collisions=result["name_refusals"])
        else:
            birth=fresh_create.create(task_ticket,folder,lib)''')
    return sources
