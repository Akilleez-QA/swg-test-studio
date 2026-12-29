"""Recreate Studio's reviewed character inventory from local SWG-Source trees.

Use original bytes, including the source repository's line endings. No Git,
network, launcher, credentials, or third-party packages are needed.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

REVISIONS = {
    "dsrc": "90300187380851ebe15a7e3cbd8e3dbefdb67d44",
    "src": "d0cd99e0bc4aa20a61247ac2db37caf164557557",
}
# Pins the complete output, including source paths, revisions and content digests.
DIGEST = "ad40a77db31f2ccc497a4add89eb5a920f994b0fad36a19e915d7d2b9c24e47e"
SERVER = "sku.0/sys.server/compiled/game/"
SHARED = "sku.0/sys.shared/compiled/game/"
PLAYER = "object/creature/player/"
NATIVE = "game/shared/library/swgSharedUtility/src/shared/SpeciesRestrictions.cpp"
RESTRICTIONS = SHARED + "datatables/creation/species_account_features_restrictions.tab"
RACIAL = SHARED + "datatables/creation/racial_mods.tab"
FAMILIES = {
    "npc": "creature/npc/base/shared_base_npc",
    "droid": "creature/npc/base/shared_base_droid",
    "probe": "creature/npc/droid/shared_imperial_probot_base",
    "vendor": "creature/npc/droid/shared_robo_bartender_base",
    "humanoid": "mobile/skeleton/shared_humanoid",
    "hoverAI": "mobile/shared_snowspeeder_ai",
    "fighter": "ship/base/shared_ship_fighter_base",
    "capital": "ship/base/shared_ship_capital_base",
    "transport": "ship/base/shared_ship_transport_base",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def field(text, name):
    matches = re.findall(r'^\s*' + name + r'\s*=\s*"?([A-Za-z0-9_./]+)', text, re.M)
    require(len(matches) == 1, "missing or repeated " + name)
    return matches[0]


def table(text):
    lines = text.splitlines()
    require(len(lines) > 2, "incomplete source table")
    return csv.DictReader([lines[0], *lines[2:]], delimiter="\t")


def generate(dsrc, src):
    pins = {}
    roots = {"src": Path(src).resolve(), "dsrc": Path(dsrc).resolve()}

    def read(name, repo="dsrc"):
        root = roots[repo]
        path = (root / name).resolve()
        require(root in path.parents and path.is_file(), "missing source " + name)
        data = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        pin = dict(repo=repo, blob=blob)
        if name != NATIVE:
            pin["sha256"] = hashlib.sha256(data).hexdigest()
        else:
            require(blob == "57cdf8ba761b33c66c2e9ff024e0e1f00c6330ac", "native restriction source mismatch")
        pins[name] = pin
        return data.decode("latin1")

    def tpf(base, name):
        return read(base + name.removesuffix(".iff") + ".tpf")

    restrictions = {r["objectTemplate"]: int(r["requiredGameFeatures"])
                    for r in table(read(RESTRICTIONS))}
    code = read(SERVER + "script/base_class.java")

    def number(tag):
        match = re.search(r"\b" + tag + r"\s*=\s*(\d+)\s*;", code)
        require(match, "missing script constant " + tag)
        return int(match[1])

    for base, path, key, expected in (
        (SERVER, PLAYER + "base/base_player", "canCreateAvatar", "true"),
        (SERVER, "object/creature/base/base_creature", "canCreateAvatar", "false"),
        (SHARED, PLAYER + "base/shared_base_player", "gameObjectType", "GOT_creature_character"),
        (SHARED, "object/creature/base/shared_base_creature", "race", "RA_none"),
    ):
        require(field(tpf(base, path), key) == expected, "base mismatch " + path)

    players = {}
    for line in table(read(RACIAL)):
        for sex in ("female", "male"):
            stem = line[sex + "_template"]
            require(re.fullmatch("[a-z]+_" + sex, stem), "invalid species or sex")
            species = stem.split("_")[0]
            name = PLAYER + stem + ".iff"
            actor = tpf(SERVER, name)
            parent = PLAYER + species + ".iff"
            require("@base " + parent in actor and
                    "@base " + PLAYER + "base/base_player.iff" in tpf(SERVER, parent), name)
            shared = field(actor, "sharedTemplate")
            require(shared == PLAYER + "shared_" + stem + ".iff", name)
            row = tpf(SHARED, shared)
            require("@base " + PLAYER + "base/shared_base_player.iff" in row, shared)
            ge, sp = field(row, "gender"), field(row, "species")
            require(ge == "GE_" + sex and sp == "SP_" + (
                "monCalamari" if species == "moncal" else species), shared)
            symbol = "MON_CALAMARI" if species == "moncal" else species.upper()
            require(name not in players, "duplicate player")
            players[name] = dict(
                template=name, sharedTemplate=shared, species=species, sex=sex,
                speciesEnum=sp, genderEnum=ge, speciesCode=number("SPECIES_" + symbol),
                genderCode=number("GENDER_" + sex.upper()), raceCode=number("RACE_NONE"),
                requiredGameFeatures=restrictions.get(name, 0))
    expected = {name: 16 for name, row in players.items() if row["species"] in ("ithorian", "sullustan")}
    require(restrictions == expected and len(expected) == 4, "species mask mismatch")
    require(len(players) == len({(p["speciesCode"], p["genderCode"])
                                 for p in players.values()}) == 20, "player coverage")
    concrete = {PLAYER + p.stem + ".iff" for p in (roots["dsrc"] / SERVER / PLAYER).glob("*.tpf")
                if p.stem.endswith(("_male", "_female"))}
    require(concrete == set(players), "concrete player templates differ")

    targets = {}
    for key, stem in FAMILIES.items():
        path = "object/" + stem + ".iff"
        targets[key] = dict(sharedTemplate=path, gameObjectType=field(tpf(SHARED, path), "gameObjectType"),
                            creation=False)
    mobs = table(read(SERVER + "datatables/mob/creatures.tab"))
    dew = next((x for x in mobs if x["creatureName"] == "dewback"), None)
    require(dew, "missing dewback")
    targets["creature"] = dict(creatureName=dew["creatureName"], baseLevel=int(dew["BaseLevel"]),
                               templateField=dew["template"], creation=False)
    read("engine/server/library/serverGame/src/shared/core/GameServer.cpp", "src")
    read(NATIVE, "src")
    result = dict(players=players, nonPlayers=targets, revisions=REVISIONS, sources=pins)
    data = (json.dumps(result, indent=2) + "\n").encode("utf-8")
    require(hashlib.sha256(data).hexdigest() == DIGEST, "source mismatch with reviewed inventory")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dsrc", "src", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        data = generate(args.dsrc, args.src)
        with args.output.open("xb") as stream:
            stream.write(data)
    except (ValueError, KeyError, TypeError, OSError, csv.Error) as err:
        sys.exit("character inventory rejected: " + str(err))
    print(DIGEST)


if __name__ == "__main__":
    main()
