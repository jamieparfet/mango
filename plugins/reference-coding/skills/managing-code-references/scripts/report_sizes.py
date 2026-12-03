# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///
"""Report how much space a folder of cloned repositories uses.

    uv run report_sizes.py \\
        [FOLDER] [--depth N] [--large-mb N]

Run it from anywhere inside the project's repository. FOLDER defaults to `.code-references/` in the
main checkout (a worktree has no clones of its own). It prints, in this order:

1. the total size of FOLDER and the number of files;
2. the size of each repository, largest first;
3. every file over N MB (default 100), largest first.

A repository is a folder `--depth` levels below FOLDER. The default depth is 2,
the layout `<group>/<repository>` (for example `web/flask`); use
`--depth 1` when the repositories sit directly in FOLDER. A file shallower than
that (a note in FOLDER, a file directly in a group) is summed on one extra line.

Sizes are file sizes in bytes (what `ls -l` shows), not disk blocks, so they
can differ a little from `du`. 1 KB is 1024 bytes and 1 MB is 1024 KB. A
symbolic link is never followed: a link to a file counts as its own few bytes,
and a link to a folder is not counted at all. A file with several hard links
counts once. A path that cannot be read is skipped and named on stderr; the
exit code stays 0.

The repository rule and the output layout are invented: no existing script
fit. The script uses only the standard library.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path


def default_folder() -> str:
    """The main checkout's `.code-references/`, found from the current folder."""
    proc = subprocess.run(  # noqa: S603
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        sys.exit("run this from inside the project's git repository, or pass FOLDER")
    return str(Path(proc.stdout.strip()).parent / ".code-references")


DEFAULT_DEPTH = 2
DEFAULT_LARGE_MB = 100.0
OUTSIDE_REPOS = "(files above the repository level)"
UNITS = ("B", "KB", "MB", "GB", "TB")


def format_size(size: int) -> str:
    """Return `size` bytes as text: `512 B`, `1.5 KB`, `1,234.0 TB`."""
    value = float(size)
    for unit in UNITS[:-1]:
        if value < 1024:
            return f"{int(value)} B" if unit == "B" else f"{value:,.1f} {unit}"
        value /= 1024
    return f"{value:,.1f} {UNITS[-1]}"


def warn(path: object, error: OSError) -> None:
    print(f"warning: skipped {path}: {error.strerror or error}", file=sys.stderr)


def scan(
    root: Path, depth: int, large_bytes: float
) -> tuple[dict[str, int], list[tuple[int, str]], int, int]:
    """Walk `root` once. Return (size per repository, large files, total, file count).

    A repository is the folder `depth` levels below `root`; it is listed even
    when it holds no files.
    """
    sizes: dict[str, int] = {OUTSIDE_REPOS: 0}
    large: list[tuple[int, str]] = []
    seen_inodes: set[tuple[int, int]] = set()
    total = 0
    file_count = 0

    for dirpath, dirnames, filenames in os.walk(root, onerror=lambda e: warn(e.filename, e)):
        folder = Path(dirpath)
        parts = folder.relative_to(root).parts
        if len(parts) == depth - 1:
            for name in dirnames:
                if not (folder / name).is_symlink():
                    sizes.setdefault("/".join((*parts, name)), 0)
        owner = "/".join(parts[:depth]) if len(parts) >= depth else OUTSIDE_REPOS
        for name in filenames:
            path = folder / name
            try:
                info = path.lstat()
            except OSError as error:
                warn(path, error)
                continue
            if info.st_nlink > 1:
                key = (info.st_dev, info.st_ino)
                if key in seen_inodes:
                    continue
                seen_inodes.add(key)
            sizes[owner] += info.st_size
            total += info.st_size
            file_count += 1
            if info.st_size > large_bytes:
                large.append((info.st_size, path.relative_to(root).as_posix()))

    large.sort(key=lambda item: (-item[0], item[1]))
    return sizes, large, total, file_count


def print_report(root: Path, depth: int, large_mb: float) -> None:
    sizes, large, total, file_count = scan(root, depth, large_mb * 1024 * 1024)

    print(f"Folder: {root}")
    print(f"Total:  {format_size(total)} in {file_count:,} files")

    print("\nSize of each repository, largest first")
    rows = sorted(sizes.items(), key=lambda item: (-item[1], item[0]))
    rows = [(name, size) for name, size in rows if name != OUTSIDE_REPOS or size > 0]
    for name, size in rows or [(f"(no folders {depth} levels down)", 0)]:
        print(f"  {format_size(size):>10}  {name}")

    print(f"\nFiles over {large_mb:g} MB, largest first")
    for size, path in large:
        print(f"  {format_size(size):>10}  {path}")
    if not large:
        print("  (none)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "folder",
        nargs="?",
        default=None,
        help="folder of cloned repositories (default: .code-references/ in the main checkout)",
    )
    parser.add_argument(
        "--depth",
        type=int,
        default=DEFAULT_DEPTH,
        help=f"levels below FOLDER where each repository sits (default: {DEFAULT_DEPTH})",
    )
    parser.add_argument(
        "--large-mb",
        type=float,
        default=DEFAULT_LARGE_MB,
        help=f"list files larger than this many MB (default: {DEFAULT_LARGE_MB:g})",
    )
    args = parser.parse_args()

    root = Path(args.folder if args.folder is not None else default_folder())
    if not root.is_dir():
        parser.error(f"{root} is not a folder")
    if args.depth < 1:
        parser.error("--depth must be 1 or more")
    if args.large_mb < 0:
        parser.error("--large-mb cannot be negative")
    print_report(root, args.depth, args.large_mb)


if __name__ == "__main__":
    main()
