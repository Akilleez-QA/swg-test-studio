"""Bind inside the authenticated supervisor only. Never accept hooks from worker data."""
from types import SimpleNamespace


def bind(intake, journal, committed, result):
    """Supply the same verified modules that enforce pair admission and custody."""
    CASE, ERR = intake.CASE, intake.ERR
    require, pin, check_pair = intake.require, intake.pin, intake.check_pair
    collect_committed = committed.collect_committed
    originals, ended = journal.originals, result.ended

    def stamp(j,doc):
        require(j['id']==CASE and j.get('phase1628') is True and j['tester']=='W8' and
                j['status']=='submitted' and j['stage']=='retired' and not j['driver_active']
                and ended(j) and pin(doc)==j['expected'] and doc['authorization']==j['authorization_sha']
                and doc['creations']=={k:r['creation_receipt_sha'] for k,r in j.get('births',{}).items()}
                and all(doc[k]==j[k] for k in ('id','tester','attempt','generation','events','recipe')),ERR)
        return pin([j['expected'],j.get('gift1595',[]),j['action'],j['exit'],j['disposition'],
                    j['revision'],j['deployment'],j['bindings'],j['authorization_sha']])

    def authenticate(j,doc,worker,store):
        digest=stamp(j,doc)
        measured=doc['result']['measured']
        require(type(measured) is bool and 'verified1678' not in j,ERR)
        mode='pass' if measured else 'partial'
        if j.get('gift1595'):
            origin=worker.conn
            g=origin.parent.bound['grant']
            check_pair(j,g)
            records=originals(j,g,store)
            host=origin.result['host'] if origin.result else dict(stage='binding',hold=True,transfer=None,duplicate=None)
            def trusted(job,grant,rows,h,r):
                return job==j and g==grant and rows==records and h==host and r==doc
            require(collect_committed(j,g,store,host,doc,mode,authenticate=trusted) is True,ERR)
        else:
            require(not measured and not j['action'] and not j['events'] and
                    doc['result']['observation']['transfer'] is None,ERR)
        return dict(digest=digest,mode=mode)

    def validate(j,doc,mode):
        expected=j['verified1678']
        require(mode in ('pass','partial') and expected['digest']==stamp(j,doc)
                and (mode=='partial' or (expected['mode']=='pass' and j['action'] is True and
                     doc['result']['measured'] is True and len(j['gift1595'])==37 and
                     all('commit' in row for row in j['gift1595']))),ERR)

    return SimpleNamespace(authenticate=authenticate, validate=validate, ended=ended)
