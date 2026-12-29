"""Read-only comparison of the reviewed Imperial v50 retirement with its v44 parent.

The Studio supervisor authenticates both original jobs and the actor ledger first.
Pass the unmodified cache1505.base result for the authenticated W7 parent, the
original board path as text for ticket reconstruction, and original report bytes.
No scheduling, eligibility decision, live access or changes to the actor ledger.
"""
from hashlib import sha256
import json
import re

CASE = 'Controller-P09-68'


def bind(*, attempt, report_sha, parent_expected, cache1505, cache825, fingerprint):
    """Bind release-local constants and vetted history modules only in the supervisor."""
    for value, size in ((attempt,32),(report_sha,64),(parent_expected,64)):
        if type(value) is not str or not re.fullmatch('[0-9a-f]{%d}' % size, value):
            raise ValueError('cache-retirement-reference')
    ATTEMPT, REPORT, W7 = attempt, report_sha, parent_expected

    def check(value, field):
        if not value:
            raise ValueError('cache-v50-' + field)


    def same(a, b, field):
        check(fingerprint(a) == fingerprint(b), field)


    def validate_v50(job, *, parent44, identity44, report_bytes, actors, original_root):
        """Return only the verified history commitment. Missing or changed inputs raise."""
        try:
            return _validate(job, parent44, identity44, report_bytes, actors, original_root)
        except (KeyError, TypeError, IndexError, AttributeError, OverflowError, RecursionError) as exc:
            raise ValueError('cache-v50-shape') from exc


    def _validate(j, old, identity, raw, actors, root):
        check(old['id'] == CASE and old['version'] == 44 and old['tester'] == 'W7'
              and old['expected'] == W7 and old['attempt'] != ATTEMPT, 'parent')
        fields = 'id requester source parent input request_sha spec tester recipe phase825 interaction'.split()
        same({k:j[k] for k in fields}, identity, 'identity')
        same({k:old[k] for k in fields if k not in ('tester','spec')},
             {k:identity[k] for k in fields if k not in ('tester','spec')}, 'intake')
        same(j['spec'], cache825.host1501(CASE, route='Imperial'), 'plan')
        check(j['id'] == CASE and j['tester'] == 'W11' and j['recipe'] == 'cache68imperial'
              and type(j['version']) is int and j['version'] == 50 and j['attempt'] == ATTEMPT
              and j['phase1478'] is True and type(j['phase825']) is int and j['phase825'] == 0
              and j['interaction'] is None and not {'grant','command','birth'} & j.keys(), 'scope')
        prior = fingerprint(old)
        link = dict(prior=old, commitment=prior, attempt=old['attempt'], action=False, disposition=old['issue'])
        same(j['history'], old['history'] + [link], 'history')
        dep = j['deployment']
        check(j['generation'] == j['plan']['generation'] == cache825.M34_GENERATION
              and dep['original1478'] == prior and dep['member'] == cache825.M34_MEMBER
              and dep['player'] == cache825.M34_PLAYER and dep['recipes'] == [j['recipe']]
              and j['revision'] != old['revision'] and type(j['serial']) is int
              and j['serial'] == len(j['history'])+1, 'deployment')
        check(j['status'] == 'submitted' and j['stage'] == 'retired' and j['driver_active'] is False
              and not j.get('pending') and not j.get('peer_uncertain') and j['action'] is False
              and j['events'] == [] and j['issue'] == 'setup', 'retirement')
        check(cache1505.ended(j, True) and type(j['exit']['actor']['code']) is int, 'logout')
        same(j['disposition'], dict(retired=j['bindings'], quarantined={}, ordinary_logout={'actor':True}), 'slots')
        check(type(raw) is bytes and sha256(raw).hexdigest() == REPORT, 'report-bytes')
        same(j['report'], dict(path='evidence/'+ATTEMPT+'/fresh.json', sha256=REPORT), 'reference')
        doc = json.loads(raw)
        check(fingerprint(doc) == j['expected'] == j['review']['expected']
              and j['review']['reviewer'] == 'W1' and j['review']['outcome'] == j['outcome'] == 'partial', 'review')
        check(set(j['births']) == set(j['commitments']) == {'actor'} and ATTEMPT+':partner' not in actors, 'birth')
        birth = j['births']['actor']
        same(actors[ATTEMPT], birth, 'actor')
        # The original helper consumes a scratch lookup. Never pop from the supplied ledger.
        cache1505.verify_birth(root, {'fresh_actors':actors}, j, {ATTEMPT:actors[ATTEMPT]})
        check(all(other.get(k) != birth[k] for key,other in actors.items() if key != ATTEMPT
                  for k in ('actor','account','profile','creation_receipt_sha')), 'duplicate-birth')
        for k in ('id','attempt','tester','recipe','generation','events'):
            same(doc[k], j[k], 'report-'+k)
        check(doc['authorization'] == j['authorization_sha'] and doc['creation'] is None
              and doc['creations'] == {'actor':birth['creation_receipt_sha']}, 'report-binding')
        request = doc['result']['receipts']['actor']['request']
        check(type(request) is str and re.fullmatch('[0-9a-f]{64}', request), 'request')
        same(doc['result'], dict(measured=False, issue='setup', failure='ValueError',
             receipts={'actor':dict(request=request,setup=None,hold='setup-hold-cache-residency')}), 'evidence')
        return fingerprint(j)

    return validate_v50
