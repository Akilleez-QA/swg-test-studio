"""One authenticated single-subject record per invocation. No storage or authority."""
if __package__:
    from . import identity1584, progression1584, expertise1584, equipment1584, result1584
else:
    import identity1584, progression1584, expertise1584, equipment1584, result1584


def compose(record, *, authenticate):
    """Studio's trusted loader binds the job, receipt, starter, report metadata
    and approved registry.plan entry together. Refuse unverified input before
    running any verifier. No previous job or default actor is consulted.
    """
    bundle = authenticate(record)
    if type(bundle) is not dict:
        raise ValueError('unverified-record')
    meta, job = bundle.get('meta'), bundle.get('job')
    if (type(meta) is not dict or type(job) is not dict or not job.get('attempt')
            or job['attempt'] != meta.get('attempt')):
        raise ValueError('attempt-binding')
    requested, entry = bundle.get('requested'), bundle.get('entry')
    setup = bundle.get('setup')
    observed = dict(job=job, setup=setup, starter=bundle.get('starter'))
    identity = identity1584.verify(requested, observed, entry)
    stop = bundle.get('stop')
    if stop is not None:
        # A non-ready setup cannot pass W8. Keep the authenticated first
        # producer failure instead of replacing it with "not ready".
        if type(stop) is not dict or (stop.get('ok') is not False and stop.get('ok') is not None):
            raise ValueError('invalid-stop')
        if identity['ok'] or identity['firstMissing'] == 'setup':
            return result1584.project(meta, [stop])
    # W8 uses bounded absence codes. They are not measured values.
    code = identity.get('actual')
    if not identity['ok'] and code in ('unknown','missing','unobserved','unavailable',
                                        'unresolved','unconfirmed','unverified'):
        field = identity['firstMissing']
        expected = identity.get('expected')
        row = dict(component='identity', field=field, ok=None, reason='identity-'+code,
                   requested=expected.replace(' ', '-') if type(expected) is str else expected)
        if code != 'missing':
            row['observed'] = None
        if type(setup) is dict:
            state = setup.get('profession1583')
            if ((field == 'profession1583' and field not in setup) or
                    (field.startswith('profession1583.') and type(state) is dict
                     and field.split('.',1)[1] not in state)):
                row.pop('observed', None)
        return result1584.project(meta, [row])
    required = ['identity']
    results = dict(identity=identity)
    if identity['ok']:
        state = dict(setup['profession1583'], actor=setup['actor'])
        if set(requested) - {'template','creation','profession','tracks','progression','expertise','equipment'}:
            raise ValueError('unmapped-condition')
        if 'progression' in requested or requested.get('tracks'):
            required.append('progression')
            results['progression'] = progression1584.verify(requested, state, entry)
        if requested.get('expertise') not in (None, [], {}):
            required.append('expertise')
            result = expertise1584.verify(requested, state, entry)
            results['expertise'] = expertise1584.project(result)
        if requested.get('equipment') not in (None, []):
            required.append('equipment')
            results['equipment'] = equipment1584.verify(requested, state, entry)
    return result1584.components(meta, required, results)
