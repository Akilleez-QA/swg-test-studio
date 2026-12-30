"""Create a deterministic source application ZIP; no downloaded build dependencies."""
import argparse
import hashlib
from pathlib import Path
import zipfile

from swg_test_studio.server_tools import bundled_paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    sources = [root / name for name in ("README.md", "PULL.md", "SWG738.md", "ACTION_TESTS.md", "pyproject.toml", "swg-tests.py", "swg-tests.ps1",
                                        "build_release.py", "Dockerfile", ".dockerignore")]
    sources += sorted((root / "swg_test_studio").glob("*.py"))
    sources += [root / "swg_test_studio" / name for name in ("parity_modules.json", "capture_aliases.json", "queue_examples.json", "window.swift", "game_drag.swift")]
    sources += sorted((root / "swg_test_studio").glob("*.mjs"))
    sources += sorted((root / "swg_test_studio").glob("*.java.inc"))
    for pattern in ("*.py", "*.mjs"):
        sources += sorted((root / "swg_test_studio/web_fleet").glob(pattern))
    sources += sorted((root / "docs").glob("WEB-*.md"))
    sources += [root / "docs/TICKET-WORKFLOW.md", root / "docs/decorating.md"]
    sources.append(root / "tests" / "game_drag_mock.swift")
    sources += sorted((root / "tests").glob("*.mjs"))
    sources += sorted((root / "swg_test_studio/examples").glob("*.json"))
    sources += sorted((root / "tests").glob("*.py"))
    sources += sorted((root / "swg_test_studio/collections").glob("*.json"))
    sources += [root / "DISPOSABLE.md", root / "fresh.py"]
    # Explicit public runtime inventory. Never glob an operator work directory.
    manifest = root / "disposable" / "SOURCES.txt"
    names = manifest.read_text(encoding="utf-8").splitlines()
    if names != sorted(set(names)):
        raise ValueError("Invalid disposable source inventory")
    sources.append(manifest)
    for name in names:
        path = manifest.parent / name
        if (path.suffix not in {".py", ".mjs", ".json"} or path.is_symlink() or
                path.resolve(strict=True) != path or manifest.parent not in path.parents):
            raise ValueError("Invalid disposable source file")
        sources.append(path)
    sources += bundled_paths()
    output = args.output.absolute()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream, zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for source in sources:
            info = zipfile.ZipInfo(source.relative_to(root).as_posix(), date_time=(2026, 11, 8, 0, 0, 0))
            info.create_system = 3  # Stable ZIP metadata across Windows and Linux.
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            archive.writestr(info, source.read_bytes())
    print("Built", output, "files", len(sources), "sha256", hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
