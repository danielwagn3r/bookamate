"""Generate the sync client in ``bookamate/_sync/`` from the async core in ``_async/``.

Run ``uv run python scripts/generate_sync.py`` after changing ``_async/``. With ``--check``
it regenerates into a temporary directory and fails if the committed files differ, or if
``_sync/`` still uses async wording that unasync left in strings and comments.
"""

import argparse
import filecmp
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import unasync  # pyright: ignore[reportMissingTypeStubs]  # ships no types

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "packages/bookamate/src/bookamate"
SOURCE = PACKAGE / "_async"
TARGET = PACKAGE / "_sync"

HEADER = "# Generated from _async/ by scripts/generate_sync.py. Do not edit.\n"

REPLACEMENTS = {
    "_async": "_sync",
    "AsyncClient": "Client",
    "aclose": "close",
    "AsyncAccountClient": "AccountClient",
    "AsyncRequestLock": "RequestLock",
    "AsyncPage": "Page",
}

# unasync rewrites code tokens only, so these can survive in docstrings and comments.
# Whole words only: the header's "_async/" doesn't match, because "_" is a word character.
# Keep in step with REPLACEMENTS: every async name added there belongs here too.
ASYNC_WORDING = re.compile(
    r"\b(async|await|aclose|AsyncClient|AsyncAccountClient|AsyncRequestLock|AsyncPage|__aenter__|__aiter__|__aexit__)\b"
)


def generate(target: Path) -> None:
    """Write the sync variant of every module in ``_async/`` to ``target``.

    Subpackages are included.
    """
    target.mkdir(parents=True, exist_ok=True)
    for stale in target.rglob("*.py"):
        stale.unlink()
    rule = unasync.Rule(
        fromdir=str(SOURCE) + "/",
        todir=str(target) + "/",
        additional_replacements=REPLACEMENTS,
    )
    sources = sorted(str(path) for path in SOURCE.rglob("*.py"))
    unasync.unasync_files(sources, rules=[rule])  # pyright: ignore[reportUnknownMemberType]
    for path in target.rglob("*.py"):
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
    """Return 1 if ``_sync/`` differs from a fresh generation or still uses async wording."""
    with tempfile.TemporaryDirectory(dir=PACKAGE) as tmp:
        fresh = Path(tmp)
        generate(fresh)
        expected = {path.relative_to(fresh).as_posix() for path in fresh.rglob("*.py")}
        actual = {path.relative_to(TARGET).as_posix() for path in TARGET.rglob("*.py")}
        _, mismatch, errors = filecmp.cmpfiles(fresh, TARGET, sorted(expected), shallow=False)
        stale = sorted(actual - expected)
        if mismatch or errors or stale:
            print("bookamate/_sync/ is out of date with _async/:", file=sys.stderr)
            for name in [*mismatch, *errors, *stale]:
                print(f"  {name}", file=sys.stderr)
            print("Run: uv run python scripts/generate_sync.py", file=sys.stderr)
            return 1
    return check_wording()


def check_wording() -> int:
    """Return 1 and list each line where ``_sync/`` still uses async wording."""
    hits = [
        f"  {path.relative_to(ROOT)}:{number}: {match.group()}"
        for path in sorted(TARGET.rglob("*.py"))
        for number, line in enumerate(path.read_text().splitlines(), start=1)
        for match in ASYNC_WORDING.finditer(line)
    ]
    if hits:
        print("bookamate/_sync/ still uses async wording:", file=sys.stderr)
        print("\n".join(hits), file=sys.stderr)
        print(
            "Reword the docstring or comment in _async/ so it is true for both clients,"
            " then run: uv run python scripts/generate_sync.py",
            file=sys.stderr,
        )
        return 1
    return 0


def main() -> int:
    """Generate ``_sync/``, or with ``--check`` return 1 if it is out of date."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="fail if _sync/ is out of date or uses async wording"
    )
    if parser.parse_args().check:
        return check()
    generate(TARGET)
    return 0


if __name__ == "__main__":
    sys.exit(main())
