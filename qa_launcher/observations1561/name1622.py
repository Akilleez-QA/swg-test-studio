"""Offline data name only, after Studio authenticates the original W9 setup."""
if __package__:
    from . import accuracy404, medic1563
else:
    import accuracy404, medic1563

ENGLISH_SHA256 = '8d13a0b40dce4e78882f155306527081bd2646d2b544274c4c5f9937e04e2e4b'


def name1622(view, *, effective_path=None, stf=None):
    """Pass the strict split1611 view and independently resolved English bytes.
    No authentication, file access, display observation or verdict here.
    """
    if (type(view) is not dict or view.get('recipe') != 'medic404'
            or view.get('status') not in ('ready', 'hold')
            or 'profession1611' in view or 'profession1583' in view):
        raise ValueError('strict-medic-view-required')
    if view.get('m404') is not None or view['status'] == 'ready':
        if view['status'] == 'ready':
            medic1563.ready(view)
        else:
            medic1563.read(view['m404'], ())
    return accuracy404.lookup404(view, effective_path=effective_path,
                                  effective_sha256=ENGLISH_SHA256, stf=stf)
