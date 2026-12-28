"""Turn native-test.mjs receipts into a portable, offline Studio batch.

A valid run has matching folder, header, observer and final report identities,
confirmed preload, advancing running samples, no reported client/guard errors,
a consistent final observation and elapsed time, and a normal browser exit.
World cases also need an observed input after readiness. A fixture-stop end
needs an explicit done step. The recovery control must demonstrate the muted
exit followed by successful restoration. A timeout attaching the optional
worker stack collector is a warning.

Peaks use UTC [start, end) intervals and require synchronized source clocks.
Browser occupancy includes failed runs with both endpoints. Client peaks use
only completed valid runs and adjacent, advancing samples up to six seconds
apart. World peaks count those sessions only after the first recorded input.
Input proves neither arrival nor successful gameplay. A batch's max_workers
describes the offline reader, never the concurrency of the original launcher.

cleanup_ok covers only the spawned browser child. Each event stream must end
with an unambiguous exit observation (code zero and an explicit null signal).
Missing, malformed and abnormal exits all fail this check. The source does
not report cleanup of transient profiles or descendant processes.
"""
from collections import Counter
from pathlib import Path

from .evidence import inspect_run, summarize_runs
from .reports import write_reports, publish_fleet


def _summary(receipts, expected_sha):
    stats = summarize_runs(receipts)
    builds = {row["sha"] for row in receipts if row["sha"] is not None}
    if len(builds) > 1:
        raise ValueError("Mixed build hashes. Import each build in its own batch.")
    exits = Counter(row["browser_exit"] for row in receipts)
    clean = exits["clean"] == stats["total"]
    return {
        "schema_version": 1, "kind": "import", **stats,
        "sha": next(iter(builds), None), "expected_sha": expected_sha,
        "peak_clients": stats["peak_loops"], "peak_world": stats["peak_world_inputs"],
        "peak_basis": "Advancing loop samples in completed runs. World input does not prove arrival.",
        "interval_basis": "UTC epoch seconds, half-open intervals. Host clocks must be synchronized.",
        "cleanup_ok": clean, "cleanup_scope": "Recorded browser child exit only",
        "browser_exit_clean": exits["clean"], "browser_exit_abnormal": exits["abnormal"],
        "browser_exit_unknown": exits["unknown"],
        "profile_cleanup": "unknown", "descendant_cleanup": "unknown",
        "warnings": dict(Counter(w for row in receipts for w in row["warnings"])),
        "issues": dict(Counter(i for row in receipts for i in row["issues"])),
        "passed": clean and stats["valid"] == stats["total"],
    }


def _row(receipt):
    # A fixed projection keeps the output free of paths, console data and UI text.
    fields = ("sha", "mode", "classification", "started", "ended", "first_loop", "last_loop",
              "first_input", "loops", "duration", "browser_exit")
    details = [f"{key} = {receipt[key]}" for key in fields]
    details.extend("Warning — " + value for value in receipt["warnings"])
    details.extend("Failure — " + value for value in receipt["issues"])
    details.append("Profile and descendant cleanup remain unknown.")
    if receipt["classification"] == "world-input":
        details.append("An input was recorded. Arrival in the world was not checked.")
    passed = receipt["valid"] and receipt["browser_exit"] == "clean"
    case = {"id": "client_receipt", "passed": passed, "log": "\n".join(details) + "\n"}
    if not passed:
        case.update(action="Verify client receipt",
                    error=". ".join(receipt["issues"]) or "Unconfirmed browser exit")
    return {"id": receipt["id"], "suite": "web_import", "passed": passed, "cases": [case]}


def import_runs(folders: list[Path], root: Path, *, expected_sha: str | None = None) -> dict:
    """Publish a single-build report and return its fleet-summary.json data.

    Empty selections, duplicate Studio IDs, mixed builds and overlapping
    source/output paths are structural errors. Invalid individual receipts,
    including a mismatched expected_sha, produce failed Studio cases so the
    available evidence and the reason for rejecting each case remain visible.
    No clients are launched. Inputs are never modified.
    """
    if not isinstance(folders, list) or not folders:
        raise ValueError("Select at least one native run folder")
    root = Path(root)
    dest = root.resolve()
    sources = [Path(folder) for folder in folders]
    selected = set()
    for folder in sources:
        source = folder.resolve()
        if source in selected:
            raise ValueError("Duplicate native run folder")
        selected.add(source)
        if source.is_relative_to(dest) or dest.is_relative_to(source):
            raise ValueError("Keep the Studio report separate from the source folders")
    # Stream one source at a time. The only retained data is sanitized evidence.
    receipts = [inspect_run(path, expected_sha=expected_sha) for path in sources]
    summary = _summary(receipts, expected_sha)
    publish_fleet(root, [_row(row) for row in receipts], summary, max_workers=1, writer=write_reports)
    return summary
