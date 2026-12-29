"""Offline source join after W7 validation. No generation or class substitutions."""
import ast
from hashlib import sha256
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory


def checked(body, pin, label):
    if type(body) is not bytes or sha256(body).hexdigest() != pin:
        raise ValueError(label)
    return body


def join(w7, exchange, professions, bridge=None):
    """Return only changed source bytes. Caller retains all other checked W7 outputs.

    exchange is the post-observer, post-integrate1577 source. If and only if
    supplying the post-observer/pre-integrate source, pass the exact bridge bytes.
    """
    checked(w7['bank1599.py'],'4a7d1556348a8fc07b4777b3632ea637bd46fccf729e635e7e534cc6475eed6b','bank1599')
    checked(w7['host.py'],'3c0d0e2e5e62b082e27f907a11e96a29eacdc91e1c7595c513f2e14006128115','host')
    diag=checked(w7['diagnostic1561.py'],'f9dec66a13e5e750ffdb3554bf6f023c9dacdc6f33ce4e73180b3acec638f70d','shore-diagnostic')
    def get(name, pin):
        return checked((Path(professions)/name).read_bytes(),pin,name)
    out={'receipt1611.py':get('receipt1611.py','e7747eddf6e994b1887dd469631fb0680198b381df2b0bcee605a006246ec7c2'),
         'holds1620.py':get('holds1620.py','d7c3e96c63d452ac669e2891921cab37df38845be0c2ee873409fcc5275844ae')}
    with TemporaryDirectory() as td:
        def apply(delta):
            run(['patch','-s','-f','-F','0','-p1'],input=delta,cwd=td,check=True)
        e=Path(td)/'fresh_exchange.py'
        d=Path(td)/'diagnostic1561.py'
        d.write_bytes(diag)
        if bridge is not None:
            e.write_bytes(checked(exchange,'35fa7a7d553d0a864b5828eb696678a2951a2d865b46d4956eeacd3c51de2dee','observer-exchange'))
            apply(checked(bridge,'a968ff0b1a4ce06c135cdf3baa9862684bfa83dd2e4de3f1f1413d18f48a5b9e','exchange1577'))
            exchange=e.read_bytes()
        e.write_bytes(checked(exchange,'2e23bc3c19b5467f0c65517bb5c91767c44de6484611e01e04e173d7e12bea5f','strike-exchange'))
        apply(get('receipt1611.patch','87b86cb53770bf3e1b1f15a36c100006366fb3879fceb7146f942efd9207241e'))
        checked(e.read_bytes(),'90660f05c46888911bc7f8d7d984930082eee8a7604e39dbee63fc3e3bd9a80e','receipt-exchange')
        apply(get('setup1620.patch','11c1e103f891f69324c7978bb074a40145ee5b65982fab3f7ab91189e6d18947'))
        out[e.name]=checked(e.read_bytes(),'8f4f3b51f31e487cb3ead9607111fae09eb0d77c890b4f6f7bdeadd98cc127d2','common-exchange')
        out[d.name]=checked(d.read_bytes(),'30f0664248607d592b6154ed0144fd1c7be55470815aaf15cbe278f347cc8a14','common-diagnostic')
    for body in out.values():
        ast.parse(body)
    return out
