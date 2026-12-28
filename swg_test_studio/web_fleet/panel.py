"""Plan, review and launch web checks from the Studio desktop."""
from dataclasses import dataclass
from pathlib import Path
import re

from ..model import identifier
from ..results import REPORT_LIMIT, ResultSource, open_saved_report
from .evidence import _decode, _directory, _open


@dataclass(frozen=True)
class Review:
    title: str
    summary: str
    columns: tuple
    rows: list
    notes: str
    batch: Path | None = None
    issue: str = ""
    plan_path: Path | None = None
    plan_digest: str = ""


def library_review(studio):
    checked = studio.checked_tests.get(studio.removal_scope(), set())
    suites = [name for key, (_, name) in studio.checkable_rows.items() if key in checked]
    selected = studio.selected_row()
    if not suites and selected:
        suites = [selected["id"]]
    return Review(
        "Library", "Create or inspect a plan, or open a completed web report.",
        ("Studio test", "Library selection"),
        [(name, "Checked" if checked else "Selected") for name in suites],
        "Library choices are shown for reference. The plan declares its own checks and host limits. "
        "Inspecting a plan reserves no resources and starts no clients.\n"
        "For recorded results, choose fleet-summary.json or batch-result.json in the report folder.")


def plan_review(path):
    # Use the CLI's strict declarative schema. Never interpret raw plan fields here.
    from .plan import plan_summary
    plan = plan_summary(path)
    blocked = plan["blocked"]
    label = _KINDS[plan["kind"]][0] if plan.get("kind") else "Web clients"
    notes = [f"Plan  {plan['id']}  ·  Estimated capacity only. No clients started or reserved."]
    notes.extend(f"Blocked · {reason}" for reason in blocked)
    if plan.get("kind"):
        notes.append(_KINDS[plan["kind"]][1])
    notes.append(f"Plan SHA-256  {plan['sha256']}")
    rows = [(host["id"], host["mode"], host["slots"], host["capacity"], host["limiting"])
            for host in plan["hosts"]]
    return Review(
        f"{label}  ·  {'Plan blocked' if blocked else 'Plan preview'}",
        f"{plan['clients']:,} clients   ·   {plan['cohorts']:,} cohorts   ·   "
        f"Up to {plan['parallel_ceiling']:,} at once   ·   {plan['planned_waves']:,} waves   ·   "
        f"{plan['hold_s']:,} s hold",
        ("Host", "Mode", "Slots", "Capacity", "Limited by"), rows, "\n".join(notes),
        plan_path=None if blocked else Path(path), plan_digest=plan["sha256"])


_KINDS = {
    "login": ("Login page", "Login checks cover the login page only."),
    "multi": ("MULTI login", "Login panels take turns rendering in the foreground. "
              "Their overlap measures responsiveness only."),
    "world-input": ("World input", "Sending input alone cannot establish world entry or gameplay success."),
    "world": ("In-game observations", "The server peak counts the same actors seen together twice on one "
              "advancing game clock. Each observation must fall inside an advancing HUD interval. "
              "Cleanup requires a clean browser exit and two offline checks per actor."),
    "coverage": ("View coverage", "Sampled residents were seen on one server before and after the view sequence. "
                 "Advances and returns count distinct actors. The foreground peak counts only overlapping "
                 "intervals of measured progress. This check cannot establish gameplay success."),
    "import": ("Imported observations", "Recorded browser exits cover only the browser process. "
               "Profile and child-process cleanup remain unverified."),
    "simulation": ("Simulation", "Simulated work provides no evidence of game client concurrency."),
    None: ("Unclassified", "The report did not identify its evidence type."),
}


def _document(path):
    try:
        with _open(_directory(path.parent), path.name, REPORT_LIMIT) as stream:
            return _decode(stream.read(REPORT_LIMIT + 1))
    except (OSError, ValueError, RecursionError, OverflowError):
        raise ValueError(f"Choose a valid local {path.name} file.") from None


def _world_report(batch, index, summary):
    """Check the world importer's three projections before showing a verdict."""
    required = {"schema_version", "sha", "total", "valid", "invalid", "peak_clients",
                "peak_world", "cleanup_ok", "passed", "witness_ms"}
    # The first version predates both batch identity fields. Later writers
    # include them together and the common batch validator checks their values.
    if (not required <= summary.keys() or ("id" in summary) != ("cohorts" in summary)
            or not isinstance(summary["sha"], str)
            or not re.fullmatch("[0-9a-f]{64}", summary["sha"])):
        raise ValueError("A world report requires the build SHA-256 and observation summary.")
    total, valid, peak = summary["total"], summary["valid"], summary["peak_world"]
    # Actors can be verified separately without ever being verified together.
    # HUD progress alone cannot establish even a single server observation.
    if (not 1 <= total <= 128 or bool(valid) != bool(peak)
            or valid == total and not summary["cleanup_ok"]):
        raise ValueError("Inconsistent world observation or cleanup counts.")
    windows = summary["witness_ms"]
    if not isinstance(windows, list) or len(windows) != (2 if peak else 0):
        raise ValueError("The server peak does not match the paired observation windows.")
    previous = 0
    for window in windows:
        if (not isinstance(window, list) or len(window) != 2
                or any(type(t) is not int for t in window)
                or not previous < window[0] < window[1] < 2**53):
            raise ValueError("World observations require two separate, ordered time windows.")
        previous = window[1]

    _cohort_cases(batch, index, summary, peak == total, "world_cohort", "world_evidence", "joint_observations")


def _cohort_cases(batch, index, summary, passed, cohort, suite, joint):
    """The panel and Studio's step reader must see the same single attempt and verdict."""
    run = index["runs"][0]
    if (len(index["runs"]) != 1 or run["id"] != cohort or run["suite"] != suite
            or run.get("skipped") or index.get("schema_version") != 1 or index.get("interrupted") is not False
            or summary.get("interrupted") or any(row.get("passed") is not passed for row in (summary, index, run))
            or passed and (run.get("error") or index.get("error") or summary.get("error"))):
        raise ValueError("The batch verdict does not match the cohort observations.")

    # Use the same discovery as the step viewer. A second attempt, a missing
    # result or a separate manifest could otherwise hide the joint check.
    expected = batch.parent.resolve() / cohort / "runs" / "web" / "result.json"
    report = _document(expected)
    manifest = expected.with_name("manifest.json")
    source = open_saved_report(batch).get(cohort)
    if source is None or source.report != expected or manifest.is_symlink() or manifest.exists():
        raise ValueError("The cohort needs one unambiguous Studio result.")
    cases = report.get("cases")
    total = summary["total"]
    if (type(report.get("schema_version")) is not int or report["schema_version"] != 1
            or report.get("operation") != "web" or report.get("suite") != suite
            or report.get("passed") is not passed or passed and report.get("error")
            or not isinstance(cases, list) or len(cases) != total + 1):
        raise ValueError("The cohort result does not match its observation summary.")
    names = [f"actor_{i:03d}" for i in range(1, total + 1)] + [joint]
    for name, case in zip(names, cases):
        if (not isinstance(case, dict) or case.get("id") != name or type(case.get("passed")) is not bool
                or case.get("skipped") or case["passed"] and case.get("error")):
            raise ValueError("Missing or inconsistent actor or group check.")
    if sum(case["passed"] for case in cases[:-1]) != summary["valid"] or cases[-1]["passed"] is not passed:
        raise ValueError("Individual and joint checks disagree with the cohort evidence.")
    return cases


_COVERAGE_GOALS = {
    "selected": ("Selected views", "At least one view must advance, and every selected view must show progress."),
    "round_robin": ("Revisit every view", "Each actor must advance again after another actor advances on its surface."),
    "simultaneous": ("All views drawing together", "All actors need a common interval of foreground progress."),
}


def _coverage_report(batch, index, summary):
    from .coverage import coverage_cases
    expected = coverage_cases(summary)
    cases = _cohort_cases(batch, index, summary, summary["passed"], "coverage_cohort", "view_coverage", "coverage_goal")
    # A swapped sidecar can describe a different goal despite matching every
    # pass/fail flag. Compare the portable logs that Run & Results will show.
    folder = batch.parent.resolve() / "coverage_cohort" / "runs" / "web"
    try:
        for case, check in zip(cases, expected, strict=True):
            if case["passed"] is not check["passed"] or case.get("error", "") != check["error"]:
                raise ValueError
            with _open(folder, case["id"] + ".log", 4096) as stream:
                if stream.read(4097) != check["log"].encode("utf-8"):
                    raise ValueError
    except (OSError, ValueError):
        raise ValueError("The saved coverage checks or logs are missing or disagree with the report.") from None


def _coverage_review(batch, index, summary, rows):
    _coverage_report(batch, index, summary)
    passed = summary["passed"]
    goal, requirement = _COVERAGE_GOALS[summary["goal"]]
    label, explanation = _KINDS["coverage"]
    total = summary["total"]
    problems = []
    if not summary["cleanup_ok"]:
        problems.append("Cleanup unconfirmed.")
    if summary["sampled_residents"] < total:
        problems.append("Incomplete server presence.")
    if summary["goal"] == "simultaneous" and summary["peak_foreground"] < total:
        problems.append("No shared interval of progress for the full group.")
    elif summary["goal"] == "round_robin" and summary["returned_actors"] < total:
        problems.append("Some views lacked a productive return.")
    elif summary["goal"] == "selected" and (not summary["advanced_actors"]
                                          or summary["advanced_actors"] + len(summary["never_selected"]) < total):
        problems.append("Missing progress on selected views.")
    issue = " ".join(problems) or ("" if passed else "The coverage goal failed.")
    cleanup = "confirmed" if summary["cleanup_ok"] else "unconfirmed"
    notes = [issue, requirement, f"Individual checks {summary['valid']}/{total}   ·   Surfaces {summary['surfaces']}",
             explanation]
    if summary["peak_window_ms"]:
        start, end = summary["peak_window_ms"]
        notes.append(f"Peak interval  {start}–{end} ms   ·   Actors  " + ", ".join(map(str, summary["peak_actors"])))
    for field, name in (("never_selected", "Never selected"), ("never_advanced", "Never advanced"),
                        ("never_returned", "Never returned")):
        if summary[field]:
            notes.append(f"{name}  " + ", ".join(map(str, summary[field])))
    notes.extend([f"Build SHA-256  {summary['sha']}", str(batch)])
    return Review(
        f"{label}  ·  {goal}  ·  {'Goal passed' if passed else 'Needs review'}",
        f"Sampled residents {summary['sampled_residents']}/{total}   ·   "
        f"Advanced {summary['advanced_actors']}/{total}   ·   Returned {summary['returned_actors']}/{total}   ·   "
        f"Foreground peak {summary['peak_foreground']}/{total}\n"
        f"Trusted server checks {summary['trusted_checks']}/2   ·   Cleanup {cleanup}",
        ("Saved run", "Suite", "Coverage goal"), rows,
        "\n".join(line for line in notes if line), batch, issue)


def result_review(path):
    if path.name not in ("batch-result.json", "fleet-summary.json"):
        raise ValueError("Choose fleet-summary.json or batch-result.json from a web report.")
    batch = path.with_name("batch-result.json")
    index = _document(batch)
    summary = _document(path.with_name("fleet-summary.json"))
    for document in (index, summary):
        if "schema_version" in document and (type(document["schema_version"]) is not int
                                              or document["schema_version"] != 1):
            raise ValueError("Unsupported web report version.")
    kind = summary.get("kind")
    if (kind is not None and not isinstance(kind, str)) or kind not in _KINDS:
        raise ValueError("Unrecognized web evidence type.")
    label, note = _KINDS[kind]
    for data, key in ((index, "passed"), (index, "interrupted"), (summary, "passed"),
                      (summary, "interrupted"), (summary, "cleanup_ok")):
        if key in data and type(data[key]) is not bool:
            raise ValueError(f"Expected a boolean for {key}.")
    for key in ("total", "valid", "invalid", "cohorts", "peak_clients", "peak_world",
                "peak_reserved", "browser_exit_clean", "browser_exit_unknown", "browser_exit_abnormal"):
        if key in summary and (type(summary[key]) is not int or summary[key] < 0):
            raise ValueError(f"Invalid count for {key}.")
    # A responsive HUD can lack server confirmation or a clean exit.
    verified = "peak_world" if kind == "world" else "peak_clients"
    for part, whole in (("valid", "total"), ("peak_clients", "total"), ("peak_world", "peak_clients"),
                        ("peak_reserved", "total"), (verified, "valid")):
        if part in summary and whole in summary and summary[part] > summary[whole]:
            raise ValueError(f"{part} exceeds {whole} in this report.")
    if {"valid", "invalid", "total"} <= summary.keys() and summary["valid"] + summary["invalid"] != summary["total"]:
        raise ValueError("The valid and invalid counts do not match the report total.")
    if kind in ("login", "multi") and summary.get("peak_world"):
        raise ValueError("A login-only report cannot confirm world input.")
    if not isinstance(index.get("runs"), list) or not index["runs"] or "cases" in index:
        raise ValueError("No web runs found in this batch.")
    rows = []
    seen = set()
    for run in index["runs"]:
        if not isinstance(run, dict) or type(run.get("passed")) is not bool:
            raise ValueError("Invalid web batch run.")
        if "skipped" in run and type(run["skipped"]) is not bool:
            raise ValueError("Invalid skipped flag in this batch.")
        name = identifier(run.get("id"))
        if name in seen:
            raise ValueError("Duplicate run ID in this batch.")
        seen.add(name)
        status = "Skipped" if run.get("skipped") else "Passed" if run["passed"] else "Failed"
        rows.append((name, identifier(run.get("suite")), status))
    if ("id" in summary and any(row[1] != summary["id"] for row in rows)
            or "cohorts" in summary and summary["cohorts"] != len(rows)
            or kind == "import" and "total" in summary and summary["total"] != len(rows)):
        raise ValueError("The fleet summary does not match the saved batch.")
    if kind == "world":
        _world_report(batch, index, summary)
        note += f"\nBuild SHA-256  {summary['sha']}"
    elif "witness_ms" in summary or any(row[:2] == ("world_cohort", "world_evidence") for row in rows):
        raise ValueError("A world cohort requires its own world evidence summary.")
    if kind == "coverage":
        return _coverage_review(batch, index, summary, rows)
    if ("peak_foreground" in summary or "sampled_residents" in summary
            or any(row[:2] == ("coverage_cohort", "view_coverage") for row in rows)):
        raise ValueError("A coverage cohort requires its own view coverage summary.")
    rows.sort(key=lambda row: row[2] == "Passed")
    cleanup = {True: "confirmed", False: "failed", None: "unknown"}[summary.get("cleanup_ok")]
    scope = "Browser exit" if kind == "import" else "Cleanup"
    issues = []
    if index.get("interrupted") or summary.get("interrupted"):
        issues.append("Batch interrupted.")
    if kind == "import":
        unknown = summary.get("browser_exit_unknown", 0)
        abnormal = summary.get("browser_exit_abnormal", 0)
        if unknown or abnormal or summary.get("cleanup_ok") is False:
            cleanup = "unconfirmed"
            if unknown or abnormal:
                issues.append(f"Browser exits · {abnormal} abnormal, {unknown} unknown.")
            else:
                issues.append("Browser exit unconfirmed.")
    elif summary.get("cleanup_ok") is False:
        issues.append("Cleanup failed.")
    if kind == "world" and not summary["passed"]:
        issues.append("The full group was never verified together twice." if summary["peak_world"]
                      else "No actors had two verified server observations.")
    elif rows[0][2] != "Passed":
        issues.append("Some checks failed or were skipped.")
    elif not issues and (index.get("passed") is False or summary.get("passed") is False):
        issues.append("The batch reported a failure outside the saved checks.")
    if "valid" in summary and "total" in summary and summary["valid"] < summary["total"]:
        issues.append("Some observations were invalid.")
    issue = " ".join(issues)
    peak = summary.get("peak_clients", "—")
    if kind == "simulation":
        peaks = f"Peak reserved {summary['peak_reserved']}" if "peak_reserved" in summary else f"Simulated peak {peak}"
    elif kind == "multi":
        peaks = f"Responsive panel peak {peak}"
    elif kind == "world":
        peaks = f"Advancing HUD peak {peak}   ·   Paired server observations {summary['peak_world']}/{summary['total']} actors"
    else:
        peaks = f"Client peak {peak}   ·   World input peak {summary.get('peak_world', '—')}"
    return Review(
        f"{label}  ·  {'Needs review' if issue else 'Saved report'}",
        f"{summary.get('valid', '—')} of {summary.get('total', '—')} valid   ·   {peaks}   ·   {scope} {cleanup}",
        ("Saved run", "Suite", "Reported result"), rows,
        "\n".join(line for line in (issue, note, str(batch)) if line), batch, issue)


def _read_sources(review, selected):
    if review.batch is None or result_review(review.batch) != review:
        raise ValueError("Import the current report before opening its results.")
    # Studio's batch reader intentionally skips aggregate fields. Keep failures
    # visible even when the individual checks passed before an interruption.
    sources = open_saved_report(review.batch)
    if review.issue:
        sources = {"Web batch": ResultSource(error=review.issue), **sources}
    if selected in sources:
        sources = {selected: sources[selected], **sources}
    return sources


def _show_sources(studio, review, sources):
    studio.tabs.select(3)
    context = f"Web clients  ·  {review.title}\n{review.summary}"
    if review.issue:
        context += "\n" + review.issue
    studio.show_result_window(sources, context=context)


def open_results(studio, review, selected=None):
    _show_sources(studio, review, _read_sources(review, selected))


def open_panel(studio):
    from concurrent.futures import ThreadPoolExecutor
    import tkinter as tk
    from tkinter import filedialog, ttk

    window = tk.Toplevel(studio.root)
    window.title("Web clients · SWG Test Studio")
    window.geometry("865x548")
    window.minsize(720, 470)
    window.bind("<Escape>", lambda _: window.destroy())
    body = ttk.Frame(window, padding=14)
    body.pack(fill="both", expand=True)
    title = ttk.Label(body, font=("Segoe UI", 13, "bold"))
    title.pack(fill="x")
    summary = ttk.Label(body, wraplength=665)
    summary.pack(anchor="w", pady=(6, 10))
    actions = ttk.Frame(body)
    actions.pack(fill="x", pady=(0, 10))
    table = ttk.Frame(body)
    table.pack(fill="both", expand=True)
    listing = ttk.Treeview(table, show="headings", selectmode="browse", height=6)
    scroll = ttk.Scrollbar(table, orient="vertical", command=listing.yview)
    listing.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    listing.pack(fill="both", expand=True)
    detail = ttk.Frame(body)
    detail.pack(fill="x", pady=10)
    notes = tk.Text(detail, height=5, wrap="word", padx=6, pady=5, font="TkDefaultFont")
    scroll = ttk.Scrollbar(detail, orient="vertical", command=notes.yview)
    notes.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    notes.pack(fill="x")
    footer = ttk.Frame(body)
    footer.pack(fill="x")
    ttk.Button(footer, text="Close", command=window.destroy).pack(side="right")
    current = None
    loading = False
    search_index = {}
    visible = ()

    def update_open():
        enabled = current.batch and visible and not loading
        view.configure(text="Opening report…" if loading else "Open in Run & Results…",
                       state="normal" if enabled else "disabled")

    def open_selected():
        nonlocal loading
        if not current.batch or not visible or loading:
            return
        selected = next(iter(listing.selection()), None)
        if len(current.rows) <= 128:
            studio.guarded(lambda: open_results(studio, current, selected))
            return

        # The stock reader discovers one result folder per run. Keep Tk polling
        # active jobs while it walks large reports. Only the Tk thread updates UI.
        review = current
        pool = ThreadPoolExecutor(max_workers=1)
        pending = pool.submit(_read_sources, review, selected)
        pool.shutdown(wait=False)
        loading = True
        update_open()

        def finish():
            nonlocal loading
            # The panel can be closed while the shared reader is still busy.
            if not window.winfo_exists():
                return
            if not pending.done():
                studio.root.after(40, finish)
                return
            loading = False
            update_open()
            if current is review:
                studio.guarded(lambda: _show_sources(studio, review, pending.result()))
        studio.root.after(40, finish)

    view = ttk.Button(footer, text="Open in Run & Results…", command=open_selected)
    view.pack(side="right", padx=6)
    ttk.Button(footer, text="Library selection", command=lambda: show(library_review(studio))).pack(side="left")
    ttk.Label(footer, text="Find").pack(side="left", padx=(14, 6))
    query = tk.StringVar(master=window)
    search = ttk.Entry(footer, width=14, textvariable=query)
    search.pack(side="left", fill="x", expand=True, padx=(0, 6))

    def filter_rows(*_):
        nonlocal visible
        needle = query.get().strip().casefold()
        matches = tuple(key for key, text in search_index.items() if needle in text)
        if matches != visible:
            # Reuse existing rows. Recreating the full table on each keystroke
            # stalls the Tk event loop for large rehearsal reports.
            listing.set_children("", *matches)
            visible = matches
        if needle and visible:
            listing.selection_set(visible[0])
            listing.focus(visible[0])
            listing.see(visible[0])
        else:
            listing.selection_set()
        update_open()

    trace_id = query.trace_add("write", filter_rows)

    def detach(event):
        if event.widget is window:
            query.trace_remove("write", trace_id)

    window.bind("<Destroy>", detach, add="+")
    search.bind("<Return>", lambda _: view.invoke())
    listing.bind("<Return>", lambda _: view.invoke())

    def show(review):
        nonlocal current, visible
        current = review
        run_button.configure(state="normal" if review.plan_path else "disabled")
        title.configure(text=review.title)
        summary.configure(text=review.summary)
        if search_index:
            # Also discard detached (filtered out) rows from the previous file.
            listing.delete(*search_index)
            search_index.clear()
        listing.configure(columns=review.columns)
        for column in review.columns:
            listing.heading(column, text=column)
            listing.column(column, width=85 if column in ("Slots", "Capacity") else 180)
        for row in review.rows:
            listing.insert("", "end", iid=row[0], values=row)
            search_index[row[0]] = "\n".join(map(str, row)).casefold()
        visible = tuple(search_index)
        query.set("")
        notes.configure(state="normal")
        notes.delete("1.0", "end")
        notes.insert("1.0", review.notes)
        notes.configure(state="disabled")

    def choose(prompt, reader):
        path = filedialog.askopenfilename(parent=window, initialdir=studio.library.workspace,
                                          title=prompt, filetypes=[("JSON files", "*.json")])
        if path:
            def load():
                try:
                    review = reader(Path(path))
                except (OSError, ValueError):
                    show(library_review(studio))
                    raise
                show(review)
            studio.guarded(load)

    def create_plan():
        from .designer import open_designer
        open_designer(studio, window, lambda path: studio.guarded(lambda: show(plan_review(path))))

    def review_run():
        if not current.plan_path:
            return
        plan = plan_review(current.plan_path)
        if current.plan_digest != plan.plan_digest:
            show(plan)
            raise ValueError("The plan changed. Review its updated settings before continuing.")
        from .launcher import open_launcher
        open_launcher(studio, window, plan.plan_path,
                      lambda path: studio.guarded(lambda: show(result_review(path))))

    ttk.Button(actions, text="Create or edit plan…",
               command=lambda: studio.guarded(create_plan)).pack(side="left")
    ttk.Button(actions, text="Inspect plan…",
               command=lambda: choose("Inspect a web client plan", plan_review)).pack(side="left", padx=6)
    run_button = ttk.Button(actions, text="Review and run…", command=lambda: studio.guarded(review_run))
    run_button.pack(side="left", padx=(0, 6))
    ttk.Button(actions, text="Import result…",
               command=lambda: choose("Choose fleet-summary.json or batch-result.json", result_review)).pack(side="left")
    show(library_review(studio))
