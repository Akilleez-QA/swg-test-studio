"""Create a deterministic source application ZIP; no downloaded build dependencies."""
import argparse
import hashlib
import zipfile
from pathlib import Path

from swg_test_studio.server_tools import bundled_paths

# Ship curated examples, never a local test plan or a saved room beside them.
EXAMPLES = (
    "create_character", "driver_guards", "gamma_shuttle", "group_disband",
    "group_invite_accept_client", "group_with_fixture_asserts", "login_relogin",
    "ord_group_sequence", "ord_round_trip", "scenario_concert", "ship_and_group",
    "shuttle_recorded_cases", "terminal_journey", "trade_between_accounts",
    "trade_two_accounts_client",
)
FIXTURE_MODULES = ("__init__", "character", "multi", "scenario")
FIXTURE_GUIDES = (
    "fixture-character", "fixture-client-actions", "fixture-core", "fixture-multi",
    "fixture-scenario", "restoration-profile",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    sources = [root / name for name in ("README.md", "pyproject.toml", "swg-tests.py", "swg-tests.ps1",
                                        "build_release.py", "Dockerfile", ".dockerignore", "docs/decorating.md",
                                        "docs/decor-rehearsal.md")]
    sources += sorted((root / "swg_test_studio").glob("*.py"))
    sources += [root / "swg_test_studio/examples" / f"{name}.json" for name in EXAMPLES]
    sources += sorted((root / "tests").glob("*.py"))
    sources.append(root / "swg_test_studio/collections/swg-regression-collection.json")
    sources += [root / "swg_test_studio/fixture_ops" / f"{name}.py" for name in FIXTURE_MODULES]
    sources += [root / "docs" / f"{name}.md" for name in FIXTURE_GUIDES]
    sources += bundled_paths()
    # Resolve all reviewed inputs before opening the output, including parent
    # directories that might otherwise redirect an expected filename.
    for source in sources:
        if not source.is_file() or source.resolve() != source:
            raise ValueError(f"Missing or redirected Studio release file: {source.relative_to(root)}")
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
