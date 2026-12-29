"""Stage an inert worker for the trusted release builder. No admission or signing."""
import re
from pathlib import Path


def stage(directory, *, generation, build):
    if (generation == build or not all(type(x) is str and re.fullmatch("[0-9a-f]{64}", x)
                                       and int(x, 16) for x in (generation, build))):
        raise ValueError("pair-release-binding")
    source = Path(__file__).resolve().parent
    root = Path(directory)
    root.mkdir(mode=0o700)
    for name in ("link1663", "worker1663", "startup1656", "roots1650", "port1640", "host1627", "bind1628", "lifetime1622", "container1619", "resolver1627",
                 "pair1574", "setup1594", "host1504", "buses1574", "joint1590", "ordinary1617",
                 "lifecycle1621", "out1615", "prefix1613", "inventory1613", "worker1613", "transcript1198", "receipt1198"):
        module = name + ".mjs"
        if name in ("pair1574", "setup1594", "host1627"):
            text = (source / (module + ".in")).read_text(encoding="utf8")
            for key, binding in (("@GENERATION@", generation), ("@BUILD@", build)):
                if text.count(key) != 1:
                    raise ValueError("pair-source-pin")
                text = text.replace(key, binding)
            data = text.encode("utf8")
        else:
            data = (source / module).read_bytes()
        with (root / module).open("xb") as out:
            out.write(data)

    for module in ('worlds1647.mjs', 'owner1647.mjs', 'input1647.inc'):
        text = (source / (module + '.in')).read_text(encoding='utf8')
        if text.count('@GENERATION@') != 1 or text.count('@BUILD@') != int(module == 'input1647.inc'):
            raise ValueError("pair-startup-source")
        with (root / module).open("xb") as out:
            out.write(text.replace('@GENERATION@', generation).replace('@BUILD@', build).encode())
    with (root / 'entry1647.py').open("xb") as out:
        out.write((source / 'entry1647.py').read_bytes())
    with (root / 'protected1656.py').open("xb") as out:
        out.write((source / 'protected1656.py').read_bytes())

    for module in ('close1717.py', 'pipe1663.py', 'service1663.py', 'check_link1663.mjs', 'check1656.mjs'):
        with (root / module).open("xb") as out:
            out.write((source / module).read_bytes())
