"""Source-only join after U1695. No tester binding, exchange access or receipt generation."""
if __package__:
    from . import compose1695 as c, bind1696 as w
else:
    import compose1695 as c, bind1696 as w


def compose(base, caller, conditional):
    """Pass the U1695 output mapping and the two approved local byte inputs."""
    inc,host=base[c.AUTO],base[c.PLAYER]
    c.require(c.sha(host)=='fd58f494e42ce26acb2fb5b2df49cbacb0e7226e1900fd56723d3c627a469a21','host preimage')
    body=w.compose(inc,caller,conditional)
    old,new=[x.replace(b'\n',b'\r\n') for x in (inc,body)]
    c.require(host.count(old)==1,'include occurrence')
    after=base|{c.AUTO:body,c.PLAYER:host.replace(old,new,1)}
    c.require(c.sha(body)=='4e1bde7fd993593e9a24c3a7286c4effc732dc78f4d298e88d124646bcc85bcb' and
              c.sha(after[c.PLAYER])=='46424dd820cebda2c99e36f5855aec666b8694bc7a074e0b5e048a71bd0d5caa','W2 check1696 result')
    c.require(c.sha(after[c.LOOT])=='05185aef09f374335a272d93eeb88f413200ff2dfe96e1b53337e6015e084055','W9 capture')
    return after,c.delta(base,after),c.delta(after,base)
