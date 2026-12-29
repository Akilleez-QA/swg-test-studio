"""U1616 W9 setup diagnostics. Input is an already authenticated, sanitized projection."""
_STAGES = {}


def _add(stage, prefix, tokens):
    for token in tokens.split():
        _STAGES['m404-' + prefix + token] = stage


_add('road', 'road-road-', '''
scope binding ordinary template path pool level skill-pool cost chain gap plan budget
bank-missing total live-cap current-level working phase spent learned xp-short level-short
existing-path decrease drift advance start before unexpected-ready unsettled''')
_add('road', 'road-', 'context-scope')
for stage in ('road', 'receipt'):
    _add(stage, stage + '-profession-', 'scope order spent drift path track slots')
_add('receipt', 'receipt-', 'profession-incomplete size')
_add('receipt', '', 'observe-order plan-incomplete')
_add('observation', '', 'observe-scope')
_add('road', '', 'plan-identity')
_add('skills', '', 'root balance')
_add('ledger', '', 'bank xp extra interference')
_add('train', 'train-', 'spent incomplete')
_add('train', 'train1591-', '''
scope window template ordinary level ledger list key root allocation plan spent drift points final''')
for i in range(1, 18):
    for name in '''rank source tree prof restriction preclusion requires order tier balance
                   before grant-unknown grant readback'''.split():
        _add('train', 'train1591-', name + '-' + str(i))
_add('gear', 'gear-', 'scope binding request phase ordinary training bag left slots condition custody')
_add('supply', 'gear-', 'spent hand stock prior create created supply')
_add('equip', 'gear-', '''template replay changed record cert range template-drift equip order worn
                           cache pending settle''')
for stage in ('supply', 'equip'):
    _add(stage, stage + '-', 'fixture-id fixture-owner timer')
_add('receipt', 'receipt-', 'fixture-owner')
_EFFECTS = {'m404-command': ('burstAvailable',), 'm404-proc-mod': ('procBase','proc'),
            'm404-proc-list': ('procActive',), 'm404-accuracy': ('modBase','modTotal')}
HOLDS = frozenset(_STAGES)
_READS = frozenset(side+'.'+field for side in ('before','after') for field in
                   'level bank xp earned allocated burst accuracy modifiers proc list'.split())


def detail(hold, training, issue):
    """Only receives public codes. Never pass the private token to a diagnostic."""
    data = training if type(training) is dict else {}
    first = data.get('firstMissing')
    finding = data.get('finding')
    after = data.get('after') or {}
    effect = None
    if type(finding) is str and finding in _EFFECTS:
        fields = _EFFECTS[finding]
        values = {k:after.get(k) for k in fields}
        confirmed = data.get('trained') == 17 and after.get('allocated') == 17
        effect = dict(finding=finding, observed=values, trained=confirmed if
                      data.get('trained') is not None and after.get('allocated') is not None else None)
    if type(first) is not str or first not in _READS | HOLDS | _EFFECTS.keys():
        first = None if first is None else 'unknown'
    info = dict(firstMissing=first, effect=effect)
    if hold is None:
        if issue not in ('m404-command','m404-command-unknown'):
            return None
        measured = data.get('trained') == 17 and after.get('allocated') == 17
        missing = measured and after.get('burstAvailable') is False and issue == 'm404-command'
        info.update(kind='trained-effect' if missing else 'insufficient-evidence',
                    reason=issue, burstAvailable=after.get('burstAvailable'))
        return ('post-training', 'Burst available after 17 verified ranks', info,
                'Compare confirmed ranks and the measured Burst command list before any send.'
                if missing else 'Recover the original allocation and command readback. Keep unknown availability unresolved.')
    if hold not in HOLDS:
        return None
    stage = _STAGES[hold]
    info.update(kind='setup-rejection', reason=hold)
    if hold == 'm404-receipt-size':
        expected = 'ASCII profession body up to 16384 bytes and encoded setup up to 4096 bytes'
        correction = ('Check original ASCII encoding, decoded body length and full encoded envelope size. '
                      'Correct lossless serialization without truncation. The specific failed limit is unknown.')
    elif stage == 'train':
        expected = 'One approved 17-rank sequence and exact learned-prefix readback'
        correction = 'Check the exact rank, prerequisites and free points against the confirmed prefix.'
        suffix = hold.rsplit('-',1)[1]
        if suffix.isdigit():
            info['rank'] = int(suffix)
        if '-grant-unknown-' in hold:
            correction = 'The grant raised an exception. Recover its original return and learned-state evidence without replay.'
        elif '-grant-' in hold:
            correction = 'Check the failed grant and failedGrant field against the original rank and pre-grant balance.'
        elif '-readback-' in hold:
            correction = 'Compare the accepted grant with the missing learned-rank readback at the same ordinal.'
    elif stage in ('gear','supply','equip'):
        expected = 'Single sealed CDEF, valid custody, certification and settled right-hand slot'
        correction = 'Check '+hold+' against the original marker, owner, weapon data, cert and current slot. Never resupply.'
    elif stage in ('observation','receipt'):
        expected = 'One same-subject before and settled after observation in the original setup'
        correction = 'Match '+hold+' to the original plan, seal, component flags and paired read order.'
    elif stage == 'road':
        expected = 'Approved Medic path and matching source, earned XP and settled level'
        correction = 'Match '+hold+' to the original path, skill template, XP bank and observed settlement.'
    else:
        expected = 'Measured skills and XP ledger with no unrelated allocations or active procs'
        correction = 'Compare '+hold+' against the original before and after ledger and active proc list.'
    return 'setup-'+stage, expected, info, correction
