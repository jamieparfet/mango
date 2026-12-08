# /// script
# requires-python = ">=3.13"
# ///
"""Merge Langfuse's changes into a project's copies of Langfuse files.

A copy records its source in its header, the leading comment of the file:

    // Copied from langfuse/langfuse: web/src/components/ui/x.tsx
    // (commit b7c53d5223). Changes:
    // - every difference from Langfuse's file.

A `.css` copy writes the same text in a `/* ... */` comment, an `.mdx` copy in
an MDX comment (`{/* ... */}`) and a `.md` copy in an HTML comment
(`<!-- ... -->`).

Only such a whole-file copy (one `web/` path and a commit) is merged. A header
naming several sources, a line range or a path outside `web/`, or one that
does not start `Copied from langfuse/langfuse:` (`Adapted from`, a partial
copy), is `manual`: it is listed with each source's state and never merged. A
header naming a source without a commit is `unknown-base`, listed and never
merged.

    uv run langfuse_sync.py --app FOLDER [FILE ...] [--to <sha>]
        Sync the named copies (no FILE: every copy under FOLDER's copy folders)
        to <sha> (default: the Langfuse clone's HEAD, resolved once at the start).
        Each body is three-way merged with `git merge-file --diff3`: base is
        the source at the recorded commit, theirs the source at <sha>, both
        normalized (the Radix rename, then oxfmt). A clean merge
        rewrites the header's commit to <sha>; a conflict leaves the markers in
        the body and the old commit in the header. A source Langfuse deleted or
        renamed is reported and its copy left alone.
    uv run langfuse_sync.py --app FOLDER --status [FILE ...] [--to <sha>]
        Each copy, its kind, and each source's recorded commit and state at
        <sha>: current, changed, deleted, or renamed (with its new path);
        `conflict` while the body holds conflict markers.
    uv run langfuse_sync.py --app FOLDER --diff FILE [--against base|target] [--to <sha>]
        Our differences: the copy's body against its normalized source at the
        recorded commit (base, the default) or at <sha> (target).
    uv run langfuse_sync.py --app FOLDER --resolved FILE [--to <sha>]
        After the conflict markers are removed by hand, advance the header's
        commit to <sha>. Refused while a marker remains.

`--app FOLDER` is required: the frontend folder, which holds `package.json`.
A copy of Langfuse's `web/<p>` sits at `FOLDER/<p>`, of `packages/<p>` at
`FOLDER/packages/<p>`: the script looks for copy headers under `src`,
`.storybook`, `public` and `packages` there. It formats with
`FOLDER/node_modules/.bin/oxfmt` and `FOLDER/.oxfmtrc.json`, as Langfuse does,
and stops when either is missing: a copy formatted otherwise would show every
line as a difference. It rewrites Langfuse's `@radix-ui/react-<name>` imports
to `radix-ui` ones when `FOLDER/package.json` depends on `radix-ui`.

`FOLDER/.langfuse-copies.toml` is optional. Write it only to change a default; it has two optional keys:

    clone = ".code-references/frontend/langfuse"
        The Langfuse clone. A relative path is taken from the main checkout
        (a worktree has no clone). `--langfuse PATH` overrides it. This is
        the default.
    extra_roots = ["oxlint.config.mts", "eslint-plugin-langfuse/src"]
        More folders and files, relative to FOLDER, to look for copy headers
        in. Default: none.

The clone is only read: `git show`, `git cat-file` and `git diff`, never
checkout or pull. Only the project's files named or found are written. Exit status: 0 done,
1 a copy is left in conflict (or `--resolved` refused), 2 an unknown commit, a
file that is not a copy or a failed tool.
"""

import argparse
import difflib
import json
import re
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Literal

CONFIG_NAME = ".langfuse-copies.toml"
DEFAULT_CLONE = ".code-references/frontend/langfuse"
# Under the app folder: where copies of `web/src`, `web/.storybook`,
# `web/public` and `packages` sit.
APP_ROOTS = ("src", ".storybook", "public", "packages")
SUFFIXES = {".ts", ".tsx", ".mts", ".js", ".jsx", ".cjs", ".css", ".mdx", ".md"}
# A block comment's opening and closing marks: `/* */`, MDX's `{/* */}`,
# Markdown's `<!-- -->`.
BLOCK_COMMENTS = (("{/*", "*/}"), ("/*", "*/"), ("<!--", "-->"))

# A Langfuse source path, an optional line range, an optional `(commit <sha>)`.
# A path inside a longer one (a project's own `ui/packages/...`) is not a source.
SOURCE_RE = re.compile(
    r"(?<![\w/])((?:web|packages|ee|worker)/[\w\-./\[\]@]+?"
    r"\.(?:tsx|ts|jsx|js|mts|cts|mjs|cjs|css|json|mdx|md))(?![\w]|\.\w)"
    r"(:\d[\d,\-]*)?"
    r"(?:\s*\(commit\s+([0-9a-f]{7,40})\))?"
)
# `Copied from langfuse/langfuse, commit <sha>: ...`: one commit for every path.
HEADER_COMMIT_RE = re.compile(r"langfuse/langfuse,?\s+\(?commit\s+([0-9a-f]{7,40})")
WHOLE_PREFIX = "Copied from langfuse/langfuse:"
# Any line of a diff3 conflict block: `<<<<<<<`, `|||||||`, `=======`, `>>>>>>>`.
CONFLICT_RE = re.compile(r"^(<{7}|\|{7}|={7}|>{7})( |$)", re.MULTILINE)

NAMESPACE_IMPORT_RE = re.compile(r'import (type )?\* as (\w+) from "@radix-ui/react-([\w-]+)";?')
NAMED_IMPORT_RE = re.compile(r'import (type )?\{([^}]*)\} from "@radix-ui/react-([\w-]+)";?(\n?)')
# The `@radix-ui/react-<name>` packages `radix-ui` exports from
# `radix-ui/internal` instead of its index (radix-ui 1.8.1, dist/internal.d.ts).
RADIX_INTERNAL = {
    "primitive",
    "arrow",
    "collection",
    "context",
    "dismissable-layer",
    "focus-guards",
    "focus-scope",
    "menu",
    "popper",
    "presence",
    "roving-focus",
}


class SyncError(Exception):
    """An unknown commit, a file that is not a copy or a failed tool: exit 2."""


@dataclass(frozen=True)
class Config:
    """The project's settings, read from `.langfuse-copies.toml`."""

    repo: Path
    app: Path
    clone: Path
    roots: tuple[str, ...]
    radix: bool


# Set once by `_run`; the formatter and the normalizers read it.
CONFIG: Config | None = None


@dataclass(frozen=True)
class Source:
    path: str
    commit: str  # "" when the header names none


@dataclass(frozen=True)
class SourceStatus:
    source: Source
    upstream: Literal["current", "changed", "deleted", "renamed"]
    renamed_to: str | None = None


@dataclass
class Row:
    copy: Path
    kind: Literal["whole", "manual", "unknown-base"]
    sources: list[SourceStatus]
    conflict: bool


@dataclass(frozen=True)
class Target:
    full: str
    short: str


# The project's settings


def _git_path(at: Path, flag: str) -> Path:
    done = subprocess.run(
        ["git", "-C", str(at), "rev-parse", "--path-format=absolute", flag],
        capture_output=True,
        text=True,
    )
    if done.returncode != 0:
        raise SyncError(f"{at} is not inside a git repository")
    return Path(done.stdout.strip())


def load_config(app: Path) -> Config:
    """The settings for the frontend folder `app`: its optional config file and package.json."""
    app = app.resolve()
    if not (app / "package.json").is_file():
        raise SyncError(f"{app}/package.json does not exist: --app is the frontend folder")
    path = app / CONFIG_NAME
    data: dict = {}
    if path.is_file():
        try:
            data = tomllib.loads(path.read_text())
        except tomllib.TOMLDecodeError as error:
            raise SyncError(f"{path}: {error}") from error
    unknown = set(data) - {"clone", "extra_roots"}
    if unknown:
        raise SyncError(f"{path}: unknown keys {sorted(unknown)}")
    # A worktree has no clone: a relative path is the main checkout's.
    main = _git_path(app, "--git-common-dir").parent
    clone = Path(data.get("clone", DEFAULT_CLONE))
    return Config(
        repo=_git_path(app, "--show-toplevel"),
        app=app,
        clone=clone if clone.is_absolute() else main / clone,
        roots=tuple(str(app / root) for root in (*APP_ROOTS, *data.get("extra_roots", ()))),
        radix="radix-ui" in _dependencies(app / "package.json"),
    )


def _dependencies(package_json: Path) -> dict[str, str]:
    if not package_json.is_file():
        return {}
    data = json.loads(package_json.read_text())
    return {**data.get("devDependencies", {}), **data.get("dependencies", {})}


# Headers


def _header_end(lines: list[str]) -> int:
    """The number of leading lines that make up the leading comment."""
    if not lines:
        return 0
    if lines[0].startswith("//"):
        end = 0
        while end < len(lines) and lines[end].startswith("//"):
            end += 1
        return end
    for opening, closing in BLOCK_COMMENTS:
        if lines[0].startswith(opening):
            return next((n + 1 for n, line in enumerate(lines) if closing in line), 0)
    return 0


def split_header(text: str) -> tuple[str, str]:
    """The leading comment with the blank line after it, and the body."""
    lines = text.splitlines(keepends=True)
    end = _header_end(lines)
    if end and end < len(lines) and not lines[end].strip():
        end += 1
    return "".join(lines[:end]), "".join(lines[end:])


def _prose(header: str) -> str:
    """The header's comment text on one line; a path wrapped after `/` rejoined."""
    parts: list[str] = []
    for line in header.splitlines():
        words = re.sub(r"^\s*(//|\{/\*+|/\*+|\*+/\}?|\*|<!--)\s?", "", line).rstrip()
        for _, closing in BLOCK_COMMENTS:
            words = words.removesuffix(closing)
        words = words.strip()
        if not words:
            continue
        if parts and parts[-1].endswith("/"):
            parts[-1] += words
        else:
            parts.append(words)
    return " ".join(parts)


def parse_header(
    text: str,
) -> tuple[Literal["whole", "manual"], list[Source]] | None:
    header, _ = split_header(text)
    if not header or "from langfuse/langfuse" not in _prose(header.splitlines()[0]):
        return None
    scope = _prose(header).split("Changes:")[0]
    shared = HEADER_COMMIT_RE.search(scope)
    sources: list[Source] = []
    ranged = False
    for match in SOURCE_RE.finditer(scope):
        path, line_range, commit = match.groups()
        source = Source(path, commit or (shared.group(1) if shared else ""))
        ranged = ranged or line_range is not None
        if source not in sources:
            sources.append(source)
    whole = (
        scope.startswith(WHOLE_PREFIX)
        and len(sources) == 1
        and sources[0].commit != ""
        and sources[0].path.startswith("web/")
        and not ranged
        and scope.removeprefix(WHOLE_PREFIX).lstrip().startswith(sources[0].path)
    )
    return ("whole" if whole else "manual"), sources


def rewrite_commit(header: str, old: str, new: str) -> str:
    return re.sub(rf"\b{re.escape(old)}\b", new, header)


# Normalization


def _pascal(name: str) -> str:
    return "".join(part.capitalize() for part in name.split("-"))


def _radix_module(name: str) -> str:
    return "radix-ui/internal" if name in RADIX_INTERNAL else "radix-ui"


def normalize(
    text: str, copy_path: Path, fmt: Callable[[str, Path], str], *, radix: bool = True
) -> str:
    """Langfuse's text with the project's Radix imports, formatted by `fmt`.

    Every other import is kept as Langfuse writes it: `@/src/…` and
    `@langfuse/icons` resolve to the same files in the project (its tsconfig).
    Without `radix`, the Radix imports are kept too.
    """
    if not radix:
        return fmt(text, copy_path)
    # New import lines wait behind placeholders while the uses of named
    # imports are rewritten, so a rewrite never reaches an import.
    imports: list[str] = []

    def placeholder(line: str) -> str:
        imports.append(line)
        return f"\0{len(imports) - 1}\0"

    # import * as X from "@radix-ui/react-<name>"
    #   -> import { <Name> as X } from "radix-ui"
    aliases: dict[str, str] = {}

    def namespace(match: re.Match[str]) -> str:
        type_, alias, name = match.groups()
        aliases.setdefault(name, alias)
        return placeholder(
            f'import {type_ or ""}{{ {_pascal(name)} as {alias} }} from "{_radix_module(name)}";'
        )

    text = NAMESPACE_IMPORT_RE.sub(namespace, text)

    # import { M, type T, N as L } from "@radix-ui/react-<name>"
    #   -> import { <Name> } from "radix-ui" when a member is the package's own
    #      name, as shadcn-style copies bind Slot (`import { Slot } from
    #      "radix-ui"`, `Slot.Root`); otherwise
    #      import { <Name> as <Name>Primitive } from "radix-ui"; or the alias of
    #      the file's namespace import of the package. Each use of M becomes
    #      <alias>.M, or <alias>.Root when M is the package's own name.
    # The rewrite of uses is textual: it would also rewrite a bare `Slot` (or
    # any other imported name) inside a string or a comment.
    uses: dict[str, str] = {}

    def named(match: re.Match[str]) -> str:
        statement_type, members, name, newline = match.groups()
        pascal = _pascal(name)
        reuse = name in aliases
        own_name = any(
            m.removeprefix("type ").partition(" as ")[0].strip() == pascal
            for m in members.split(",")
        )
        alias = aliases.setdefault(name, pascal if own_name else f"{pascal}Primitive")
        type_only = bool(statement_type)
        all_types = True
        for member in filter(None, (m.strip() for m in members.split(","))):
            is_type = member.startswith("type ")
            all_types = all_types and is_type
            imported, _, local = member.removeprefix("type ").partition(" as ")
            imported = imported.strip()
            exported = "Root" if imported == pascal else imported
            uses[(local or imported).strip()] = f"{alias}.{exported}"
        if reuse:
            return ""
        keyword = "type " if type_only or all_types else ""
        return (
            placeholder(
                f"import {keyword}{{ {pascal if alias == pascal else f'{pascal} as {alias}'} }} "
                f'from "{_radix_module(name)}";'
            )
            + newline
        )

    text = NAMED_IMPORT_RE.sub(named, text)
    for local, replacement in uses.items():
        text = re.sub(rf"(?<![\w$.]){re.escape(local)}(?![\w$])", replacement, text)
    text = re.sub(r"\0(\d+)\0", lambda m: imports[int(m.group(1))], text)
    return fmt(text, copy_path)


def run_formatter(text: str, copy_path: Path) -> str:
    """`text` formatted by the app's oxfmt, read from stdin.

    `--stdin-filepath` is a name with the copy's extension (oxfmt picks its
    parser by it) under no `ignorePatterns` entry, so a copy is formatted even
    where its own path is ignored.
    """
    assert CONFIG is not None
    oxfmt = CONFIG.app / "node_modules/.bin/oxfmt"
    if not oxfmt.exists() or not (CONFIG.app / ".oxfmtrc.json").is_file():
        raise SyncError(f"{oxfmt} or {CONFIG.app / '.oxfmtrc.json'} is missing: install the app")
    command = [
        str(oxfmt),
        "--config",
        ".oxfmtrc.json",
        "--disable-nested-config",
        f"--stdin-filepath=src/langfuse-sync{copy_path.suffix}",
    ]
    done = subprocess.run(command, input=text, capture_output=True, text=True, cwd=CONFIG.app)
    if done.returncode != 0:
        raise SyncError(f"oxfmt failed on {copy_path}: {done.stderr.strip()}")
    return done.stdout


# Merging


def merge(ours_body: str, base: str, theirs: str) -> tuple[str, bool]:
    with tempfile.TemporaryDirectory() as folder:
        files = []
        for name, text in (("ours", ours_body), ("base", base), ("theirs", theirs)):
            path = Path(folder) / name
            path.write_text(text)
            files.append(str(path))
        done = subprocess.run(
            ["git", "merge-file", "-p", "--diff3"]
            + ["-L", "project", "-L", "langfuse recorded", "-L", "langfuse target"]
            + files,
            capture_output=True,
            text=True,
        )
    if not 0 <= done.returncode <= 127:
        raise SyncError(f"git merge-file failed: {done.stderr.strip()}")
    return done.stdout, done.returncode > 0


# Reading the Langfuse clone


def _git(langfuse: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(langfuse), *args], capture_output=True, text=True)


@cache
def _resolve(langfuse: Path, revision: str) -> Target:
    done = _git(langfuse, "show", "-s", "--abbrev=10", "--format=%H%n%h", f"{revision}^{{commit}}")
    if done.returncode != 0:
        raise SyncError(f"commit {revision} is not in {langfuse}")
    full, short = done.stdout.split()
    return Target(full, short)


def _exists(langfuse: Path, commit: str, path: str) -> bool:
    return _git(langfuse, "cat-file", "-e", f"{commit}:{path}").returncode == 0


def _show(langfuse: Path, commit: str, path: str) -> str:
    done = _git(langfuse, "show", f"{commit}:{path}")
    if done.returncode != 0:
        raise SyncError(f"{path} is not in {langfuse} at {commit}")
    return done.stdout


@cache
def _renames(langfuse: Path, recorded: str, target: str) -> dict[str, str]:
    done = _git(langfuse, "diff", "-M", "--name-status", recorded, target)
    if done.returncode != 0:
        raise SyncError(f"git diff {recorded}..{target} failed: {done.stderr.strip()}")
    renames = {}
    for line in done.stdout.splitlines():
        fields = line.split("\t")
        if fields[0].startswith("R"):
            renames[fields[1]] = fields[2]
    return renames


def _upstream(langfuse: Path, source: Source, target: Target) -> SourceStatus:
    present = _exists(langfuse, target.full, source.path)
    if not source.commit:
        # No base to compare with: anything Langfuse has may have changed.
        return SourceStatus(source, "changed" if present else "deleted")
    recorded = _resolve(langfuse, source.commit).full
    if not _exists(langfuse, recorded, source.path):
        print(
            f"warning: {source.path} is not in Langfuse at {source.commit}",
            file=sys.stderr,
        )
    if not present:
        renamed_to = _renames(langfuse, recorded, target.full).get(source.path)
        if renamed_to:
            return SourceStatus(source, "renamed", renamed_to)
        return SourceStatus(source, "deleted")
    same = _git(langfuse, "diff", "--quiet", recorded, target.full, "--", source.path)
    return SourceStatus(source, "current" if same.returncode == 0 else "changed")


# Copies


def _normalized_source(langfuse: Path, commit: str, path: str, copy: Path) -> str:
    """Langfuse's file at `commit`, normalized as if at `copy`'s path.

    oxfmt gets the source's own extension: a `.ts` copy of a `.tsx` source
    holds no JSX, but the source may, and oxfmt parses `.ts` without JSX.
    """
    at = copy.with_suffix(Path(path).suffix)
    assert CONFIG is not None
    return normalize(
        _show(langfuse, commit, path), at, run_formatter, radix=CONFIG.radix
    )


def _row(copy: Path, langfuse: Path, target: Target) -> Row | None:
    text = copy.read_text()
    parsed = parse_header(text)
    if parsed is None:
        return None
    kind, sources = parsed
    return Row(
        copy=copy,
        kind="unknown-base" if any(not s.commit for s in sources) else kind,
        sources=[_upstream(langfuse, source, target) for source in sources],
        conflict=CONFLICT_RE.search(split_header(text)[1]) is not None,
    )


def _under(root: Path) -> list[Path]:
    """`root` itself when it is a file, else every path under it."""
    return [root] if root.is_file() else list(root.rglob("*"))


def find_copies(repo: Path, roots: tuple[str, ...]) -> list[Path]:
    return sorted(
        path
        for root in roots
        for path in _under(repo / root)
        if path.suffix in SUFFIXES
        and path.is_file()
        and "node_modules" not in path.parts
        and parse_header(path.read_text()) is not None
    )


def status(repo: Path, roots: tuple[str, ...], langfuse: Path, target: str) -> list[Row]:
    pinned = _resolve(langfuse, target)
    rows = (_row(copy, langfuse, pinned) for copy in find_copies(repo, roots))
    return [row for row in rows if row is not None]


def _name(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def _whole_row(copy: Path, langfuse: Path, target: Target) -> Row:
    row = _row(copy, langfuse, target)
    if row is None:
        raise SyncError(f"{_name(copy)} has no langfuse/langfuse header")
    return row


def _sync(copy: Path, langfuse: Path, target: Target) -> bool:
    """Merge one copy; True when it is left in conflict."""
    name = _name(copy)
    row = _whole_row(copy, langfuse, target)
    if row.kind != "whole":
        sources = ", ".join(f"{s.source.path} {s.upstream}" for s in row.sources)
        print(f"{name}: {row.kind}, not merged ({sources})")
        return False
    if row.conflict:
        print(f"{name}: conflict markers remain; resolve them, then --resolved")
        return True
    [state] = row.sources
    source = state.source
    if _resolve(langfuse, source.commit).full == target.full:
        print(f"{name}: already at {target.short}")
        return False
    if state.upstream in ("deleted", "renamed"):
        moved = f" to {state.renamed_to}" if state.renamed_to else ""
        print(f"{name}: {source.path} {state.upstream}{moved}, not merged")
        return False
    text = copy.read_text()
    header, body = split_header(text)
    merged, conflict = body, False
    if state.upstream == "changed":
        base = _normalized_source(langfuse, source.commit, source.path, copy)
        theirs = _normalized_source(langfuse, target.full, source.path, copy)
        merged, conflict = merge(body, base, theirs)
    if not conflict:
        header = rewrite_commit(header, source.commit, target.short)
    if header + merged != text:
        copy.write_text(header + merged)
    if conflict:
        print(f"{name}: conflict, header kept at {source.commit}")
    else:
        print(f"{name}: {state.upstream}, merged to {target.short}")
    return conflict


def _resolved(copy: Path, langfuse: Path, target: Target) -> int:
    row = _whole_row(copy, langfuse, target)
    if row.kind != "whole":
        raise SyncError(f"{_name(copy)} is {row.kind}; only a whole copy is merged")
    if row.conflict:
        print(f"{_name(copy)}: conflict markers remain", file=sys.stderr)
        return 1
    text = copy.read_text()
    header, body = split_header(text)
    commit = row.sources[0].source.commit
    copy.write_text(rewrite_commit(header, commit, target.short) + body)
    print(f"{_name(copy)}: header advanced to {target.short}")
    return 0


def _diff(copy: Path, langfuse: Path, target: Target, against: str) -> int:
    parsed = parse_header(copy.read_text())
    if parsed is None or len(parsed[1]) != 1 or not parsed[1][0].commit:
        raise SyncError(f"{_name(copy)} does not name one source and its commit")
    [source] = parsed[1]
    commit = source.commit if against == "base" else target.short
    other = _normalized_source(langfuse, commit, source.path, copy)
    _, body = split_header(copy.read_text())
    sys.stdout.writelines(
        difflib.unified_diff(
            other.splitlines(keepends=True),
            body.splitlines(keepends=True),
            f"langfuse/{source.path} ({commit}, normalized)",
            _name(copy),
        )
    )
    return 0


def _print_status(rows: list[Row]) -> None:
    table = [("COPY", "KIND", "SOURCE", "RECORDED", "UPSTREAM", "CONFLICT")]
    for row in rows:
        conflict = "conflict" if row.conflict else ""
        if not row.sources:
            table.append((_name(row.copy), row.kind, "-", "-", "-", conflict))
        for state in row.sources:
            upstream: str = state.upstream
            if state.renamed_to:
                upstream += f" -> {state.renamed_to}"
            recorded = state.source.commit or "(none)"
            table.append(
                (_name(row.copy), row.kind, state.source.path, recorded, upstream, conflict)
            )
    widths = [max(len(line[n]) for line in table) for n in range(5)]
    for line in table:
        cells = [cell.ljust(width) for cell, width in zip(line, widths, strict=False)]
        print("  ".join([*cells, line[5]]).rstrip())


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Merge Langfuse's changes into the project's copies of Langfuse files."
    )
    parser.add_argument("files", nargs="*", metavar="FILE")
    parser.add_argument("--to", help="the target commit (default: the clone's HEAD)")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--diff", metavar="FILE")
    parser.add_argument("--against", choices=["base", "target"], default="base")
    parser.add_argument("--resolved", metavar="FILE")
    parser.add_argument("--app", help="the frontend folder (required)")
    parser.add_argument("--langfuse", type=Path, help="the clone (default: the config's `clone`)")
    return parser.parse_args(argv)


def _run(args: argparse.Namespace) -> int:
    global CONFIG
    if args.app is None:
        raise SyncError("pass --app FOLDER, the frontend folder")
    CONFIG = load_config(Path(args.app))
    langfuse: Path = args.langfuse or CONFIG.clone
    # One target for the whole run, so a pull meanwhile mixes no commits.
    target = _resolve(langfuse, args.to or "HEAD")
    if args.diff:
        return _diff(Path(args.diff), langfuse, target, args.against)
    if args.resolved:
        return _resolved(Path(args.resolved), langfuse, target)
    copies = [Path(f) for f in args.files] or find_copies(CONFIG.repo, CONFIG.roots)
    failed = False
    if args.status:
        rows: list[Row] = []
        for copy in copies:
            try:
                rows.append(_whole_row(copy, langfuse, target))
            except SyncError as error:
                print(f"langfuse_sync.py: {error}", file=sys.stderr)
                failed = True
        _print_status(rows)
        return 2 if failed else 0
    conflicts = False
    for copy in copies:
        try:
            conflicts = _sync(copy, langfuse, target) or conflicts
        except SyncError as error:
            print(f"langfuse_sync.py: {error}", file=sys.stderr)
            failed = True
    return 2 if failed else 1 if conflicts else 0


def main(argv: list[str] | None = None) -> int:
    args = _arguments(argv)
    try:
        return _run(args)
    except SyncError as error:
        print(f"langfuse_sync.py: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
