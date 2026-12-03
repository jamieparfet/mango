---
name: managing-code-references
description: Set up, add to, fetch, refresh and size a project's .code-references/ folder of reference clones (manifest.toml, INDEX.md, surveys/, .xerjignore). Use when a project has no .code-references/ yet, when its clones are missing (a fresh checkout), when the operator asks to add, remove or refresh a reference repo, or when the folder takes too much space.
---

# Managing `.code-references/`

`.code-references/` holds clones of other projects that the `finding-code-references`
skill cites. The clones are git-ignored and never committed. Each is a clone of the
latest upstream commit (or the manifest's `rev`), depth 1, with large media and data
files removed and `.git` kept. They live only in the **main checkout**: a worktree has
none.

The project's own files in that folder are tracked:

| File | What it holds |
|---|---|
| `manifest.toml` | The list of clones: upstream URL, an optional pinned `rev`, mode and the files removed after cloning, as tables named by folder. Its format is in the docstring of `scripts/fetch_references.py`. |
| `INDEX.md` | What each clone is a good example of and which are for study only. Its "About this project" section says who uses the project, who builds it, how it ships and which reasons do not carry over. |
| `surveys/` | Surveys saved by `finding-code-references`. |
| `.xerjignore` | What xerj leaves out of its index (see the `using-xerj` skill). |

The scripts are in this skill's `scripts/` folder; `<skill>` below is the folder this
`SKILL.md` is in. Run them from any folder inside the project's repository, a worktree
included: they find the project from the current folder, never from where they are.

## Setting up a project

Only after the operator agreed to set up references for this project:

1. Run `uv run <skill>/scripts/fetch_references.py --init`. It creates the missing
   `manifest.toml`, `INDEX.md`, `.xerjignore` and `surveys/` in `.code-references/`
   of the current working tree, and the `.gitignore` rules that keep the clones out of
   git: `.code-references/*`, then a `!` line each for `.xerjignore`, `manifest.toml`,
   `INDEX.md` and `surveys/`. Files that exist are kept as they are.
2. Ask the operator the four "About this project" lines in `INDEX.md` (who uses the
   project, who builds it, how it ships, which reasons do not carry over) and write
   their answers in.
3. Ask the operator which repos to add. Add each one to `manifest.toml` and to the
   table in `INDEX.md`.
4. Fetch them (below), then commit `.gitignore` and `.code-references/`.

If an older pattern such as `.code-references/` still ignores the manifest, the script
warns and changes nothing more: remove that pattern by hand, because a rule cannot
re-include a file inside an ignored folder.

## Fetching and refreshing

| Command | What it does |
|---|---|
| `uv run <skill>/scripts/fetch_references.py` | Clone every repo whose folder is missing, then remove the files its `exclude` list names. Folders that exist are skipped. It also keeps the `.gitignore` rules complete. |
| `... fetch_references.py <name> [<name> ...]` | The same, for the named repos only (a name is the last key of the repo's table in `manifest.toml`: `web.flask` is named `flask`). |
| `... fetch_references.py --refresh <name> [<name> ...]` | Delete and re-clone the named repos, then remove the excluded files again. A repo with `mode = "full"` is updated with `git pull` instead. |
| `... fetch_references.py --refresh-all` | The same, for every repo. |
| `... fetch_references.py --no-prune` | Add to any command above: keep the excluded files. |
| `--manifest PATH`, `--dest PATH` | Use another manifest, or another destination folder. |

A refresh clones beside the old folder and replaces it only when the clone
succeeded, so a failed refresh keeps what you had. An `exclude` entry that no
longer exists upstream prints `WARN` and the run continues. Exit code 0 means
success, 1 that a repo failed, 2 a usage error (a missing manifest included).

When xerj indexes the references, index them again after every fetch (see `using-xerj`).

## Checking the size

Run `uv run <skill>/scripts/report_sizes.py`. It prints the total size of
`.code-references/` (the `.git` folders included), the size of each repo under it,
largest first, and every file over 100 MB. `--large-mb N` changes that limit, and
`--depth N` says how many levels below `.code-references/` each repo sits (default 2,
as in `web/flask`). It does not list binary files. Add what it finds to the repo's
`exclude` list and run `--refresh <name>`.
