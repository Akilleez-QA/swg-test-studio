"""Offline shopping lists for Studio. Only new pieces belong in a kit."""
import csv
import re
import unicodedata
from collections import Counter
from pathlib import Path

from . import decor_plan as model

KIT_FIELDS = ("template", "key", "label", "model", "quantity", "profile", "availability", "flags", "tags")
_IDENTITY = ("template", "key", "profile", "label", "model", "availability", "flags", "approximate")


def _row(item):
    # Never use a room-local object key as the catalog's variant key.
    row = {field: item.get(field, "") for field in ("template", "profile", "label", "model", "availability", "flags")}
    row.update(key=item.get("variant", ""), approximate=item.get("approximate", False))
    warnings = []
    if not row["template"]:
        warnings.append("Choose a server template before exporting this piece.")
    if row["key"]:
        warnings.append("Obtain the named variant. Do not substitute the base item.")
    if row["approximate"]:
        warnings.append("Dimensions are estimated. Check the model and pivot.")
    if "scripted" in row["flags"].lower():
        warnings.append("Check the scripted item's creation path.")
    elif row["flags"]:
        warnings.append("Review the catalog flags for handling and placement notes.")
    row.update(quantity=0, warnings=warnings)
    return row


def materials(plans):
    """Count additions across a room, book or list of validated room plans.

    Existing survey objects count once even when moved. A missing template
    stays visible in the list and prevents exporting an incomplete kit.
    """
    if not isinstance(plans, dict):
        plans = {"format": model.BOOK, "rooms": list(plans)}
    rooms = model.rooms(plans)
    groups = {}
    existing = moved = added = unresolved = 0
    notices = Counter()
    for room in rooms:
        for item in room["items"]:
            if "original" in item:
                existing += 1
                moved += not model.unchanged(item)
                continue
            added += 1
            unresolved += not item["template"]
            row = _row(item)
            identity = tuple(row[k] for k in _IDENTITY)
            groups.setdefault(identity, row)["quantity"] += 1
            notices.update(row["warnings"])
    warnings = [f"{count} × {text}" for text, count in sorted(notices.items())]
    if not added:
        warnings.append("This selection has no added pieces to collect.")
    return {
        "format": "decoration-materials-1", "rooms": len(rooms), "pieces": existing + added,
        "existing": existing, "moved": moved, "added": added, "unresolved": unresolved,
        "warnings": warnings, "rows": [groups[key] for key in sorted(groups)],
    }


def _check_cell(value):
    # TSV quoting alone does not prevent spreadsheet formula evaluation.
    # Allow plain labels such as "+1 badge" and string-table IDs like "@item:cup".
    text = unicodedata.normalize("NFKC", value).lstrip()
    if any(c in value for c in "\0\t\r\n") or len(value) > csv.field_size_limit():
        raise ValueError("A kit field is too long or contains a control character.")
    if re.fullmatch(r"@[A-Za-z0-9_./-]+:[A-Za-z0-9_./-]+", text):
        return
    if text.startswith("=") or (text.startswith(("+", "-", "@")) and (
            re.search(r"[^\w .]", text[1:]) or
            re.fullmatch(r"(?:[a-z]{1,3}[0-9]+|r[0-9]+c[0-9]+)", text[1:].strip(), re.IGNORECASE))):
        raise ValueError("A kit field resembles a spreadsheet formula. Check the source text.")


def _kit_row(row):
    fields = {k: row[k] for k in KIT_FIELDS if k not in ("quantity", "tags")}
    if len(fields["profile"]) > 64 or fields["profile"].strip() != fields["profile"]:
        raise ValueError("Use a catalog profile name of at most 64 characters without surrounding spaces.")
    if row["approximate"] and "approximate" not in fields["flags"].split("|"):
        fields["flags"] = "|".join(filter(None, (fields["flags"], "approximate")))
    if len(fields["flags"] + "|unmeasured") > 512:
        raise ValueError("The kit flags are too long to import without measurements.")
    fields["tags"] = " ".join(row["warnings"])
    for value in fields.values():
        _check_cell(value)
    return fields


def write_kit(path, plans):
    """Write a fresh UTF-8 Studio kit, returning the same summary as materials()."""
    report = materials(plans)
    if not report["added"]:
        raise ValueError("No added pieces to export. Existing objects are already in the room.")
    if report["unresolved"]:
        raise ValueError(f"{report['unresolved']} added pieces need a server template. No kit was written.")
    # Validate the last row too, before creating the destination.
    rows = [(_kit_row(row), row["quantity"]) for row in report["rows"]]
    with Path(path).open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=KIT_FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for row, remaining in rows:
            while remaining:
                quantity = min(model.MAX_ITEMS, remaining)
                writer.writerow(dict(row, quantity=quantity))
                remaining -= quantity
    return report
