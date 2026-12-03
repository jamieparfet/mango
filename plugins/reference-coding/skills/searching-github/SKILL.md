---
name: searching-github
description: Search public GitHub code for examples, in projects with over 100 stars, through the read-only github-readonly MCP server or the gh CLI. Use when the operator asks to search GitHub for how other projects do something, or approves a GitHub search another skill offered. Never search GitHub without the operator's yes.
---

# Searching GitHub

Search GitHub only with the operator's yes, one question at a time.

## Asking first

When the operator asked for the search in so many words, that is the yes. Otherwise,
offer it and wait. The offer names the question and the queries you would run: the
words, and any language, file name or owner filter. A yes covers those queries for that
question; a new question, or queries well beyond the ones offered, needs a new yes.

## Which tools

1. **The `github-readonly` MCP server** (from this plugin): GitHub's hosted server,
   limited to `search_code`, `search_repositories`, `get_file_contents` and `get_commit`,
   read-only on GitHub's side. Its token comes from `gh auth token`.
2. **The `gh` CLI**, when those tools are not available (in Antigravity, or when the
   server failed to start). `gh auth status` must show a login; if not, ask the operator
   to run `gh auth login`.

## Searching

1. **Search code.** MCP: `search_code` with a GitHub code search query, such as
   `"<words the code uses>" language:python`. CLI:
   `gh search code "<words>" --language <language> --limit 30 --json repository,path,url`.
   Both use GitHub's legacy code search: no regex, and results can differ from github.com.
   Narrow with `language:`, `filename:`, `extension:` or `org:` rather than long queries.
2. **Keep projects with over 100 stars.** Code search cannot filter on stars, so look the
   repositories up. MCP: one `search_repositories` call with a `repo:<owner>/<repo>`
   qualifier per repository returns each one's `stargazers_count`. CLI:
   `gh api repos/<owner>/<repo> --jq .stargazers_count`. Drop the rest. To find candidate
   projects first instead: `search_repositories` with `"<topic>" stars:>100`, or
   `gh search repos "<topic>" --stars ">100" --sort stars`, then search code in each.
3. **Read the code at a fixed commit.** Get the commit: MCP `get_commit` with `sha: "HEAD"`;
   CLI `gh api repos/<owner>/<repo>/commits/HEAD --jq .sha`. Then read the file at that
   commit: MCP `get_file_contents` with `ref` set to the commit; CLI
   `gh api -H "Accept: application/vnd.github.raw" "repos/<owner>/<repo>/contents/<path>?ref=<sha>"`.
   Read the passage around the hit, not only the hit line.
4. **Cite a permalink:** `https://github.com/<owner>/<repo>/blob/<sha>/<path>#L<line>`,
   so the citation still points at the same code after the project changes.

## What to report

For each example: the project and its stars, the permalink, what the code does, and why
the project does it, quoting its code, comments or docs ("reason not stated" when no
source gives one). Say which queries you ran and how many projects with over 100 stars
they found.

When a project is a good example for more than this question and the project you work
in has a `.code-references/` folder, offer to add it there with the
`managing-code-references` skill. Adding it also needs the operator's yes.
