---
name: finding-code-references
description: Ground every choice of structure, name, convention or mechanism in real mature projects before proposing or building it. Use when designing, planning or implementing anything in the project that involves such a choice - a folder, module, file name, term, model, field, API shape, config key, library pattern or workflow - and when the operator asks what other projects do.
---

# References

The project copies what mature projects do, for reasons that hold for the project.
It does not invent patterns. Most things have been done before in other mature projects,
and the project aims to follow those established practices.

## When this applies

Before you propose, write into a spec or plan, or build any choice of:

- structure: folders, packages, modules, file names, where something lives;
- names: concepts, models, fields, endpoints, config keys, CLI commands;
- conventions: how models, handlers, tests or migrations are written;
- mechanisms: how something is stored, versioned, served, rendered or configured.

It does not apply to choices a library's documentation or the project's own
specs already settle. Cite that source instead.

## Where the references are

`.code-references/` at the root of the **main checkout** holds clones of other
projects. A worktree has no clones: read them in the main checkout, whose path is
`dirname "$(git rev-parse --path-format=absolute --git-common-dir)"`.

- Read `.code-references/INDEX.md` first. It says what each clone is a good
  example of and which are for study only, and its "About this project" section
  is what rule 3 needs.
- Earlier surveys are in `.code-references/surveys/`. Reuse a survey only if it
  covers the same question. Otherwise read the code again.

If `.code-references/manifest.toml` does not exist, the project has no references
yet: ask the operator whether to set them up, and if yes, follow the
`managing-code-references` skill. If the manifest exists but the clones are
missing (a fresh checkout), build them with that skill without asking.

Read the code. Do not answer from memory, from your trained data, or from a project's README alone.

## How to search

Search with xerj first. Do not run `rg` or `grep` on the clones until a xerj call has failed
or found nothing relevant.

1. **xerj.** Load the `using-xerj` skill and follow its "Searching" section. Its tools come from
   the `xerj` MCP server (Claude Code: `mcp__xerj__xerj_hybrid_search`,
   `mcp__xerj__xerj_def`, `mcp__xerj__xerj_references`, `mcp__xerj__xerj_search`; when they are
   listed as deferred, load them with ToolSearch first). Without the MCP server, the `xerj` CLI
   on PATH does the same. For a question, that is, in short:
   - from `.code-references/INDEX.md`, choose every clone the question could concern; the
     index of `.code-references/<group>/<repo>/` is `refs-<group>-<repo>-docs`, lowercase, `_`
     turned into `-` (`refs-trading-nautilus-trader-docs`);
   - on each, `xerj_hybrid_search` with
     `{"index":"<index>","queries":[{"query":{"match":{"body":"<question>"}}},{"query":{"semantic":{"field":"body","query":"<question>","k":20}}}],"fusion":"rrf","size":8,"rerank":{"query":"<question>","provider":"cohere","model":"rerank-v3.5","window":20,"timeout_ms":30000},"max_tokens":3000}`;
   - copy that JSON as it is, one exact index per call, and check `_xerj.embed_mode` is
     `"proxy"` and `_rerank.applied` is `true`; without them it was only a keyword search.

   For an exact identifier, `xerj_def` and `xerj_references` with `{"prefix":"refs","symbol":"<identifier>"}`.
   If `XERJ_URL` is unset, stop and tell the operator (the `using-xerj` skill,
   "Which node").
2. **Only when xerj is not set up, a xerj call failed, or it found nothing relevant**, search the clones with
   `rg -n --hidden --no-ignore-parent --glob '!.git' "<pattern>" .code-references`,
   from the main checkout:
   - `--no-ignore-parent`: the project's `.gitignore` ignores `.code-references/*`,
     so without it `rg` searches nothing. Each clone's own `.gitignore` still applies.
   - `--hidden`: also search hidden files in the clones, such as `.github/`.
   - `--glob '!.git'`: but not the clones' `.git` folders.

   Where `rg` is not installed, use `grep -rn "<pattern>" .code-references`.
3. When the clones have fewer than three examples, say how many you found and
   where you searched, and offer to search GitHub. Search it only after the
   operator's yes, as the `searching-github` skill says.

**Handing the search to another agent.** A subagent does not inherit this skill or
`using-xerj`. Put step 1 in its brief: tell it to load `using-xerj` and search with its hybrid
recipe, or paste the recipe above. A brief that gives only the `rg` command is a defect.

Open each hit and read the passage around it. Verify the line number and what
the code actually does before citing it.

## The five rules

1. **At least three real examples.** Find at least three projects that make
   this choice. Cite each one by `path:line`, with paths starting at
   `.code-references/`, or by permalink for GitHub. If fewer than three projects make
   the choice, say how many you found and where you searched.
2. **Each project's reason.** Say why each project does it, quoting its code,
   docs, comments, commit message or AGENTS.md. If no source gives a reason,
   write "reason not stated". Do not guess one.
3. **Does the reason hold for this project?** Read "About this project"
   in `.code-references/INDEX.md` for who uses the project, who builds it, how it
   ships and which kinds of reasons do not carry over. If a project's reason depends on
   something this project does not have, do not copy the pattern for that reason. With no
   such section, or with lines left empty, ask the operator.
4. **When projects disagree, show the split.** List which projects do what.
   Choose the option used by the project most like this one for this
   question, and say which project that is and why.
5. **Label anything invented.** Mark anything not taken from the evidence as
   **invented**, so the operator can challenge it.

## What to write

Give the operator one table per choice before acting on it:

| Choice | Projects (`path:line`) | Their reason | Holds for this project? |
|---|---|---|---|

Then give your pick, the project it follows, and anything invented.

If the examples and the specs do not settle the question, ask the operator
before building. Do not pick silently.

If the survey is large, save it as a note in `.code-references/surveys/` and
link it from the spec it supports.
