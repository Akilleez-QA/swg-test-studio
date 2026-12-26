"""Local TSV catalogs for design. A template name never grants an item."""

import csv
import math
import re
import unicodedata
from pathlib import Path

_TEMPLATE = re.compile(r"object/(?:[a-z0-9_-]+/)*[a-z0-9_-]+\.iff")
_SEPARATORS = re.compile(r"[\W_]+")
_BOX = ("xmin", "ymin", "zmin", "xmax", "ymax", "zmax")
_PATHS = ("template", "path", "templatepath", "serverpath")
_SEARCH = (
    "label", "name", "names", "title", "aliases", "stflabel", "sourcelabel",
    "objectname", "gameobjecttype", "template", "family", "subfamily", "category",
    "model", "appearance", "compiledappearance", "shared", "tags", "roles",
    "studies", "keywords", "key", "variant", "masterkeys", "draftkeys", "type",
    "availability",
)


def valid_template(string):
    """Check canonical server-path syntax only, without resolving the path."""
    return isinstance(string, str) and bool(_TEMPLATE.fullmatch(string))


def _normalize(value):
    text = value.casefold()
    if not text.isascii():
        text = "".join(c for c in unicodedata.normalize("NFKD", text)
                       if not unicodedata.combining(c))
    return _SEPARATORS.sub(" ", text).strip()


def _rows(path, required):
    try:
        with Path(path).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, delimiter="\t", strict=True)
            headers = [re.sub(r"[\s_-]", "", s.casefold()) for s in next(reader, [])]
            if not headers or not all(headers) or len(set(headers)) != len(headers):
                raise ValueError("TSV requires nonempty, distinct column names")
            missing = set(required).difference(headers)
            if missing:
                raise ValueError("Missing columns: " + ", ".join(sorted(missing)))
            if not required and not any(k in headers for k in _PATHS):
                raise ValueError("Catalog requires a template column")
            for cells in reader:
                if not cells:
                    continue
                if len(cells) != len(headers) or any("\0" in value for value in cells):
                    raise ValueError(f"Invalid TSV record at line {reader.line_num}")
                yield reader.line_num, dict(zip(headers, cells))
    except (OSError, TypeError, UnicodeError, csv.Error) as exc:
        raise ValueError(f"Cannot read TSV: {exc}") from exc


def _measurements(path, profile):
    by_model = {}
    for line, row in _rows(path, ("appearance", "profile", "mode", *_BOX)):
        if row["profile"] != profile:
            continue
        model = row["appearance"]
        if not model or model in by_model:
            raise ValueError(f"Missing or duplicate measurement key at line {line}")
        mode = row["mode"].strip()
        flags = row.get("flags", "")
        box = None
        if mode == "rigid":
            try:
                values = tuple(float(row[k]) for k in _BOX)
            except ValueError as exc:
                raise ValueError(f"Invalid rigid bounds at line {line}") from exc
            if not all(math.isfinite(v) and abs(v) <= 100 for v in values):
                raise ValueError(f"Bounds must be finite and within 100 m at line {line}")
            spans = [values[i + 3] - values[i] for i in range(3)]
            if min(spans) < 0:
                raise ValueError(f"Inverted bounds at line {line}")
            if min(spans) == 0:
                flags = (flags + "|flat-bounds").strip("|")
            else:
                box = values
        by_model[model] = (mode or "unmeasured", flags, box)
    return by_model


def _search_text(row):
    return _normalize(" ".join(row[k] for k in _SEARCH if row.get(k)))


def _quantity(raw, line):
    count = raw.get("quantity", "").strip() or "1"
    if not re.fullmatch(r"[0-9]{1,3}", count) or not 1 <= int(count) <= 500:
        raise ValueError(f"Quantity must be an integer from 1 to 500 at line {line}")
    return int(count)


def _label(raw, template, flags):
    # Some historical string tables contain embedded control characters. Keep
    # the words searchable and make the display label valid in a room plan.
    for field in ("label", "sourcelabel", "name", "title", "stflabel", "key"):
        text = raw.get(field, "").strip()
        if not text.isprintable() and text:
            flags.append("label-cleaned")
            text = "".join(c if c.isprintable() else " " for c in text).strip()
        if text:
            if len(text) > 160:
                raise ValueError("Catalog labels may have at most 160 characters")
            return text
    return template.rsplit("/", 1)[1][:-4]


def _aliases(path):
    variants = {}
    for line, raw in _rows(path, ("template", "key")):
        key = raw["key"]
        if not valid_template(raw["template"]):
            raise ValueError(f"Invalid alias template at line {line}")
        if not key or not key.isprintable() or key.strip() != key or key in variants:
            raise ValueError(f"Missing, invalid or duplicate alias key at line {line}")
        variants[key] = (raw, _quantity(raw, line))
    return variants


def _variant(base, raw, count):
    flags = ["variant", "review-required", raw.get("flags"), raw.get("statefields")]
    label = _label(raw, base["template"], flags)
    if raw.get("scripts") or raw.get("explicitscripts"):
        flags.append("variant-scripted")
    if raw.get("tradetablerefs"):
        flags.append("variant-trade-review")
    flags.append(base["flags"])
    row = dict(base, key=raw["key"], label=label, quantity=count,
               flags="|".join(filter(None, flags)), availability="alias-reference")
    if row["box"] is not None:
        row["box"] = list(row["box"])
    row["_search"] = base["_search"] + " " + _search_text(raw)
    return row


def load_catalog(path, bounds=None, profile="35", *, aliases=None):
    """Load inventory, atlas or kit rows in file order, preserving repeated templates.

    A kit needs a template column. Optional label, family, key, tags, model and
    quantity fields describe the variant. Only a measured, non-flat rigid model
    in the requested profile supplies an item-local box, in metres at unit scale.
    An alias file appends distinct key variants for exact catalog templates.
    Unlinked aliases are ignored. Ambiguous links raise ValueError.
    """
    if type(profile) not in (str, int) or not str(profile).strip():
        raise ValueError("Specify a measurement profile")
    profile = str(profile).strip()
    if not profile.isprintable() or len(profile) > 64:
        raise ValueError("Use a short measurement profile name")
    measured = _measurements(bounds, profile) if bounds is not None else {}
    variants = _aliases(aliases) if aliases is not None else {}
    targets = {raw["template"] for raw, _ in variants.values()}
    by_template = {}
    result = []
    for line, raw in _rows(path, ()):
        template = next(raw[k] for k in _PATHS if k in raw)
        if not valid_template(template):
            raise ValueError(f"Invalid server template at line {line}")
        if template in targets:
            if template in by_template:
                raise ValueError(f"Ambiguous alias target at catalog line {line}")
            # A search for one specific key must not match every sibling variant.
            raw.pop("masterkeys", None)
        family = raw.get("family", "").strip() or template.split("/")[1]
        # An explicit blank compiled root is unresolved. Do not silently use
        # an authored appearance in its place or substitute another profile.
        model = raw.get("compiledroot", raw.get("model", raw.get("appearance", "")))
        if len(model) > 512 or not model.isprintable():
            raise ValueError(f"Invalid model at line {line}")
        mode, caution, box = measured.get(model, ("unmeasured", "", None))
        flags = [raw.get("flags"), raw.get("modelreview"), raw.get("review"), caution]
        label = _label(raw, template, flags)
        source_profile = raw.get("profile", "").strip()
        if source_profile and (not source_profile.isprintable() or len(source_profile) > 64):
            raise ValueError(f"Invalid source profile at line {line}")
        if bounds is not None and source_profile and source_profile != profile:
            flags.append(f"remeasured-from-{source_profile}")
        if box is None:
            flags.append(mode if mode != "rigid" else "unmeasured")
        if raw.get("scripts") or raw.get("staticscripts"):
            flags.append("scripted")
        row = {
            "template": template, "label": label, "family": family,
            "box": list(box) if box is not None else None, "model": model,
            "tags": raw.get("tags", ""), "flags": "|".join(filter(None, flags)),
            "key": raw.get("key", ""), "quantity": _quantity(raw, line),
            "availability": raw.get("availability", ""), "mode": mode,
            "profile": (source_profile or profile) if bounds is None else profile,
        }
        row["_search"] = _search_text({**raw, **row})
        result.append(row)
        if template in targets:
            by_template[template] = row
    for raw, count in variants.values():
        base = by_template.get(raw["template"])
        if base is not None:
            result.append(_variant(base, raw, count))
    return result


def search(rows, query, *, family="", limit=200):
    """Match all terms across fields. Preserve catalog order and variant identity."""
    if not isinstance(query, str) or not isinstance(family, str):
        raise ValueError("Search and family must be text")
    if limit is not None and (type(limit) is not int or limit < 0):
        raise ValueError("Search limit must be a nonnegative integer or None")
    if limit == 0:
        return []
    terms = _normalize(query).split()
    group = _normalize(family)
    result = []
    for row in rows:
        if group and _normalize(row["family"]) != group:
            continue
        if terms:
            text = row.get("_search") or _search_text(row)
            if not all(term in text for term in terms):
                continue
        result.append(row)
        if limit is not None and len(result) == limit:
            break
    return result
