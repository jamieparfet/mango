---
name: find-code-references
description: Ground every choice of structure, name, convention or mechanism in real mature projects before proposing or building it. Use when designing, planning or implementing anything that involves such a choice - a folder, module, file name, term, table, API shape, config key, library pattern or workflow - and when the user asks what other projects do.
---

# References

Copy what mature projects do, for reasons that hold for this project.
Do not invent patterns. Most things have been done before in other mature
projects, and the aim is to follow those established practices.

## When this applies

Before you propose, write into a spec or plan, or build any choice of:

- structure: folders, packages, modules, file names, where something lives;
- names: concepts, tables, columns, endpoints, tools, config keys, CLI commands;
- conventions: how models, services, repositories, tests or migrations are written;
- mechanisms: how something is stored, versioned, served, scheduled, traced or configured.

It does not apply to choices a library's documentation or the project's specs
already settle. Cite that source instead.

## What the project tells you

Read the project's instruction file (`AGENTS.md`, `CLAUDE.md` or `GEMINI.md`)
for a "References" section. It can give:

- **Reference folders:** where cloned reference projects live, and any index
  file that lists them.
- **Search indexes:** names of search indexes over those folders.
- **Project facts:** what the project is and how it runs (users, hosting,
  publishing), for rule 3.
- **Excluded projects:** projects that must never be cited as references.
- **Survey folder:** where to save a large survey.

When the section is missing, or does not cover something below, ask the user.
Do not guess a reference folder or a project fact.

Read the code. Do not answer from memory, from your trained data, or from a
project's README alone.

## How to search

1. **Search the project's search indexes first**, when it names any. If the
   indexes are `xerj` indexes, see [searching-with-xerj.md](searching-with-xerj.md).
2. **Search the reference folders** with `grep -rn` when there is no index or
   it returns nothing relevant.
3. **Search GitHub** when the local references have fewer than three examples.
   Only projects with over 500 stars count.

Open each hit and read the passage around it. Verify the line number and what
the code actually does before citing it.

## The five rules

1. **At least three real examples.** Find at least three projects that make
   this choice. Cite each one by `path:line`, with absolute paths for local
   references and URLs for GitHub. If fewer than three projects make the
   choice, say how many you found and where you searched.
2. **Each project's reason.** Say why each project does it, quoting its code,
   docs, comments, commit message or AGENTS.md. If no source gives a reason,
   write "reason not stated". Do not guess one.
3. **Does the reason hold for this project?** Check each reason against the
   project facts. If a project's reason depends on things this project does
   not have (many users, a team, a hosted service, publishing a package,
   untrusted networks), do not copy the pattern for that reason.
4. **When projects disagree, show the split.** List which projects do what.
   Choose the option used by the project most like this one for this
   question, and say which project that is and why.
5. **Label anything invented.** Mark anything not taken from the evidence as
   **invented**, so the user can challenge it. Never cite an excluded project,
   and never choose something because an excluded project does it.

## What to write

Give the user one table per choice before acting on it:

| Choice | Projects (`path:line`) | Their reason | Holds for this project? |
|---|---|---|---|

Then give your pick, the project it follows, and anything invented.

If the examples and the specs do not settle the question, ask the user before
building. Do not pick silently.

If the survey is large, save it in the project's survey folder and link it
from the spec it supports.
