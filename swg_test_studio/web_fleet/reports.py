"""Publish web-client evidence for Studio's existing Run & Results reader."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET

from ..model import identifier
from ..results import LOG_LIMIT, REPORT_LIMIT, failed_action, failure_reason


_BATCH = "batch-result.json"
_JUNIT = "batch-junit.xml"
_INVALID_XML = re.compile(r"[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


def _text(value, limit=2048, *, tail=False):
    """Bound UTF-8 bytes, preserving the last diagnostic on long worker logs."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("Report messages must be text")
    part = value[-limit:] if tail else value[:limit]
    clean = _INVALID_XML.sub("\ufffd", part)
    data = clean.encode("utf-8")
    if len(value) == len(part) and len(data) <= limit:
        return clean
    if tail:
        marker = "[Earlier output omitted]\n"
        return marker + data[-(limit - len(marker)):].decode("utf-8", "ignore")
    marker = " [truncated]"
    return data[:limit - len(marker)].decode("utf-8", "ignore") + marker


def _snapshot(entries, label):
    """Keep validated IDs and verdicts stable while other clients finish."""
    if not isinstance(entries, list):
        raise ValueError(f"Expected a list of {label}s")
    copied = []
    seen = set()
    for original in tuple(entries):
        item = dict(original) if isinstance(original, dict) else {}
        if type(item.get("passed")) is not bool:
            raise ValueError(f"Each {label} needs a boolean passed field")
        name = identifier(item.get("id"))
        if name in seen:
            raise ValueError(f"Duplicate {label} ID: {name}")
        seen.add(name)
        if item.get("skipped"):
            raise ValueError("Record blocked work as a failure with an explanation")
        if label == "run":
            identifier(item.get("suite"))
            item["cases"] = _snapshot(item.get("cases"), "case")
            if not item["cases"] and item["passed"]:
                raise ValueError("A passing run must contain a case")
        copied.append(item)
    return copied


def _json(data):
    return (json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode()


def _write(path, data):
    if path.suffix == ".json" and len(data) > REPORT_LIMIT:
        raise ValueError(f"{path.name} exceeds Studio's 2 MiB limit. Split this batch into smaller reports.")
    with path.open("xb") as output:
        os.chmod(path, 0o600)
        output.write(data)


def _xml(name, rows, extra_error=""):
    cases = list(rows)
    if extra_error:
        cases.append({"id": "Run setup or cleanup", "passed": False, "error": extra_error})
    suite = ET.Element("testsuite", name=name, tests=str(len(cases)), skipped="0",
                       failures=str(sum(not case["passed"] for case in cases)))
    for case in cases:
        child = ET.SubElement(suite, "testcase", name=case["id"], classname=case.get("suite", name))
        if not case["passed"]:
            ET.SubElement(child, "failure", message=case["error"])
    return ET.tostring(suite, encoding="utf-8", xml_declaration=True)


def _run(stage, row):
    suite, name = row["suite"], row["id"]
    source = row["cases"]
    folder = stage / name
    attempt = folder / "runs" / "web"
    for directory in (folder, attempt.parent, attempt):
        directory.mkdir(mode=0o700)

    # Project only the evidence fields. Worker settings, paths and private
    # account bindings do not belong in portable reports.
    cases = []
    for item in source:
        log = _text(item.get("log"), LOG_LIMIT, tail=True)
        error = _text(item.get("error")).strip()
        action = _text(item.get("action"), 512)
        case = {"id": item["id"], "passed": item["passed"] and not error}
        if not case["passed"]:
            reason = _text(failure_reason({}, log)).strip() if log and not error else ""
            case["error"] = error or reason or "Web check failed."
            action = action or _text(failed_action(log), 512)
        if action:
            case["action"] = action
        _write(attempt / (item["id"] + ".log"), (log or case.get("error", "Passed.") + "\n").encode())
        cases.append(case)

    failures = [case["error"] for case in cases if not case["passed"]]
    error = _text(row.get("error")).strip()
    passed = row["passed"] and not failures and not error
    if not passed and not failures and not error:
        error = "The web client run did not complete."
    report = {"schema_version": 1, "operation": "web", "suite": suite, "passed": passed, "cases": cases}
    # The reader presents report.error as a separate setup failure. A case
    # failure is already visible, so do not manufacture another failure for it.
    setup_error = error if error not in failures else ""
    if setup_error:
        report["error"] = setup_error
    _write(attempt / "result.json", _json(report))
    _write(attempt / "junit.xml", _xml(suite, cases, setup_error))
    result = {"id": name, "suite": suite, "passed": passed}
    if not passed:
        result["error"] = _text(error or failures[0], 512)
    events = [{"event": "run_preparing", "operation": "web", "cases": len(cases)}]
    events.extend({"event": "case_finished", **case} for case in cases)
    events.append({"event": "run_finished", "operation": "web", **result})
    _write(folder / "cli.jsonl", b"".join(map(_json, events)))
    return result


def _destination(root, *, exclusive=False):
    root = Path(root).absolute()
    for path in (*reversed(root.parents), root):
        # macOS tempfile paths normally begin with the system's /var alias.
        if sys.platform == "darwin" and path in (Path("/var"), Path("/tmp")) and path != root:
            if path.resolve() == Path("/private") / path.name:
                continue
        if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
            raise ValueError("Refusing a linked report destination")
    root.mkdir(mode=0o700, parents=True, exist_ok=not exclusive)
    return root


def _unclaimed(path):
    if path.exists() or path.is_symlink():
        raise FileExistsError(f"Report destination already exists: {path}")


def _publish(stage, runs):
    root = stage.parent
    moved = {}
    try:
        for row in runs:
            target = root / row["id"]
            _unclaimed(target)
            source = stage / row["id"]
            moved[target] = source.stat()
            source.rename(target)
        # Hard links expose complete files in one operation and never replace
        # an existing file. All artifacts are staged on this filesystem.
        os.link(stage / _JUNIT, root / _JUNIT)
        os.link(stage / _BATCH, root / _BATCH)
    except BaseException:
        # Preserve a completed publication if interrupted immediately after
        # its commit. Otherwise undo only transfers owned by this writer.
        def ours(target, original):
            try:
                return os.path.samestat(target.lstat(), original)
            except FileNotFoundError:
                return False

        if not ours(root / _BATCH, (stage / _BATCH).stat()):
            if ours(root / _JUNIT, (stage / _JUNIT).stat()):
                (root / _JUNIT).unlink()
            for target, original in moved.items():
                if ours(target, original):
                    target.rename(stage / target.name)
        raise


def write_reports(root: Path, rows: list[dict], *, max_workers: int, interrupted: bool = False) -> Path:
    """Write a single, relocatable Studio batch. The JSON index is the commit point.

    Other evidence may already exist at root. The index, JUnit and each run
    directory must be fresh. A second publisher cannot share the staging lock.
    """
    if type(max_workers) is not int or max_workers < 1 or type(interrupted) is not bool:
        raise ValueError("Expected a positive worker count and a boolean interrupted flag")
    rows = _snapshot(rows, "run")
    if not rows:
        raise ValueError("At least one run is required")
    root = _destination(root)
    stage = root / ".web-fleet-publish"
    stage.mkdir(mode=0o700)
    try:
        for name in (_BATCH, _JUNIT, *(row["id"] for row in rows)):
            _unclaimed(root / name)
        runs = [_run(stage, row) for row in rows]
        passed = not interrupted and all(row["passed"] for row in runs)
        report = {"schema_version": 1, "passed": passed, "interrupted": interrupted,
                  "max_workers": max_workers, "runs": runs}
        indexed = _json(report)
        if len(indexed) > REPORT_LIMIT:
            # A large all-failure fleet can exceed the desktop index limit.
            # Each run retains its own error and logs in the linked folder.
            report["runs"] = [{k: v for k, v in row.items() if k != "error"} for row in runs]
            indexed = _json(report)
        _write(stage / _BATCH, indexed)
        extra = "Batch interrupted." if interrupted and all(row["passed"] for row in runs) else ""
        _write(stage / _JUNIT, _xml("swg_test_studio_batch", runs, extra))
        _publish(stage, runs)
        return root / _BATCH
    finally:
        shutil.rmtree(stage)


def publish_fleet(root, rows, summary, *, max_workers, interrupted=False, writer=None):
    # Publish the sidecar before the Studio index commit point. Reserve it
    # without replacing another writer's files and roll back only our link.
    data = (json.dumps(summary, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if len(data) > REPORT_LIMIT:
        raise ValueError("Too many peak intervals for one Studio report. Split the batch.")
    root = _destination(root)
    summary_path = root / "fleet-summary.json"
    for name in ("batch-result.json", "batch-junit.xml", "fleet-summary.json"):
        if os.path.lexists(root / name):
            raise FileExistsError("A Studio report already exists at this destination")
    with tempfile.TemporaryDirectory(prefix=".web-import-", dir=root) as tmp:
        staged = Path(tmp) / summary_path.name
        staged.write_bytes(data)
        staged.chmod(0o600)
        os.link(staged, summary_path)
        try:
            (writer or write_reports)(root, rows, max_workers=max_workers, interrupted=interrupted)
        except BaseException:
            try:
                if (not (root / "batch-result.json").exists()
                        and os.path.samestat(staged.stat(), summary_path.lstat())):
                    summary_path.unlink()
            except FileNotFoundError:
                pass
            raise
