"""In-memory projection for the Nashal and disabled Wayfar host. No admission changes."""
import inspect
import hashlib
import json
import re
import textwrap

ORIGIN = tuple('dearic-origin-' + k for k in 'world parent radius mobile unbound other solid'.split())


def callback1439(files):
    """Embedded in channel1176, after private stable-file checks. Strip internal rows."""
    def need(ok):
        if not ok:
            raise ValueError("Unverified Wayfar callback")

    def sha(text):
        return hashlib.sha256(text.encode("ascii")).hexdigest()

    def unique(pairs):
        need(len(dict(pairs)) == len(pairs))
        return dict(pairs)

    permit = files["request.permit"]
    p = permit.split("|")
    need(len(p) == 12 and p[:3] == ["A766", "W2", "wayfar1163"])
    proof = files["creation.proof"]
    need(files["setup.used"] == permit and sha(proof) == p[11] and proof.split("|")[:11] == p[:11])
    data = json.loads(files["setup.json"], object_pairs_hook=unique)
    at = data["observed_ms"]
    need(type(at) is int and int(p[9]) <= at < int(p[10]))
    need((data["recipe"], data["actor"], data["attempt"], data["generation"], data["nonce"],
          data["request_sha"]) == (p[2], p[3], p[4], p[5], p[7], sha(permit)))
    ready = data["status"] == "ready"
    need(ready or data["status"] == "hold")
    core = {k: files[k] for k in ("request.permit", "creation.proof", "setup.used", "setup.json")}
    parts = ("wayfar.out", "wayfar.used", "wayfar.in")
    count = len(files) - len(core)
    need(set(files) - set(core) == set(parts[:count]) and (not ready or count == 3))
    for k in parts[:count]:
        need(re.fullmatch("[a-z0-9|-]{1,256}", files[k]))
    if count:
        out = files["wayfar.out"]
        request, planet, sent = out.split("|")
        need(request == sha(permit) and re.fullmatch("[1-9][0-9]{0,18}", planet)
             and 1 < int(planet) < 2**63 and planet != p[3])
        need(re.fullmatch("[1-9][0-9]{12}", sent) and int(p[9]) <= int(sent) <= at)
        pin = sha(out)
        if count >= 2:
            need(files["wayfar.used"] == pin)
        if count == 3:
            fields = files["wayfar.in"].split("|")
            need(fields[0] == pin)
            if len(fields) == 2:
                need(not ready and re.fullmatch("wayfar-[a-z-]{1,32}", fields[1]))
            else:
                _, marker, sample, member, year, active, pending = fields
                need(re.fullmatch("-?[1-9][0-9]{0,18}", marker) and marker not in (p[3], planet)
                     and -2**63 <= int(marker) < 2**63 and abs(int(marker)) > 1)
                need(re.fullmatch("[1-9][0-9]{12}", sample) and int(sent) <= int(sample) <= at
                     and int(sample) - int(sent) <= 5000)
                need(member in ("true", "false") and year == "null" and active == "false"
                     and re.fullmatch("-1|0|[1-9][0-9]{0,2}", pending) and int(pending) <= 730)
                if ready:
                    need(at - int(sent) <= 5000 and data["controller"] == marker
                         and data["member"] is (member == "true") and data["sample_ms"] == int(sample)
                         and data["selector"] is None and data["active"] is False
                         and data["pending_seconds"] == int(pending))
    return core


def project(sources):
    """Map original module filenames to text and return modified copies only."""
    result = {}

    def edit(name, before, after):
        content = result.get(name, sources[name])
        if content.count(before) != 1 or after in content:
            raise ValueError("Unexpected or already patched host: " + name)
        result[name] = content.replace(before, after)

    edit("dearic1335.py", "class Exchange(x.Exchange):",
         "PUBLIC.update(" + repr(ORIGIN) + ")\n\nclass Exchange(x.Exchange):")
    edit("wayfar1403.py", "planet distinct year state drift'.split()",
         "planet distinct year state drift planet-id send request expired config disabled "
         "binding return actor origin pin format record unknown'.split()")
    # Only the callback marker can be a signed static object ID. Actors remain positive.
    edit("receipts1398.py", "and ident(r['controller'])",
         "and type(r['controller']) is str\n"
         "         and re.fullmatch('-?[1-9][0-9]{0,18}', r['controller'])\n"
         "         and -2**63<=int(r['controller'])<2**63 and abs(int(r['controller']))>1")
    edit("exchange1176.py", '    names = set(os.listdir(inner))',
         '    wayfar = permit.split("|")[1:3] == ["W2", "wayfar1163"]\n'
         '    if wayfar:\n'
         '        allowed.update(("wayfar.out", "wayfar.used", "wayfar.in"))\n'
         '    names = set(os.listdir(inner))')
    # The restricted worker embeds only the body of channel1176 and its own imports.
    edit("exchange1176.py", '    return [stamp, json.dumps({k: v for k, (v, _) in rows.items()}), True]',
         '    files = {k: v for k, (v, _) in rows.items()}\n'
         '    if wayfar:\n' + textwrap.indent(inspect.getsource(callback1439), "        ") +
         '        files = callback1439(files)\n'
         '    return [stamp, json.dumps(files), True]')
    for name, content in result.items():
        compile(content, name, "exec")
    return result
