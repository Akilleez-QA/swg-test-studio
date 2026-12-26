"""Offline room commands shared by the desktop package and the Studio server fork."""
from pathlib import Path

from . import decor_plan as plan


def _inputs(command):
    command.add_argument("path", type=Path, help="Room, book or editor scene JSON")
    command.add_argument("--proposal", type=Path, help="Matching editor proposal (requires original scene)")


def _catalog(command, *, optional=False):
    command.add_argument("--catalog", type=Path, required=not optional, help="Local item or kit TSV")
    command.add_argument("--bounds", type=Path, help="Optional local appearance measurements TSV")
    command.add_argument("--profile", default="35", help="Exact measurement profile, default 35")
    command.add_argument("--aliases", type=Path, help="Optional variant keys TSV")


def _out(command):
    command.add_argument("--out", type=Path, required=True, help="New JSON file")


def commands(root):
    child = root.add_parser("decorate", help="Design and review local rooms")
    tools = child.add_subparsers(dest="tool", required=True)
    from . import decor_rehearsal
    decor_rehearsal.commands(tools)
    gui = tools.add_parser("gui", help="Open the decoration workbench")
    gui.add_argument("path", type=Path, nargs="?")
    _catalog(gui, optional=True)
    example = tools.add_parser("example", help="Write an editable blockout workshop")
    _out(example)
    new = tools.add_parser("new", help="Start a rectangular room in metres")
    new.add_argument("--title", default="New room")
    new.add_argument("--width", type=float, default=10)
    new.add_argument("--depth", type=float, default=8)
    new.add_argument("--floor", type=float, default=0)
    _out(new)
    find = tools.add_parser("search", help="Find templates and named variants")
    find.add_argument("query", nargs="?", default="")
    _catalog(find)
    find.add_argument("--family", default="")
    find.add_argument("--limit", type=int, default=20)
    review = tools.add_parser("review", help="Check all rooms, exit 1 on geometric errors")
    _inputs(review)
    review.add_argument("--out", type=Path, help="Optional full review JSON")
    materials = tools.add_parser("materials", help="Count new pieces or save an importable kit TSV")
    _inputs(materials)
    materials.add_argument("--kit", type=Path, help="New kit TSV. All new pieces need a template.")
    materials.add_argument("--out", type=Path, help="New JSON parts list instead of console output")
    export = tools.add_parser("export", help="Save a matching room or all rooms")
    _inputs(export)
    export.add_argument("--room", help="Exact building/room key")
    _out(export)
    batch = tools.add_parser("batch", help="Fit complete designs to a book of local rooms")
    _inputs(batch)
    batch.add_argument("--designs", type=Path, required=True, help="Room or book of reusable parts")
    mode = batch.add_mutually_exclusive_group()
    mode.add_argument("--per-room", action="store_true", help="Try one assembly in every room instead of every site")
    mode.add_argument("--layout", type=Path, help="Exact assignments or a previously resolved layout")
    output = batch.add_mutually_exclusive_group()
    output.add_argument("--out", type=Path, help="Save a new design book. Without an output this is a preview.")
    output.add_argument("--save-layout", type=Path, help="Save only the resolved placements and input fingerprints")
    add = tools.add_parser("add", help="Bring a saved design or assembly into a room")
    add.add_argument("path", type=Path, help="Destination room JSON")
    add.add_argument("source", type=Path, help="Source room or book JSON")
    add.add_argument("--room", help="Source building/room key (required for a book)")
    add.add_argument("--group", help="Exact assembly name, otherwise copy the whole design")
    add.add_argument("--x", type=float, default=0, help="Centre X in metres")
    add.add_argument("--z", type=float, default=0, help="Centre Z in metres")
    add.add_argument("--turn", type=float, default=0, help="Clockwise degrees")
    _out(add)
    array = tools.add_parser("repeat", help="Duplicate a piece or assembly in a single-room design")
    array.add_argument("path", type=Path)
    array.add_argument("key")
    array.add_argument("--group", action="store_true")
    array.add_argument("--count", type=int, default=1, help="Number of additional copies")
    for flag, default in (("dx", 1.), ("dz", 1.), ("turn", 0.)):
        array.add_argument("--" + flag, type=float, default=default)
    stage = tools.add_parser("lineup", help="Stage a local kit in a single room")
    stage.add_argument("path", type=Path)
    _catalog(stage)
    stage.add_argument("--x", type=float, default=0)
    stage.add_argument("--z", type=float, default=0)
    stage.add_argument("--gap", type=float, default=.1)
    for op in (stage, array):
        op.add_argument("--columns", type=int, default=4)
        _out(op)


def _load(args):
    extra = getattr(args, "proposal", None)
    proposal = plan.read_data(extra) if extra else None
    if extra and not isinstance(proposal, dict):
        raise ValueError("Expected an editor proposal object.")
    return plan.rooms(plan.read_data(args.path), proposal)


def _rows(args):
    from .decor_catalog import load_catalog
    return load_catalog(args.catalog, args.bounds, args.profile, aliases=args.aliases)


def run(args, emit):
    if args.tool == "rehearse":
        from . import decor_rehearsal
        return decor_rehearsal.run(args, emit)
    if args.tool == "gui":
        from .decor_view import launch
        from functools import partial
        from .decor_dialog import operator
        launch(args.path, args.catalog, args.bounds, args.profile, args.aliases,
               server=partial(operator, workspace=args.workspace))
        return 0
    if args.tool == "search":
        from .decor_catalog import search
        if not 1 <= args.limit <= 500:
            raise ValueError("Choose a limit from 1 to 500.")
        rows = search(_rows(args), args.query, family=args.family, limit=None)
        emit({"matches": len(rows), "items": [{k: v for k, v in row.items() if not k.startswith("_")}
                                             for row in rows[:args.limit]]})
        return 0
    if args.tool == "example":
        from .decor_examples import example
        plans = [example()]
    elif args.tool == "new":
        plans = [plan.blank(args.title, args.width, args.depth, floor=args.floor)]
    else:
        plans = _load(args)
    if args.tool == "batch":
        from .decor_batch import propose
        designs = plan.rooms(plan.read_data(args.designs))
        layout = plan.read_data(args.layout) if args.layout else None
        if args.layout and layout is None:
            raise ValueError("Expected a layout object.")
        result, report = propose(plans, designs, layout, per_room=args.per_room)
        if report["added"] and (args.out or args.save_layout):
            target = args.out or args.save_layout
            plan.write_data(target, result if args.out else report["layout"])
            report["out"] = str(target)
        emit(report)
        return 0 if report["added"] else 1
    if args.tool == "materials":
        from .decor_materials import materials, write_kit
        if args.out and args.kit:
            raise ValueError("Choose either --kit or --out.")
        if args.kit:
            report = write_kit(args.kit, plans)
            emit({"kit": str(args.kit), "pieces": report["added"], "warnings": report["warnings"]})
        elif args.out:
            report = materials(plans)
            plan.write_data(args.out, report)
            emit({"out": str(args.out), "pieces": report["added"], "unresolved": report["unresolved"]})
        else:
            emit(materials(plans))
        return 0
    if args.tool == "review":
        reports = [plan.report(p) for p in plans]
        result = {"rooms": len(reports), "reports": reports, "scope": "local-design"}
        for field in ("pieces", "added", "moved", "errors", "warnings"):
            result[field] = sum(r[field] for r in reports)
        if args.out:
            plan.write_data(args.out, result)
            del result["reports"]
            result["out"] = str(args.out)
        emit(result)
        return 1 if result["errors"] else 0
    if args.tool == "export" and args.room is not None:
        plans = [p for p in plans if f"{p['site']}/{p['room']}" == args.room]
        if not plans:
            raise ValueError("Unknown building/room. Run review to see all exact keys.")
    if args.tool in ("repeat", "lineup", "add"):
        from .decor_brush import arrange, stamp
        if len(plans) != 1:
            raise ValueError("Export a single room first.")
        if args.tool == "add":
            from .decor_transfer import transfer
            sources = plan.rooms(plan.read_data(args.source))
            if args.room is not None:
                sources = [s for s in sources if f"{s['site']}/{s['room']}" == args.room]
            if len(sources) != 1:
                raise ValueError("Choose one source with --room building/room. Run review to list keys.")
            transfer(plans[0], sources[0], x=args.x, z=args.z, turn=args.turn, group=args.group)
        elif args.tool == "repeat":
            stamp(plans[0], args.key, group=args.group, count=args.count, columns=args.columns,
                  dx=args.dx, dz=args.dz, turn=args.turn)
        else:
            arrange(plans[0], _rows(args), x=args.x, z=args.z, columns=args.columns, gap=args.gap)
    reviews = [plan.report(p) for p in plans]
    document = plan.Draft(plans).document()
    plan.write_data(args.out, document)
    emit({"out": str(args.out), "rooms": len(plans), "pieces": sum(r["pieces"] for r in reviews),
          "errors": sum(r["errors"] for r in reviews), "warnings": sum(r["warnings"] for r in reviews),
          "canonical_sha256": plan.digest(document)})
    return 0
