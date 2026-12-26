"""Operator-only room rehearsals on an isolated Studio fixture.

The design is data. Every operation comes from the typed scenario runner.
A preview needs no driver or connection. Execution rereads all inputs while
holding the Studio lock and requires a matching target-bound preview.
"""
import contextlib
import os
from pathlib import Path

from . import agent_fixture, backend, decor_catalog, decor_plan, decor_runner
from .fixture_ops.scenario import SCENARIO_CREATE_MAX


def commands(tools):
    p = tools.add_parser("rehearse", help="Review or rehearse a single room inside an isolated Studio fixture")
    p.add_argument("path", type=Path, help="Exported single-room design JSON")
    p.add_argument("--catalog", type=Path, required=True, help="Operator-reviewed set of inert templates (TSV)")
    p.add_argument("--bounds", type=Path, required=True, help="Measured rigid appearance bounds (TSV)")
    p.add_argument("--profile", default="35", help="Exact measurement profile")
    for name in ("building", "cell", "role", "scenario"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--environment", type=Path, help="Isolated WhiteNGold environment JSON, required for a bound review")
    p.add_argument("--apply", metavar="REVIEW_SHA256", help="Place, inspect and remove using a matching bound review")
    p.add_argument("--receipt", type=Path, help="New private result file, required for --apply")


def _format(number):
    text = f"{number:.6f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def _ordered(items):
    """A stable topological order keeps a surface ahead of its display."""
    remaining = {p["key"]: p for p in items}
    ready = {None}
    while remaining:
        snapshot = len(remaining)
        for key, piece in list(remaining.items()):
            if piece.get("support") in ready:
                ready.add(key)
                del remaining[key]
                yield piece
        if len(remaining) == snapshot:
            raise ValueError("Resolve missing supports or cycles before rehearsal.")


def _resolve(room, catalog, bounds, profile):
    if room["revision"] or "survey" in room:
        raise ValueError("A surveyed room is for comparison. Use a separate, empty fixture design.")
    if not 1 <= len(room["items"]) <= SCENARIO_CREATE_MAX:
        raise ValueError(f"Rehearse between 1 and {SCENARIO_CREATE_MAX} pieces.")
    findings = decor_plan.check(room)
    if findings:
        raise ValueError("Resolve room checks before rehearsal. " + findings[0]["message"])
    needed = {piece["template"] for piece in room["items"]}
    approved = {}
    for row in decor_catalog.load_catalog(catalog, bounds, profile):
        template = row["template"]
        if template not in needed:
            continue
        if template in approved:
            raise ValueError("Ambiguous catalog entry for " + template)
        approved[template] = row

    def checked(item):
        row = approved.get(item["template"])
        if (not row or not item["template"] or "original" in item or item["fixed"]
                or item.get("variant") or item.get("approximate") or item.get("editorCopy")):
            raise ValueError("Use an approved, unmodified catalog item for " + item["key"])
        if (not row["model"] or row["key"] or row["mode"] != "rigid" or not row["box"]
                or row["model"] != item.get("model") or row["box"] != item["box"]
                or row["profile"] != item.get("profile", profile)):
            raise ValueError("Exact profile, model and measured rigid bounds required for " + item["key"])
        # Eligibility never comes from the design itself. A creator script,
        # unresolved variant, manual review or scale caveat needs its own path.
        for flags in (row["flags"], item.get("flags", "")):
            if flags.strip():
                raise ValueError("Use an unflagged, inert template for " + item["key"])
        return [row["template"], *(_format(v) for v in item["pose"])]

    ordered = list(_ordered(room["items"]))
    placements = [checked(item) for item in ordered]
    return [p["key"] for p in ordered], placements


def review(room, *, role, building, cell, scenario, catalog, bounds, profile, env=None):
    """Produce reviewable, exact literals without opening a server connection."""
    decor_plan.validate(room)
    if not isinstance(profile, str) or not profile.isprintable() or profile != profile.strip() or not profile:
        raise ValueError("Choose an exact measurement profile.")
    if env is not None:
        backend.validate_environment(env)
        if env.get("profile", "whitengold") != "whitengold":
            raise ValueError("This rehearsal needs a WhiteNGold fixture with the scenario tools installed.")
        if role not in env["bindings"]:
            raise ValueError("Bind the selected role to a dedicated owner in the isolated environment.")
    keys, placements = _resolve(room, catalog, bounds, profile)
    request = {"role": role, "building": building, "cell": cell, "scenario": scenario, "placements": placements}
    decor_runner.validate_request(**request)
    payload = {"format": "room-rehearsal-1", "request": request, "keys": keys, "profile": profile,
               "room_sha256": decor_plan.digest(room), "environment_sha256": decor_plan.digest(env) if env else None}
    return {**payload, "review_sha256": decor_plan.digest(payload)}


def _load(args):
    rooms = decor_plan.rooms(decor_plan.read_data(args.path))
    if len(rooms) != 1:
        raise ValueError("Export one standalone room first.")
    env = backend.environment(args.environment) if args.environment is not None else None
    return review(rooms[0], role=args.role, building=args.building, cell=args.cell, scenario=args.scenario,
                  catalog=args.catalog, bounds=args.bounds, profile=args.profile, env=env), env


def _exercise(request, env):
    bindings = env["bindings"]
    actor = bindings[request["role"]]
    # run_live prints raw registry fields for the standard test log. Here only
    # the bounded scenario report belongs in Studio output and the receipt.
    with open(os.devnull, "w", encoding="utf-8") as sink:
        def call(options):
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                artifact = agent_fixture.run_live(options, env, actor, bindings, accept=("ok", "partial"))
            return artifact["reply"]

        return decor_runner.rehearse(call, **request)


def _save(stream, data):
    stream.write(decor_plan.canonical(data) + b"\n")
    stream.flush()
    os.fsync(stream.fileno())


def run(args, emit):
    if args.apply is None:
        if args.receipt is not None:
            raise ValueError("Receipts are only written when applying a bound review.")
        payload, env = _load(args)
        emit({"scope": "review-only", "bound": env is not None, **payload})
        return 0
    if args.environment is None or args.receipt is None:
        raise ValueError("Applying a review requires --environment and a new --receipt file.")
    if os.name == "nt":
        raise ValueError("Apply on Linux or WSL using the isolated Studio workspace.")
    with backend.studio_lock(args.workspace):
        payload, env = _load(args)
        if payload["review_sha256"] != args.apply:
            raise ValueError("Review mismatch. Preview this room in the selected environment again.")
        if any(Path(env["folder"]).joinpath("fixture/teststudio").glob("*.control")):
            raise ValueError("Stop the active fixture recording before rehearsing a room.")
        # Reserve the receipt before the first call. If interrupted, a lone
        # first line records an unfinished attempt, never a successful cleanup.
        with open(args.receipt, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as stream:
            header = {"scope": "studio-fixture", "review_sha256": args.apply, "scenario": args.scenario,
                      "room_sha256": payload["room_sha256"], "requested": len(payload["keys"])}
            _save(stream, {**header, "event": "started"})
            try:
                result = _exercise(payload["request"], env)
            except (Exception, KeyboardInterrupt):  # noqa: BLE001 - record any incomplete rehearsal
                _save(stream, {**header, "event": "interrupted", "ok": False, "restored": False})
                raise RuntimeError("Interrupted. Inspect the dedicated fixture and receipt before retrying.") from None
            report = {**header, **result, "event": "result"}
            _save(stream, report)
    emit(report)
    return 0 if report["ok"] else 1
