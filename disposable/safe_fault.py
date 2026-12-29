"""Bounded diagnostic projection for guards shared by several callers.

Supply a mapping of trusted Python code objects to public stage labels.
Leave assertion helpers out so their caller's location is retained. No
exception text, frame locals, paths, source lines or arbitrary type names
are returned. Register only code owned by the consumer.
"""
import re


def failure_site(error, stages):
    trusted = {}
    for code, label in stages.items():
        if not isinstance(label, str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,47}", label):
            raise ValueError("Invalid public stage label")
        trusted[id(code)] = label
    category = "other"
    for kind in (TimeoutError, FileNotFoundError, PermissionError, OSError,
                 ValueError, KeyError, TypeError, RuntimeError):
        if isinstance(error, kind):
            category = kind.__name__
            break
    result = {"stage": "unknown", "line": None, "category": category}
    frame = error.__traceback__
    while frame is not None:
        stage = trusted.get(id(frame.tb_frame.f_code))
        if stage is not None:
            result.update(stage=stage, line=frame.tb_lineno)
        frame = frame.tb_next
    return result
