"""Check guild and city waypoint command routing in a trusted dsrc checkout.

    python -m swg_test_studio.waypoint_commands --dsrc-checkout /path/to/dsrc

Requires a JDK with javac and java on PATH. This compiles and runs selected
Java declarations from the checkout with your privileges. Review both the
checkout and the toolchain before use. The unit suite uses synthetic fixtures.

The check follows the shared source table through server player hooks to
the guild and city master handlers. Game APIs, delivery and storage use test
doubles. Verify the mounted command table, client UI and live server separately.
"""

import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile


SHARED = Path("sku.0/sys.shared/compiled/game/datatables/command")
SERVER = Path("sku.0/sys.server/compiled/game")
REGISTRATION = "datatables/command/command_table.iff"
CONSTRAINTS = {
    "defaultPriority": "immediate", "visible": "2", "targetType": "none",
    "callOnTarget": "0", "disabled": "0", "godLevel": "0", "characterAbility": "",
    "toolbarOnly": "0", "fromServerOnly": "0", "cppHook": "", "addToCombatQueue": "0",
}
ROUTES = {"guildWaypoints": "cmdGuildWaypoint", "cityWaypoints": "cmdCityWaypoint"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    if not path.is_file() or path.resolve() != path.absolute():
        raise ValueError(f"Expected a regular file at {path}")
    return path.read_text(encoding="latin-1")


def command_hooks(directory, table=None):
    shared = read(directory / "command_tables_shared.tab").splitlines()
    require(shared[:2] == ["tableFilename", "s"] and shared[2:].count(REGISTRATION) == 1,
            "Expected one shared command_table.iff registration")
    lines = read(table or directory / "command_table.tab").splitlines()
    require(len(lines) >= 2, "Missing command table header")
    columns, types = (line.split("\t") for line in lines[:2])
    require(len(columns) == len(types) == len(set(columns)), "Invalid command table header")
    missing = {"commandName", "scriptHook", *CONSTRAINTS} - set(columns)
    require(not missing, "Missing command columns: " + ", ".join(sorted(missing)))

    # Short rows inherit defaults, including toolbarOnly and fromServerOnly.
    defaults = {}
    for key, kind in zip(columns, types):
        match = re.search(r"\[([^]]*)\]$", kind)
        defaults[key] = match.group(1) if match else ""

    index = columns.index("commandName")
    rows = [line.split("\t") for line in lines[2:]]
    hooks = []
    for name, hook in ROUTES.items():
        matches = [row for row in rows if len(row) > index and row[index].lower() == name.lower()]
        require(len(matches) == 1, f"{name}: expected one registration, got {len(matches)}")
        require(len(matches[0]) <= len(columns), f"{name}: extra command columns")
        row = dict(zip(columns, matches[0]))
        for key, expected in {**CONSTRAINTS, "commandName": name, "scriptHook": hook}.items():
            value = row.get(key) or defaults[key]
            require(value == expected, f"{name}: expected {key}={expected!r}, got {value!r}")
        hooks.append(row["scriptHook"])
    return hooks


def check_scripts(objects):
    for template, script in (
        ("creature/player/base/base_player.tpf", "player.player_utility"),
        ("guild/guild.tpf", "guild.master_guild_object"),
        ("city/city.tpf", "guild.master_city_object"),
    ):
        text = re.sub(r"//[^\n]*", "", read(objects / template))
        lists = re.findall(r"(?m)^\s*scripts\s*=\s*\+?\s*\[([^]]*)\]", text)
        require(sum(group.count('"' + script + '"') for group in lists) == 1,
                f"{template}: expected one attachment of {script}")


def members(path, *, methods=(), fields=()):
    # Extract verbatim declarations, stopping at the closing brace in the
    # method's indentation column. Fail closed on missing or ambiguous code.
    text = read(path)
    result = []
    for name in (*methods, *fields):
        if name in methods:
            pattern = (r"^([ \t]+)(?:public|private) (?:static )?\w+ " + name +
                       r"\([^\n]*\)[^\n]*\n\1\{\n(?s:.*?)^\1\}")
        else:
            pattern = r"^[ \t]*(?:public|private) static final \w+ " + name + r"\s*=[^;\n]+;"
        matches = list(re.finditer(pattern, text, re.MULTILINE))
        require(len(matches) == 1, f"{path}: expected one declaration of {name}")
        result.append(matches[0].group())
    return "\n".join(result)


def fixture(scripts):
    library = scripts / "library"
    parts = {
        "PLAYER": members(scripts / "player/player_utility.java",
                          methods=("cmdGuildWaypoint", "cmdCityWaypoint")),
        "REGISTRY": members(library / "waypoint_registry.java",
                            methods=("registryId", "master", "member", "admin", "open"),
                            fields=("LIST", "ADD")),
        "RULES": members(library / "waypoint_registry_rules.java",
                         methods=("canAdministerGuild", "canAdministerCity")),
        "PERMISSIONS": members(library / "guild.java",
                               fields=("GUILD_PERMISSION_MEMBER", "GUILD_PERMISSION_WAR")),
        "GUILD": members(scripts / "guild/master_guild_object.java",
                         methods=("requestWaypointRegistry",)),
        "CITY": members(scripts / "guild/master_city_object.java",
                        methods=("requestWaypointRegistry",)),
    }
    source = Path(__file__).with_name("WaypointCommandTest.java.inc").read_text(encoding="utf-8")
    for label, code in parts.items():
        marker = "// @" + label + "@"
        require(source.count(marker) == 1, f"expected one {marker} marker")
        source = source.replace(marker, code)
    return source


def run(checkout, table=None):
    root = checkout.resolve()
    hooks = command_hooks(root / SHARED, table)
    check_scripts(root / SERVER / "object")
    with tempfile.TemporaryDirectory(prefix="studio-waypoints-") as directory:
        source = Path(directory) / "WaypointCommandTest.java"
        source.write_text(fixture(root / SERVER / "script"), encoding="utf-8")
        subprocess.run(["javac", "-proc:none", "-encoding", "UTF-8", "-cp", ".", source.name],
                       cwd=directory, check=True, timeout=60)
        result = subprocess.run(["java", "-cp", ".", "WaypointCommandTest", *hooks],
                                cwd=directory, timeout=15)
        require(result.returncode in (0, 1), "Java runtime terminated unexpectedly")
        return result.returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dsrc-checkout", type=Path, required=True, help="Trusted dsrc checkout")
    parser.add_argument("--table", type=Path, help="Alternate command_table.tab for comparisons")
    args = parser.parse_args(argv)
    try:
        return run(args.dsrc_checkout, args.table)
    except ValueError as error:
        print(error, file=sys.stderr)
    except subprocess.CalledProcessError:
        print("Waypoint harness compilation failed", file=sys.stderr)
    except subprocess.TimeoutExpired:
        print("Waypoint check timed out", file=sys.stderr)
    except OSError as error:
        print(f"Cannot run waypoint check ({error.strerror})", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
