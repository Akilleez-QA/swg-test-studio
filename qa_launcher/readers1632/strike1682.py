def issuance(f,job,captures):
    """Trusted same-handle server facts and W7 cuts. Never project recipient success."""
    def evaluate(kind):
        try:
            if f.get('issue'):return f['issue']
            if any(f[k]!=job[k] for k in ('leader','inventory','group','faction','target','peer')):
                return 'encounter-mismatch'
            if f.get(kind+'Issue'):return f[kind+'Issue']
            body,=[x for x in captures if x['phase']=='corpse']
            def valid(x):
                return x['job']==job and x['complete'] is True and x['authoritative'] is True and all(
                    x[k]==job[k] for k in ('leader','inventory','faction'))
            if not valid(body) or body['credit']!=job['group']:return 'corpse-credit'
            disk=kind=='disk'
            if disk and (f['credit']!=job['group'] or body['rolled'] is not True):return 'disk-credit'
            draw=int(f[kind+'Roll'])
            limit=int(f[kind+'RollLimit'])
            if not 1<=draw<=100 or not 0<=limit<=100 or (disk and limit!=5):return 'draw-range'
            cuts=[x for x in captures if x['phase']==('created' if disk else 'before')]
            if draw>limit:
                if (cuts if disk else f.get('aug') or any(x.get('award') for x in cuts)):return 'draw-conflict'
                return 'natural-miss'
            if len(cuts)!=1:return 'origin-count'
            x=cuts[0]
            if not valid(x) or not x['ordinal']<body['ordinal']:return 'origin-coverage'
            if not x['award']:return 'no-issued-id'
            row,=[r for r in x['rows'] if r['id']==x['award']]
            if disk:
                if x['credit']!=job['group'] or x['rolled'] is not True:return 'origin-credit'
                if row['key']!=x['requested'] or row['key'] not in {
                    'item_eow_'+job['faction']+'_data_disk_'+str(i) for i in range(1,6)}:return 'disk-key'
            elif (f['aug']!=x['award'] or f['augParent']!=job['inventory']
                  or f['augTemplate']!=row['template']):return 'predeath-identity'
            return {'issued':x['award']}
        except KeyError as e:return 'missing-'+str(e.args[0])
        except (TypeError,ValueError):return 'ambiguous-cut-or-draw'
    return {k:evaluate(k) for k in ('aug','disk')}
