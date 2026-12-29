"""Stage only the portable settings boundary in a new private directory."""
from hashlib import sha256
from pathlib import Path
import json
import os

if __package__:
    from .pair_settings import load
else:
    from pair_settings import load

HERE = Path(__file__).resolve().parent


def settings_files(config):
    _, digest = load(config)
    binding = json.dumps(dict(config=str(config), digest=digest), sort_keys=True).encode()
    files = {"pair.binding.local.json": binding}
    for name in ("pair_policy.mjs", "pair_settings.py"):
        text = (HERE / name).read_text(encoding="utf8")
        if text.count("@BINDING_DIGEST@") != 1:
            raise ValueError("incompatible settings template")
        files[name] = text.replace("@BINDING_DIGEST@", sha256(binding).hexdigest()).encode()
    return files


def stage_settings(directory, config=HERE / "pair.local.json"):
    files = settings_files(config)
    root = Path(directory)
    root.mkdir(mode=0o700)
    for name, data in files.items():
        with os.fdopen(os.open(root/name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
            stream.write(data)
