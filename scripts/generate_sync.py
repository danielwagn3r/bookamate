"""Generate the sync client in ``bookamate/_sync/`` from the async core in ``_async/``.

Run ``uv run python scripts/generate_sync.py`` after changing ``_async/``. With ``--check``
it regenerates into a temporary directory and fails if the committed files differ.
"""

import argparse
import filecmp
import subprocess
import sys
import tempfile
from pathlib import Path

import unasync  # pyright: ignore[reportMissingTypeStubs]  # ships no types

PACKAGE = Path(__file__).resolve().parent.parent / "packages/bookamate/src/bookamate"
SOURCE = PACKAGE / "_async"
TARGET = PACKAGE / "_sync"

HEADER = "# Generated from _async/ by scripts/generate_sync.py. Do not edit.\n"

REPLACEMENTS = {
    "_async": "_sync",
    "AsyncClient": "Client",
    "aclose": "close",
}


def generate(target: Path) -> None:
    """Write the sync variant of every module in ``_async/`` to ``target``."""
    target.mkdir(parents=True, exist_ok=True)
    for stale in target.glob("*.py"):
        stale.unlink()
    rule = unasync.Rule(
        fromdir=str(SOURCE) + "/",
        todir=str(target) + "/",
        additional_replacements=REPLACEMENTS,
    )
    sources = sorted(str(path) for path in SOURCE.glob("*.py"))
    unasync.unasync_files(sources, rules=[rule])  # pyright: ignore[reportUnknownMemberType]
    for path in target.glob("*.py"):
        path.write_text(HEADER + path.read_text())
    # Format like the rest of the code, so --check compares like with like.
    subprocess.run([sys.executable, "-m", "ruff", "format", "--quiet", str(target)], check=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--fix-only",
            "--quiet",
            "--select",
            "I",
            str(target),
        ],
        check=True,
    )


def check() -> int:
    """Return 1 and list the files if ``_sync/`` differs from a fresh generation."""
    with tempfile.TemporaryDirectory(dir=PACKAGE) as tmp:
        fresh = Path(tmp)
        generate(fresh)
        expected = {path.name for path in fresh.glob("*.py")}
        actual = {path.name for path in TARGET.glob("*.py")}
        _, mismatch, errors = filecmp.cmpfiles(fresh, TARGET, sorted(expected), shallow=False)
        stale = sorted(actual - expected)
        if mismatch or errors or stale:
            print("bookamate/_sync/ is out of date with _async/:", file=sys.stderr)
            for name in [*mismatch, *errors, *stale]:
                print(f"  {name}", file=sys.stderr)
            print("Run: uv run python scripts/generate_sync.py", file=sys.stderr)
            return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if _sync/ is out of date")
    if parser.parse_args().check:
        return check()
    generate(TARGET)
    return 0


if __name__ == "__main__":
    sys.exit(main())
