"""Provision ordinary dedicated characters in an isolated Stage 5 fixture."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys

from . import backend, parity
from .server_tools import load_tool, source_folder, tool_environment, verified_tool_root


def catalog(root):
    return load_tool("zones/character_options.py").catalog(root)


def requests(args):
    if args.file:
        if any(value is not None for value in (args.level, args.profession, args.species, args.sex)):
            raise ValueError("Use the character settings in the selected run")
        queue = parity.prepare_node(args.file)
        matches = [j for j in queue.jobs if args.run is None or j["id"] == args.run]
        if len(matches) != 1 or not matches[0].get("characters"):
            raise ValueError("Select one run with character settings using --run")
        return matches[0]["characters"]
    if args.run:
        raise ValueError("--run requires a queue")
    return {args.role: dict(level=args.level, profession=args.profession,
                            species=args.species, sex=args.sex or "male")}


def resolve(options, bindings, roles):
    resolver = load_tool("zones/character_options.py")
    result = {}
    for role, spec in roles.items():
        slot = bindings.get(role)
        if not slot or not re.fullmatch("[a-z]{3,16}", slot) or slot in result:
            raise ValueError("Bind each role to a distinct unused lowercase fixture registry")
        if not all(spec.get(k) is not None for k in ("level", "profession", "species")):
            raise ValueError("Creation requires level, profession and species for every role")
        sex = spec.get("sex", "male")
        settings = resolver.resolve(options, spec["level"], spec["profession"], spec["species"], sex)
        result[slot] = (role, settings, [str(spec["level"]), spec["profession"], spec["species"], sex])
    return result


def provision(env, workspace, roles, emit):
    if os.getenv("SWG_PULL_BOARD") or sys.platform != "linux":
        raise ValueError("Use an independent Linux/WSL Stage 5 fixture for character creation")
    env = backend.validate_environment(env)
    source = source_folder(env["server_checkout"])
    selected = resolve(catalog(source), env["bindings"], roles)
    folder = Path(env["folder"])
    base = folder / "protocol-driver"
    command = [sys.executable, str(verified_tool_root() / "zones/protocol_driver.py"),
               "--folder", str(folder), "--binary", env["binary"]]
    with backend.studio_lock(workspace):
        if any((folder / "fixture/teststudio").glob("*.control")):
            raise ValueError("Stop the active recording first")
        if (base.is_symlink() or any(os.path.lexists(base / (slot+".json")) for slot in selected)
                or len(list(base.glob("*.json"))) + len(selected) > 8):
            raise ValueError("Not enough unused fixture registries for every requested character")
        for slot, (role, settings, fields) in selected.items():
            registry = base / (slot + ".json")
            for phase in ("create", "verify"):
                argv = command + ["--bot", slot, "--character-options", *fields]
                if phase == "create":
                    argv.append("--create")
                else:
                    argv.extend(["--verify-registry", receipt])
                emit(dict(event="character_"+phase, role=role))
                result = subprocess.run(argv, env=tool_environment(source), stdin=subprocess.DEVNULL,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                if result.returncode:
                    reason = next((msg for msg in (
                        "Missing character fixture helper",
                        "Running character fixture differs from the staged helper",
                        "Rebuild the isolated character fixture console",
                        "Dedicated character setup refused or species/profession differs",
                        "Requested character level did not settle",
                        "Retained station identity changed",
                        "Character registry changed before readback",
                        "No matching fresh creation receipt",
                    ) if msg in result.stdout), "Check the fixture driver build and private driver result")
                    raise ValueError(f"Character {phase} failed for {role}. {reason}. Preserve the registry.")
                if phase == "create":
                    receipt = hashlib.sha256(registry.read_bytes()).hexdigest()
            emit(dict(event="character_saved", role=role, registry=slot, level=settings["level"],
                      body=settings["body"], roadmap=settings["roadmap"]))
