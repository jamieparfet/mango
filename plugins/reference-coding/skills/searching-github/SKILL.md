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
   limited to `search_code`, `search_repositories`, `get_repository_tree` and
   `get_file_contents`, read-only on GitHub's side. Its token comes from `gh auth token`.
2. **The `gh` CLI**, when those tools are not available (in Antigravity, or when the
   server failed to start). `gh auth status` must show a login; if not, ask the operator
   to run `gh auth login`.

Code search allows 10 requests a minute. One question usually takes 1 to 3 code
searches, 1 repository lookup, and one read per file.

## Searching

1. **Search, code first or repositories first.**
   - **Code first**, when the question names a symbol, an API call or a config key:
     MCP `search_code` with `"<words the code uses>" language:python`; CLI
     `gh search code "<words>" --language <language> --limit 30 --json repository,path,url`.
   - **Repositories first**, when the question is about a pattern ("how do backtesting
     apps store strategy versions"): MCP `search_repositories` with
     `"<topic>" stars:>100 archived:false` and `minimal_output: false`; CLI
     `gh search repos "<topic>" --stars ">100" --archived=false --sort stars --json fullName,stargazersCount,pushedAt`.
     Then one code search over the repositories kept, with one `repo:<owner>/<repo>`
     qualifier each (CLI: one `--repo` flag each).

   Code search runs on GitHub's legacy code search engine: no regex, and results can
   differ from github.com. Narrow with `language:`, `filename:`, `extension:`, `path:`,
   `org:` or `repo:` rather than with long queries. A query holds at most 256 characters.
2. **Look the repositories up, once.** Code search cannot filter on stars. One
   `search_repositories` call with a `repo:<owner>/<repo>` qualifier per repository and
   `minimal_output: false` returns each one's `stargazers_count`, `archived` and
   `pushed_at`. CLI, each qualifier its own argument:
   `gh search repos repo:<owner>/<repo> repo:<owner>/<repo> --json fullName,stargazersCount,isArchived,pushedAt`.
   A repositories-first search already has these fields. Keep the repositories with
   over 100 stars that are not archived; the others go in "Below the bar".
3. **For a question about structure** (where things live, how folders and files are
   named), read the tree of each kept repository before opening files: MCP
   `get_repository_tree` with `tree_sha` set to the hit's commit, `recursive: true` and a
   `path_filter` such as `src/`; CLI
   `gh api "repos/<owner>/<repo>/git/trees/<commit>?recursive=1" --jq '.tree[].path'`.
   A large repository's tree comes back with `truncated: true`: narrow it by path.
4. **Read each file at the commit the search saw.** Every code search hit names the
   commit GitHub indexed: in the MCP result's `text_matches[].object_url`
   (`...?ref=<commit>`), and in the CLI's `url` (`.../blob/<commit>/<path>`). The index
   lags the default branch, so read that commit, or the lines may not match the hit:
   MCP `get_file_contents` with `ref` set to it; CLI
   `gh api -H "Accept: application/vnd.github.raw" "repos/<owner>/<repo>/contents/<path>?ref=<commit>"`.
   Read the passage around the hit, not only the hit line.
5. **Cite a permalink** with that commit:
   `https://github.com/<owner>/<repo>/blob/<commit>/<path>#L<line>`. It keeps pointing
   at the same code after the project changes.

## What to report

One row per example from a kept repository:

| Repository | Stars | Last push | Permalink | What the code does, and why |
|---|---|---|---|---|

"Why" quotes the project's code, comments or docs; write "reason not stated" when no
source gives one. Mark a last push more than two years old as **old**: it still counts
as an example, but the operator should weigh it.

Then **Below the bar (not counted)**: at most 5 repositories with relevant hits that
have 100 stars or fewer, or are archived, each with its stars and the reason ("40
stars", "archived"). They are not examples; the operator may ask to use one.

End with the queries you ran and how many kept repositories they found.

When a project is a good example for more than this question and the project you work
in has a `.code-references/` folder, offer to add it there with the
`managing-code-references` skill. Adding it also needs the operator's yes.
