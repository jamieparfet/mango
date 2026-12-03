import importlib.util
import subprocess
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = (
    Path(__file__).parents[1] / "skills/copying-from-langfuse/scripts/langfuse_sync.py"
)
SOURCE = "web/src/components/ui/x.tsx"
LINES = [f"export const line{n} = {n};" for n in range(1, 9)]


@pytest.fixture
def script(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    spec = importlib.util.spec_from_file_location("langfuse_sync", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # No test runs oxfmt: formatting is the identity.
    monkeypatch.setattr(module, "run_formatter", identity)
    return module


def identity(text: str, copy_path: Path) -> str:
    return text


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


class Langfuse:
    """A throwaway git repository standing in for the Langfuse clone."""

    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir()
        git(root, "init", "-q", "-b", "main")
        git(root, "config", "user.email", "test@example.com")
        git(root, "config", "user.name", "test")

    def commit(self, files: dict[str, str | None]) -> str:
        for path, text in files.items():
            target = self.root / path
            if text is None:
                git(self.root, "rm", "-q", path)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
            git(self.root, "add", path)
        git(self.root, "commit", "-q", "-m", "change")
        return git(self.root, "rev-parse", "HEAD")

    def rename(self, old: str, new: str) -> str:
        (self.root / new).parent.mkdir(parents=True, exist_ok=True)
        git(self.root, "mv", old, new)
        git(self.root, "commit", "-q", "-m", "rename")
        return git(self.root, "rev-parse", "HEAD")


def text_of(lines: list[str]) -> str:
    return "\n".join(lines) + "\n"


def replaced(lines: list[str], index: int, line: str) -> list[str]:
    return [line if n == index else old for n, old in enumerate(lines)]


def header(commit: str, path: str = SOURCE) -> str:
    return (
        f"// Copied from langfuse/langfuse: {path}\n"
        f"// (commit {commit[:10]}). Changes:\n"
        "// - line 2 is ours.\n"
    )


@pytest.fixture
def langfuse(tmp_path: Path) -> Langfuse:
    return Langfuse(tmp_path / "langfuse")


EXTRA = ["oxlint.config.mts", "eslint-plugin-langfuse/src"]


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "project"
    (root / "ui/src/components/ui").mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    (root / "ui/package.json").write_text(
        '{"dependencies": {"react": "19", "radix-ui": "1"}}\n'
    )
    (root / "ui/.langfuse-copies.toml").write_text(
        'extra_roots = ["oxlint.config.mts", "eslint-plugin-langfuse/src"]\n'
    )
    monkeypatch.chdir(root)
    return root


def status(script: ModuleType, repo: Path, langfuse: Langfuse, target: str) -> list:
    return script.status(repo, script.load_config(repo / "ui").roots, langfuse.root, target)


def copy_path(repo: Path) -> Path:
    return repo / "ui/src/components/ui/x.tsx"


def repo_app() -> Path:
    return Path.cwd() / "ui"


def run(script: ModuleType, langfuse: Langfuse, *args: str) -> int:
    code: int = script.main([*args, "--app", str(repo_app()), "--langfuse", str(langfuse.root)])
    return code


def test_parse_header_whole_copy_wrapped_path(script: ModuleType) -> None:
    text = (
        "// Copied from langfuse/langfuse:\n"
        "// web/src/components/ui/x.tsx (commit abc1234). Changes: ...\n"
        "import x from 'y';\n"
    )

    assert script.parse_header(text) == (
        "whole",
        [script.Source("web/src/components/ui/x.tsx", "abc1234")],
    )


def test_parse_header_skips_a_copy_path_ending_in_a_langfuse_one(script: ModuleType) -> None:
    text = (
        "// Copied from langfuse/langfuse: packages/icons/src/create-icon.tsx\n"
        "// (commit abc1234), which `ui/packages/icons/scripts/generate.cjs` uses.\n"
        "export {};\n"
    )

    assert script.parse_header(text) == (
        "manual",
        [script.Source("packages/icons/src/create-icon.tsx", "abc1234")],
    )


def test_parse_header_returns_none_for_non_copy(script: ModuleType) -> None:
    assert script.parse_header("// A component of our own.\nexport {};\n") is None
    assert script.parse_header('import * as React from "react";\n') is None


def test_status_lists_multi_source_copy_as_manual(
    script: ModuleType, langfuse: Langfuse, repo: Path
) -> None:
    other = "web/src/components/ui/z.tsx"
    first = langfuse.commit({SOURCE: text_of(LINES), other: text_of(LINES)})
    second = langfuse.commit({SOURCE: text_of(replaced(LINES, 4, "changed();"))})
    copy_path(repo).write_text(
        f"// Adapted from langfuse/langfuse: {SOURCE} (commit {first[:10]})\n"
        f"// and {other} (commit {first[:10]}).\n" + text_of(LINES)
    )

    [row] = status(script, repo, langfuse, second)

    assert row.kind == "manual"
    assert [(s.source.path, s.upstream) for s in row.sources] == [
        (SOURCE, "changed"),
        (other, "current"),
    ]


def test_status_reports_rename_destination(
    script: ModuleType, langfuse: Langfuse, repo: Path
) -> None:
    first = langfuse.commit({SOURCE: text_of(LINES)})
    second = langfuse.rename(SOURCE, "web/src/components/ui/y.tsx")
    copy = copy_path(repo)
    copy.write_text(header(first) + text_of(LINES))
    before = copy.read_bytes()

    [row] = status(script, repo, langfuse, second)
    assert run(script, langfuse, str(copy), "--to", second) == 0

    [source] = row.sources
    assert source.upstream == "renamed"
    assert source.renamed_to == "web/src/components/ui/y.tsx"
    assert copy.read_bytes() == before


def test_unknown_base_is_listed_and_untouched(
    script: ModuleType, langfuse: Langfuse, repo: Path
) -> None:
    langfuse.commit({SOURCE: text_of(LINES)})
    second = langfuse.commit({SOURCE: text_of(replaced(LINES, 4, "changed();"))})
    copy = copy_path(repo)
    copy.write_text(f"// Adapted from langfuse/langfuse: {SOURCE}.\n" + text_of(LINES))
    before = copy.read_bytes()

    [row] = status(script, repo, langfuse, second)
    run(script, langfuse, str(copy), "--to", second)

    assert row.kind == "unknown-base"
    assert copy.read_bytes() == before


def test_normalize_renames(script: ModuleType) -> None:
    text = (
        '"use client";\n'
        "/* eslint-disable x */\n"
        'import { Button } from "@/src/components/ui/button";\n'
        'import { cn } from "@/src/utils/tailwind";\n'
        'import { Check } from "@langfuse/icons";\n'
        'import * as PopoverPrimitive from "@radix-ui/react-popover";\n'
        'import type * as LabelPrimitive from "@radix-ui/react-label";\n'
        'import { Slot } from "@radix-ui/react-slot";\n'
        'import { DismissableLayer } from "@radix-ui/react-dismissable-layer";\n'
        'import { DialogTitle, type DialogProps } from "@radix-ui/react-dialog";\n'
        "const Comp = asChild ? Slot : 'button';\n"
        "const el = <Slot className={cn()}><Check /></Slot>;\n"
        "const layer = <DismissableLayer onEscapeKeyDown={close} />;\n"
        "const title = <DialogTitle />;\n"
        "type P = DialogProps & LabelPrimitive.LabelProps;\n"
    )
    seen: list[Path] = []

    def fmt(text: str, copy_path: Path) -> str:
        seen.append(copy_path)
        return text

    result = script.normalize(text, Path("ui/src/components/ui/x.tsx"), fmt)

    assert result == (
        '"use client";\n'
        "/* eslint-disable x */\n"
        'import { Button } from "@/src/components/ui/button";\n'
        'import { cn } from "@/src/utils/tailwind";\n'
        'import { Check } from "@langfuse/icons";\n'
        'import { Popover as PopoverPrimitive } from "radix-ui";\n'
        'import type { Label as LabelPrimitive } from "radix-ui";\n'
        'import { Slot } from "radix-ui";\n'
        'import { DismissableLayer } from "radix-ui/internal";\n'
        'import { Dialog as DialogPrimitive } from "radix-ui";\n'
        "const Comp = asChild ? Slot.Root : 'button';\n"
        "const el = <Slot.Root className={cn()}><Check /></Slot.Root>;\n"
        "const layer = <DismissableLayer.Root onEscapeKeyDown={close} />;\n"
        "const title = <DialogPrimitive.DialogTitle />;\n"
        "type P = DialogPrimitive.DialogProps & LabelPrimitive.LabelProps;\n"
    )
    assert seen == [Path("ui/src/components/ui/x.tsx")]


def test_normalize_reuses_a_namespace_import_of_the_same_package(
    script: ModuleType,
) -> None:
    text = (
        'import * as SheetPrimitive from "@radix-ui/react-dialog";\n'
        'import { DialogTrigger } from "@radix-ui/react-dialog";\n'
        "const t = <DialogTrigger />;\n"
    )

    assert script.normalize(text, Path("x.tsx"), identity) == (
        'import { Dialog as SheetPrimitive } from "radix-ui";\n'
        "const t = <SheetPrimitive.DialogTrigger />;\n"
    )


def test_sync_carries_our_change_and_takes_theirs(
    script: ModuleType, langfuse: Langfuse, repo: Path
) -> None:
    first = langfuse.commit({SOURCE: text_of(LINES)})
    second = langfuse.commit({SOURCE: text_of(replaced(LINES, 4, "theirs();"))})
    copy = copy_path(repo)
    copy.write_text(header(first) + text_of(replaced(LINES, 1, "ours();")))

    assert run(script, langfuse, str(copy), "--to", second) == 0

    assert copy.read_text() == header(second) + text_of(
        replaced(replaced(LINES, 1, "ours();"), 4, "theirs();")
    )


def conflicted(script: ModuleType, langfuse: Langfuse, repo: Path) -> tuple[Path, str, str]:
    first = langfuse.commit({SOURCE: text_of(LINES)})
    second = langfuse.commit({SOURCE: text_of(replaced(LINES, 1, "theirs();"))})
    copy = copy_path(repo)
    copy.write_text(header(first) + text_of(replaced(LINES, 1, "ours();")))
    return copy, first, second


def test_conflict_keeps_old_commit_and_status_shows_conflict(
    script: ModuleType, langfuse: Langfuse, repo: Path
) -> None:
    copy, first, second = conflicted(script, langfuse, repo)

    code = run(script, langfuse, str(copy), "--to", second)

    text = copy.read_text()
    assert code == 1
    assert text.startswith(header(first))
    assert "<<<<<<<" in text
    assert "ours();" in text and "theirs();" in text
    [row] = status(script, repo, langfuse, second)
    assert row.conflict is True


def test_first_line_insertion_does_not_touch_header(
    script: ModuleType, langfuse: Langfuse, repo: Path
) -> None:
    first = langfuse.commit({SOURCE: text_of(LINES)})
    second = langfuse.commit({SOURCE: text_of(["inserted();", *LINES])})
    copy = copy_path(repo)
    copy.write_text(header(first) + text_of(replaced(LINES, 4, "ours();")))

    assert run(script, langfuse, str(copy), "--to", second) == 0

    assert copy.read_text() == header(second) + text_of(
        ["inserted();", *replaced(LINES, 4, "ours();")]
    )


def test_resolved_advances_header_and_second_sync_is_no_op(
    script: ModuleType, langfuse: Langfuse, repo: Path
) -> None:
    copy, first, second = conflicted(script, langfuse, repo)
    run(script, langfuse, str(copy), "--to", second)
    assert run(script, langfuse, "--resolved", str(copy), "--to", second) == 1
    assert copy.read_text().startswith(header(first))

    copy.write_text(header(first) + text_of(replaced(LINES, 1, "both();")))
    assert run(script, langfuse, "--resolved", str(copy), "--to", second) == 0
    resolved = copy.read_bytes()
    assert run(script, langfuse, str(copy), "--to", second) == 0

    assert resolved.decode() == header(second) + text_of(replaced(LINES, 1, "both();"))
    assert copy.read_bytes() == resolved


def test_sync_to_recorded_commit_is_a_no_op(
    script: ModuleType, langfuse: Langfuse, repo: Path
) -> None:
    first = langfuse.commit({SOURCE: text_of(LINES)})
    langfuse.commit({SOURCE: text_of(replaced(LINES, 4, "theirs();"))})
    copy = copy_path(repo)
    copy.write_text(header(first) + text_of(replaced(LINES, 1, "ours();")))
    before = copy.read_bytes()

    assert run(script, langfuse, str(copy), "--to", first) == 0

    assert copy.read_bytes() == before


def test_pristine_copy_has_empty_diff(
    script: ModuleType,
    langfuse: Langfuse,
    repo: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    first = langfuse.commit(
        {SOURCE: 'import { cn } from "@/src/utils/tailwind";\n' + text_of(LINES)}
    )
    copy = copy_path(repo)
    copy.write_text(
        header(first) + "\n" + 'import { cn } from "@/src/utils/tailwind";\n' + text_of(LINES)
    )

    assert run(script, langfuse, "--diff", str(copy), "--to", first) == 0

    assert capsys.readouterr().out == ""


def test_sync_reports_deleted_source_and_leaves_copy(
    script: ModuleType,
    langfuse: Langfuse,
    repo: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    first = langfuse.commit({SOURCE: text_of(LINES)})
    second = langfuse.commit({SOURCE: None, "web/src/other.tsx": "x\n"})
    copy = copy_path(repo)
    copy.write_text(header(first) + text_of(LINES))
    before = copy.read_bytes()

    run(script, langfuse, str(copy), "--to", second)

    assert "deleted" in capsys.readouterr().out
    [row] = status(script, repo, langfuse, second)
    assert [s.upstream for s in row.sources] == ["deleted"]
    assert copy.read_bytes() == before


def test_unknown_target_sha_exits_before_writing(
    script: ModuleType,
    langfuse: Langfuse,
    repo: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    first = langfuse.commit({SOURCE: text_of(LINES)})
    copy = copy_path(repo)
    copy.write_text(header(first) + text_of(LINES))
    before = copy.read_bytes()

    code = run(script, langfuse, str(copy), "--to", "deadbeef")

    assert code != 0
    assert "deadbeef" in capsys.readouterr().err
    assert copy.read_bytes() == before


def test_diff_prints_our_differences(
    script: ModuleType,
    langfuse: Langfuse,
    repo: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    first = langfuse.commit({SOURCE: text_of(LINES)})
    second = langfuse.commit({SOURCE: text_of(replaced(LINES, 4, "theirs();"))})
    copy = copy_path(repo)
    copy.write_text(header(first) + text_of(replaced(LINES, 1, "ours();")))

    assert run(script, langfuse, "--diff", str(copy), "--to", second) == 0
    out = capsys.readouterr().out
    assert "-export const line2 = 2;\n+ours();\n" in out
    assert "theirs();" not in out

    assert run(script, langfuse, "--diff", str(copy), "--against", "target", "--to", second) == 0
    out = capsys.readouterr().out
    assert "-export const line2 = 2;\n+ours();\n" in out
    assert "-theirs();\n+export const line5 = 5;\n" in out


@pytest.mark.parametrize("marker", ["||||||| langfuse recorded", "======="])
def test_resolved_refuses_a_leftover_diff3_marker(
    script: ModuleType, langfuse: Langfuse, repo: Path, marker: str
) -> None:
    copy, first, second = conflicted(script, langfuse, repo)
    copy.write_text(header(first) + text_of([*replaced(LINES, 1, "both();"), marker]))
    before = copy.read_bytes()

    assert run(script, langfuse, "--resolved", str(copy), "--to", second) == 1

    assert copy.read_bytes() == before
    [row] = status(script, repo, langfuse, second)
    assert row.conflict is True


def test_langfuse_text_is_formatted_with_the_source_extension(
    script: ModuleType,
    langfuse: Langfuse,
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = langfuse.commit({SOURCE: text_of(LINES)})
    second = langfuse.commit({SOURCE: text_of(replaced(LINES, 4, "theirs();"))})
    copy = repo / "ui/src/components/ui/x.ts"
    copy.write_text(header(first) + text_of(replaced(LINES, 1, "ours();")))
    seen: list[Path] = []

    def fmt(text: str, copy_path: Path) -> str:
        seen.append(copy_path)
        return text

    monkeypatch.setattr(script, "run_formatter", fmt)

    assert run(script, langfuse, "--diff", str(copy), "--to", second) == 0
    assert run(script, langfuse, str(copy), "--to", second) == 0

    assert seen == [copy.with_suffix(".tsx")] * 3
    assert copy.read_text() == header(second) + text_of(
        replaced(replaced(LINES, 1, "ours();"), 4, "theirs();")
    )


def test_split_header_and_rewrite_commit(script: ModuleType) -> None:
    head = "// Copied from langfuse/langfuse: a.tsx\n// (commit abc1234). Changes.\n"

    assert script.split_header(head + "\nbody\n") == (head + "\n", "body\n")
    assert script.split_header(head + "body\n") == (head, "body\n")
    assert script.rewrite_commit(head, "abc1234", "def5678") == head.replace("abc1234", "def5678")


def test_status_finds_storybook_copies(script: ModuleType, langfuse: Langfuse, repo: Path) -> None:
    source = "web/.storybook/docs/ThemeTokens/ThemeTokens.stories.tsx"
    first = langfuse.commit({source: text_of(LINES)})
    copy = repo / "ui/.storybook/docs/ThemeTokens/ThemeTokens.stories.tsx"
    copy.parent.mkdir(parents=True)
    copy.write_text(header(first, source) + text_of(LINES))

    [row] = status(script, repo, langfuse, first)

    assert row.copy == copy
    assert [(s.source.path, s.upstream) for s in row.sources] == [(source, "current")]


def test_status_reads_an_mdx_header(script: ModuleType, langfuse: Langfuse, repo: Path) -> None:
    source = "web/src/components/design-system/Badge/Badge.mdx"
    body = "# Badge\n\nA status label.\n"
    first = langfuse.commit({source: body})
    second = langfuse.commit({source: body + "\nMore.\n"})
    copy = repo / "ui/src/components/design-system/Badge/Badge.mdx"
    copy.parent.mkdir(parents=True)
    copy.write_text(
        "{/* Copied from langfuse/langfuse:\n"
        f"    {source} (commit {first[:10]}). Changes: none. */}}\n\n" + body
    )

    [row] = status(script, repo, langfuse, second)

    assert row.kind == "whole"
    assert [(s.source.path, s.source.commit, s.upstream) for s in row.sources] == [
        (source, first[:10], "changed")
    ]
    assert script.split_header(copy.read_text())[1] == body


def test_status_reads_a_markdown_header(script: ModuleType, langfuse: Langfuse, repo: Path) -> None:
    source = "web/src/features/app-shell/README.md"
    body = "# App shell\n\nThe sidebar.\n"
    first = langfuse.commit({source: body})
    second = langfuse.commit({source: body + "\nMore.\n"})
    copy = repo / "ui/src/features/app-shell/README.md"
    copy.parent.mkdir(parents=True)
    copy.write_text(
        f"<!-- Copied from langfuse/langfuse: {source}\n"
        f"(commit {first[:10]}). Changes: none. -->\n\n" + body
    )

    [row] = status(script, repo, langfuse, second)

    assert row.kind == "whole"
    assert [(s.source.path, s.source.commit, s.upstream) for s in row.sources] == [
        (source, first[:10], "changed")
    ]
    assert script.split_header(copy.read_text())[1] == body


def test_status_finds_public_copies(script: ModuleType, langfuse: Langfuse, repo: Path) -> None:
    source = "web/public/fonts/README.md"
    body = "# Fonts\n\nSelf-hosted.\n"
    first = langfuse.commit({source: body})
    copy = repo / "ui/public/fonts/README.md"
    copy.parent.mkdir(parents=True)
    copy.write_text(
        f"<!-- Copied from langfuse/langfuse: {source}\n"
        f"(commit {first[:10]}). Changes: none. -->\n\n" + body
    )
    (copy.parent / "Face.woff2").write_bytes(b"wOF2\xff\xfe\x00")

    [row] = status(script, repo, langfuse, first)

    assert row.copy == copy
    assert [(s.source.path, s.upstream) for s in row.sources] == [(source, "current")]


def test_status_finds_package_script_copies(
    script: ModuleType, langfuse: Langfuse, repo: Path
) -> None:
    source = "packages/icons/scripts/generate.cjs"
    body = "module.exports = {};\n"
    first = langfuse.commit({source: body})
    copy = repo / "ui/packages/icons/scripts/generate.cjs"
    copy.parent.mkdir(parents=True)
    copy.write_text(
        f"// Copied from langfuse/langfuse: {source}\n// (commit {first[:10]}). Changes: none.\n\n"
        + body
    )

    [row] = status(script, repo, langfuse, first)

    assert row.copy == copy
    assert [(s.source.path, s.upstream) for s in row.sources] == [(source, "current")]


def copy_at(repo: Path, path: str, source: str, commit: str, body: str) -> Path:
    copy = repo / path
    copy.parent.mkdir(parents=True, exist_ok=True)
    copy.write_text(header(commit, source) + body)
    return copy


def test_status_finds_tooling_copies(
    script: ModuleType,
    langfuse: Langfuse,
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    sources = {
        "ui/oxlint.config.mts": "web/oxlint.config.mts",
        "ui/packages/config-oxlint/next.js": "packages/config-oxlint/next.js",
        "ui/eslint-plugin-langfuse/src/rules/no-null-render.ts": (
            "packages/eslint-plugin/src/rules/no-null-render.ts"
        ),
    }
    first = langfuse.commit({source: text_of(LINES) for source in sources.values()})
    for path, source in sources.items():
        copy_at(repo, path, source, first, text_of(LINES))

    assert run(script, langfuse, "--status", "--to", first) == 0

    out = capsys.readouterr().out
    for path, source in sources.items():
        assert path in out
        assert source in out


def test_sync_merges_changed_oxlint_config(
    script: ModuleType,
    langfuse: Langfuse,
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = "web/oxlint.config.mts"
    first = langfuse.commit({source: text_of(LINES)})
    second = langfuse.commit({source: text_of(replaced(LINES, 4, "theirs();"))})
    copy = copy_at(
        repo, "ui/oxlint.config.mts", source, first, text_of(replaced(LINES, 1, "ours();"))
    )

    assert run(script, langfuse, "--to", second) == 0

    assert copy.read_text() == header(second, source) + text_of(
        replaced(replaced(LINES, 1, "ours();"), 4, "theirs();")
    )


def test_status_lists_packages_sources_as_manual(
    script: ModuleType, langfuse: Langfuse, repo: Path
) -> None:
    sources = {
        "ui/packages/config-oxlint/next.js": "packages/config-oxlint/next.js",
        "ui/eslint-plugin-langfuse/src/index.ts": "packages/eslint-plugin/src/index.ts",
    }
    first = langfuse.commit({source: text_of(LINES) for source in sources.values()})
    for path, source in sources.items():
        copy_at(repo, path, source, first, text_of(LINES))

    rows = status(script, repo, langfuse, first)

    assert [(row.copy, row.kind, [s.source.path for s in row.sources]) for row in rows] == [
        (repo / path, "manual", [source]) for path, source in sorted(sources.items())
    ]


def test_status_shows_a_changed_lint_manifest(
    script: ModuleType,
    langfuse: Langfuse,
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # A JSON manifest holds no comment, so it is recorded in a companion copy's header.
    copies = {
        "ui/packages/config-oxlint/next.js": "packages/config-oxlint/package.json",
        "ui/eslint-plugin-langfuse/src/index.ts": "packages/eslint-plugin/package.json",
    }
    mains = {
        "ui/packages/config-oxlint/next.js": "packages/config-oxlint/next.js",
        "ui/eslint-plugin-langfuse/src/index.ts": "packages/eslint-plugin/src/index.ts",
    }
    headers = {
        path: (
            f"// Copied from langfuse/langfuse: {mains[path]}\n"
            f"// (commit abc1234567); package.json, beside it, is a copy of\n"
            f"// {manifest} (commit abc1234567). Changes: none.\n\n"
        )
        for path, manifest in copies.items()
    }
    recorded = {
        source.commit for text in headers.values() for source in script.parse_header(text)[1]
    }
    first = langfuse.commit(
        {
            source.path: "{}\n"
            for text in headers.values()
            for source in script.parse_header(text)[1]
        }
    )
    second = langfuse.commit({manifest: '{"version": "2"}\n' for manifest in copies.values()})
    for path, text in headers.items():
        copy = repo / path
        copy.parent.mkdir(parents=True, exist_ok=True)
        for commit in recorded:
            text = script.rewrite_commit(text, commit, first[:10])
        copy.write_text(text + "export {};\n")

    assert run(script, langfuse, "--status", "--to", second) == 0

    out = capsys.readouterr().out
    for path, manifest in copies.items():
        [line] = [line for line in out.splitlines() if manifest in line]
        assert line.split()[0] == path
        assert "manual" in line and line.split()[-1] == "changed"


def test_app_is_required_and_must_hold_a_package_json(script: ModuleType, repo: Path) -> None:
    assert script.main(["--status"]) == 2
    assert script.main(["--app", str(repo / "nowhere"), "--status"]) == 2


def test_config_derives_roots_and_the_radix_rename_from_the_app(
    script: ModuleType, repo: Path
) -> None:
    app = repo / "ui"
    config = script.load_config(app)

    assert config.roots == tuple(
        str(app / r) for r in ("src", ".storybook", "public", "packages", *EXTRA)
    )
    assert config.radix is True
    (app / "package.json").write_text('{"dependencies": {"@radix-ui/react-slot": "1"}}\n')
    assert script.load_config(app).radix is False
    (app / ".langfuse-copies.toml").unlink()
    assert script.load_config(app).roots[-1] == str(app / "packages")  # the file is optional
