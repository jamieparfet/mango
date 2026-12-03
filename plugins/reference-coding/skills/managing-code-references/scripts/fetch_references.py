# /// script
# requires-python = ">=3.13"
# ///
"""Build and refresh the folder of reference clones listed in the project's manifest.

    uv run fetch_references.py --init
        Create the project's own files in `.code-references/` of the working tree that are
        missing (manifest.toml, INDEX.md, .xerjignore and surveys/, from this skill's
        templates/ folder) and the .gitignore rules below. Files that exist are kept as they
        are. Clones nothing.

    uv run fetch_references.py [NAME ...] [--no-prune] [--manifest PATH] [--dest PATH]
        Clone every repo whose folder is missing (or only the named ones) and
        remove the files the manifest's "exclude" list names. A folder that
        exists is skipped.

    uv run fetch_references.py --refresh NAME [NAME ...]
    uv run fetch_references.py --refresh-all
        Re-clone the named repos. A "snapshot" repo is cloned beside the old
        folder and replaces it only when the clone succeeded, then is pruned
        again. A "full" repo is updated with `git pull --ff-only`.

    --no-prune   Skip the "exclude" cleanups.
    --manifest   The manifest to read (default: .code-references/manifest.toml in the
                 working tree you run this in, so a branch can try manifest edits).
    --dest       Where the clones go (default: .code-references/ in the main checkout:
                 a worktree has no clones of its own).

With the default --dest it also makes sure the working tree's .gitignore has the rules that keep
the clones out of git but track the project's own files in `.code-references/` (the manifest,
INDEX.md, the surveys and .xerjignore): it appends the missing ones and says so. Commit that change.
It warns, and changes nothing, when an earlier pattern still ignores the manifest.

Run it from anywhere inside the project's repository: it finds the project from the
current folder, never from where this script is, so it works from a plugin as well. Only
--init reads a file beside the script: its templates.

Exit codes: 0 success (warnings included), 1 a repo failed, 2 a usage error.

The manifest holds only repo and group tables. A top-level value such as the old `dest = ...`
is an error.

    [group.name]                # the keys are the folder in the clones folder; the last is the name
    url = "https://github.com/owner/name.git"
    rev = "v1.2.3"              # optional tag, branch or commit; without it, the latest commit
    mode = "snapshot"           # "snapshot" (default): --depth 1; "full": --filter=blob:none
    exclude = ["docs/images", "*.webp", "assets/**/*.mp4"]

A table with a "url" is a repo; any other table is a group and is searched for repos,
to any depth ([a.b.c] is the folder a/b/c). A repo table has no child tables. A "full"
repo cannot have a "rev" or an "exclude". A "rev" is fetched with `git fetch --depth 1`,
so the upstream must allow fetching it (GitHub does, for a full commit hash too).

An "exclude" entry with a "/" is a path or glob relative to the repo root; one
without a "/" matches by name anywhere in the repo. Matching ignores case, and
nothing under .git is ever deleted. A "full" repo has no "exclude".
"""

import argparse
import os
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal, cast

Mode = Literal["snapshot", "full"]


@dataclass(frozen=True)
class Repo:
    name: str
    url: str
    folder: str
    exclude: tuple[str, ...]
    mode: Mode
    rev: str | None


REPO_FIELDS = ("url", "rev", "mode", "exclude")


def _check_exclude(name: str, pattern: str) -> None:
    parts = PurePosixPath(pattern).parts
    if not parts or PurePosixPath(pattern).is_absolute() or ".." in parts or parts[0] == ".git":
        raise SystemExit(
            f"manifest: {name}: exclude {pattern!r} must be relative, without '..', and not .git"
        )


def _walk(
    node: dict[str, object], path: tuple[str, ...]
) -> Iterator[tuple[tuple[str, ...], dict[str, object]]]:
    """Yield (keys, table) for every repo table: one that has a "url". Other tables are groups."""
    for key, value in node.items():
        if not isinstance(value, dict):
            continue
        here = (*path, key)
        if "url" not in value:
            yield from _walk(value, here)
            continue
        children = [name for name, child in value.items() if isinstance(child, dict)]
        if children:
            raise SystemExit(
                f"manifest: {'.'.join(here)} has a url, so it is a repo, "
                f"but it also has child tables {children}"
            )
        yield here, value


def load_manifest(path: Path) -> list[Repo]:
    """Read the manifest: the repos, in file order."""
    with path.open("rb") as handle:
        data = tomllib.load(handle)
    stray = [key for key, value in data.items() if not isinstance(value, dict)]
    if stray:
        raise SystemExit(
            f"manifest: top-level {stray[0]!r} is not a table; the manifest holds only "
            "repo and group tables (the clones go in .code-references/ of the main checkout)"
        )
    repos: list[Repo] = []
    seen: set[str] = set()
    for keys, entry in _walk(data, ()):
        folder = "/".join(keys)
        name = keys[-1]
        if name in seen:
            raise SystemExit(f"manifest: duplicate repo name {name!r}")
        seen.add(name)
        unknown = [field for field in entry if field not in REPO_FIELDS]
        if unknown:
            raise SystemExit(
                f"manifest: {name}: unknown field {unknown[0]!r}; allowed: {', '.join(REPO_FIELDS)}"
            )
        mode = str(entry.get("mode", "snapshot"))
        if mode not in ("snapshot", "full"):
            raise SystemExit(f"manifest: {name}: mode {mode!r} must be 'snapshot' or 'full'")
        raw_exclude = entry.get("exclude", [])
        exclude = tuple(str(pattern) for pattern in cast(list[object], raw_exclude))
        if mode == "full" and exclude:
            raise SystemExit(f"manifest: {name}: a 'full' repo cannot have an exclude list")
        rev = str(entry["rev"]) if "rev" in entry else None
        if mode == "full" and rev is not None:
            raise SystemExit(f"manifest: {name}: a 'full' repo cannot have a rev")
        for pattern in exclude:
            _check_exclude(name, pattern)
        repos.append(
            Repo(
                name=name,
                url=str(entry["url"]),
                folder=folder,
                exclude=exclude,
                mode=cast(Mode, mode),
                rev=rev,
            )
        )
    return repos


def prune(repo_dir: Path, patterns: Sequence[str]) -> list[str]:
    """Delete what each pattern matches; return the patterns that matched nothing."""
    unmatched: list[str] = []
    for pattern in patterns:
        found = (
            repo_dir.glob(pattern, case_sensitive=False)
            if "/" in pattern
            else repo_dir.rglob(pattern, case_sensitive=False)
        )
        matched = False
        for path in sorted(found):
            if ".git" in path.relative_to(repo_dir).parts:
                continue
            matched = True
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            elif path.exists() or path.is_symlink():
                path.unlink()
        if not matched:
            unmatched.append(pattern)
    return unmatched


MAX_PARALLEL_CLONES = 6


@dataclass(frozen=True)
class Outcome:
    lines: tuple[str, ...]
    ok: bool


def _git(args: Sequence[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=False)


def _last_line(proc: subprocess.CompletedProcess[str]) -> str:
    lines = (proc.stderr or proc.stdout).strip().splitlines()
    return lines[-1] if lines else f"git exited with {proc.returncode}"


def _size_mb(folder: Path) -> str:
    total = 0
    for root, _dirs, files in os.walk(folder):
        for name in files:
            try:
                total += (Path(root) / name).lstat().st_size
            except OSError:
                continue
    return f"{total / 1_000_000:.1f} MB"


def _clone(repo: Repo, target: Path) -> subprocess.CompletedProcess[str]:
    if repo.rev is not None:
        # git clone --depth 1 cannot take a commit hash, so fetch the rev into an empty repo.
        steps = (
            ["init", "--quiet", str(target)],
            ["-C", str(target), "remote", "add", "origin", repo.url],
            ["-C", str(target), "fetch", "--quiet", "--depth", "1", "origin", repo.rev],
            ["-C", str(target), "checkout", "--quiet", "FETCH_HEAD"],
        )
        proc = subprocess.CompletedProcess([], 0, "", "")
        for step in steps:
            proc = _git(step)
            if proc.returncode != 0:
                break
        return proc
    options = (
        ["--depth", "1", "--single-branch"] if repo.mode == "snapshot" else ["--filter=blob:none"]
    )
    return _git(["clone", "--quiet", *options, repo.url, str(target)])


def _process(repo: Repo, dest: Path, *, refresh: bool, no_prune: bool) -> Outcome:
    target = dest / repo.folder
    exists = target.exists()
    if exists and not refresh:
        return Outcome((f"skipped {repo.folder} (exists)",), ok=True)
    if exists and repo.mode == "full":
        proc = _git(["-C", str(target), "pull", "--ff-only", "--quiet"])
        if proc.returncode != 0:
            return Outcome((f"FAILED {repo.folder}: {_last_line(proc)}",), ok=False)
        return Outcome((f"pulled {repo.folder}",), ok=True)
    fetching = target.with_name(target.name + ".fetching")
    if fetching.exists():
        shutil.rmtree(fetching)
    target.parent.mkdir(parents=True, exist_ok=True)
    proc = _clone(repo, fetching)
    if proc.returncode != 0:
        shutil.rmtree(fetching, ignore_errors=True)
        return Outcome((f"FAILED {repo.folder}: {_last_line(proc)}",), ok=False)
    if exists:
        shutil.rmtree(target)
    fetching.rename(target)
    lines = (
        []
        if no_prune
        else [f"WARN: {repo.name}: {pattern} not found" for pattern in prune(target, repo.exclude)]
    )
    verb = "refreshed" if exists else "cloned"
    suffix = " (not pruned)" if no_prune else ""
    lines.append(f"{verb} {repo.folder} {_size_mb(target)}{suffix}")
    return Outcome(tuple(lines), ok=True)


def _git_path(*args: str) -> Path:
    """A path git prints for the current folder; stop with a message outside a repository."""
    proc = _git(["rev-parse", "--path-format=absolute", *args])
    if proc.returncode != 0:
        raise SystemExit("run this from inside the project's git repository")
    return Path(proc.stdout.strip())


def _default_manifest() -> Path:
    return _git_path("--show-toplevel") / ".code-references" / "manifest.toml"


def _default_dest() -> Path:
    """The main checkout's `.code-references/`, also when this runs in a worktree."""
    return _git_path("--git-common-dir").parent / ".code-references"


GITIGNORE_COMMENT = (
    "# .code-references: the clones are not tracked; the project's own files in it are"
)
GITIGNORE_STAR = ".code-references/*"
GITIGNORE_RULES = (
    GITIGNORE_STAR,
    "!.code-references/.xerjignore",
    "!.code-references/manifest.toml",
    "!.code-references/INDEX.md",
    "!.code-references/surveys/",
)


def ensure_gitignore(top: Path) -> list[str]:
    """Append the missing `.code-references/` rules to `top`/.gitignore; return those added.

    A negation only works after the `.code-references/*` line, so when that line is missing
    the negations already there are dropped and all the rules are appended in order.
    """
    path = top / ".gitignore"
    lines = path.read_text().splitlines() if path.exists() else []
    present = {line.strip() for line in lines}
    missing = [rule for rule in GITIGNORE_RULES if rule not in present]
    if not missing:
        return []
    if GITIGNORE_STAR in missing:
        lines = [line for line in lines if line.strip() not in GITIGNORE_RULES]
        missing = list(GITIGNORE_RULES)
    if lines and lines[-1].strip():
        lines.append("")
    if not any(line.strip() == GITIGNORE_COMMENT for line in lines):
        lines.append(GITIGNORE_COMMENT)
    lines.extend(missing)
    path.write_text("\n".join(lines) + "\n")
    return missing


TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
# Each template file and the name it gets in `.code-references/`. The xerj ignore file is stored
# without its leading dot, so no harness skips it as a hidden file when it copies the plugin.
INIT_FILES = (
    ("manifest.toml", "manifest.toml"),
    ("INDEX.md", "INDEX.md"),
    ("xerjignore", ".xerjignore"),
)


def init(top: Path) -> list[str]:
    """Create the missing project files in `top`/.code-references/; return those created.

    `surveys/` gets a `.gitkeep`, because git does not track an empty folder.
    """
    folder = top / ".code-references"
    folder.mkdir(exist_ok=True)
    created: list[str] = []
    for template, name in INIT_FILES:
        target = folder / name
        if not target.exists():
            shutil.copyfile(TEMPLATES / template, target)
            created.append(name)
    surveys = folder / "surveys"
    if not surveys.exists():
        surveys.mkdir()
        (surveys / ".gitkeep").touch()
        created.append("surveys/")
    return created


def _ignored_by(top: Path, relative: str) -> str | None:
    """The `.gitignore` line that ignores `relative`, or None when git does not ignore it.

    `check-ignore --verbose` also exits 0 for a matching negation, so `-q` decides first.
    """
    if _git(["-C", str(top), "check-ignore", "-q", relative]).returncode != 0:
        return None
    proc = _git(["-C", str(top), "check-ignore", "--verbose", relative])
    return proc.stdout.strip() or relative


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and refresh the reference clones.")
    parser.add_argument("--init", action="store_true", help="create the project's own files")
    parser.add_argument("names", nargs="*", help="repo names (default: all)")
    parser.add_argument("--refresh", action="store_true", help="re-clone the named repos")
    parser.add_argument("--refresh-all", action="store_true", help="re-clone every repo")
    parser.add_argument("--no-prune", action="store_true", help="skip the exclude cleanups")
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--dest", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.init:
        if args.names or args.refresh or args.refresh_all or args.manifest or args.dest:
            print("--init takes no other arguments", file=sys.stderr)
            return 2
        top = _git_path("--show-toplevel")
        created = init(top)
        added = ensure_gitignore(top)
        folder = top / ".code-references"
        print(f"created in {folder}: {', '.join(created)}" if created else f"{folder} is complete")
        if added:
            print(f"added to {top / '.gitignore'}: {', '.join(added)}")
        if created or added:
            print("Fill in INDEX.md, add repos to manifest.toml, then commit them.")
        return 0

    manifest = args.manifest if args.manifest is not None else _default_manifest()
    if not manifest.exists():
        print(f"no manifest at {manifest}: run with --init first", file=sys.stderr)
        return 2
    repos = load_manifest(manifest)
    valid = [repo.name for repo in repos]
    unknown = [name for name in args.names if name not in valid]
    if unknown:
        print(f"unknown repo: {unknown[0]}; valid: {', '.join(valid)}", file=sys.stderr)
        return 2
    if args.refresh and not args.names and not args.refresh_all:
        print("--refresh needs repo names; use --refresh-all for every repo", file=sys.stderr)
        return 2
    selected = [repo for repo in repos if not args.names or repo.name in args.names]
    refresh = args.refresh or args.refresh_all
    dest = args.dest if args.dest is not None else _default_dest()
    if args.dest is None:
        top = _git_path("--show-toplevel")
        added = ensure_gitignore(top)
        if added:
            print(f"added to {top / '.gitignore'} (commit it): {', '.join(added)}")
        ignored = _ignored_by(top, ".code-references/manifest.toml")
        if ignored:
            print(
                f"WARN: .code-references/manifest.toml is still ignored by: {ignored}. "
                "Remove that pattern, or the manifest will not be tracked.",
                file=sys.stderr,
            )

    all_ok = True
    with ThreadPoolExecutor(max_workers=MAX_PARALLEL_CLONES) as pool:
        futures = [
            pool.submit(_process, repo, dest, refresh=refresh, no_prune=args.no_prune)
            for repo in selected
        ]
        for future in as_completed(futures):
            outcome = future.result()
            print("\n".join(outcome.lines), flush=True)
            all_ok = all_ok and outcome.ok
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
