# mango

Skills for coding agents, one plugin per folder under `plugins/`. Each plugin
works in Claude Code, Codex and Antigravity: it carries one manifest per
harness (`.claude-plugin/`, `.codex-plugin/`, `.antigravity-plugin/`) and
shares one `skills/` folder.

| Plugin | Skills |
|---|---|
| `reference-coding` | `finding-code-references`: ground design choices in real mature projects<br>`managing-code-references`: set up, fetch and refresh a project's `.code-references/` clones<br>`using-xerj`: install, index and search the clones with xerj<br>`searching-github`: search GitHub code, only with the operator's yes |
| `custom-superpowers` | `peer-review`: an independent review of a spec, a plan or code by another agent (Claude, Codex or Copilot), offered at the handoffs and launched only with the operator's yes |

Skills hold no project facts. A project keeps its own in tracked files; for
`reference-coding`, `.code-references/manifest.toml` and `INDEX.md`, created by
`fetch_references.py --init` (see `managing-code-references`). For
`custom-superpowers`, the "Threat model" section of the project's `AGENTS.md`,
which sets how high the peer reviewer's bar for a finding is.

`reference-coding` also starts an MCP server, `github-readonly`: GitHub's hosted
server limited to four read-only tools (`.mcp.json`; the token comes from
`gh auth token`). Claude Code and Codex start it; Antigravity cannot run the token
command, so there `searching-github` falls back to the `gh` CLI.

## Install

Clone the repository once, anywhere, and run the commands below from the folder
you cloned it into (the paths resolve to absolute paths when a plugin is added):

```bash
git clone https://github.com/jamieparfet/mango.git
```

Claude Code (a local folder is read in place: edits apply at the next session
or after `/reload-plugins`):

```bash
claude plugin marketplace add ./mango
claude plugin install reference-coding@mango
claude plugin install custom-superpowers@mango
```

Codex (copies the plugin into its cache: reinstall after edits):

```bash
codex plugin marketplace add ./mango
codex plugin add reference-coding@mango
codex plugin add custom-superpowers@mango
```

Antigravity (no marketplace command; copies the plugin: rerun after edits):

```bash
agy plugin install "./mango/plugins/reference-coding"
agy plugin install "./mango/plugins/custom-superpowers"
```

## Adding a plugin

1. Create `plugins/<name>/` with `skills/` and the three manifests.
2. Add it to `.claude-plugin/marketplace.json` and `.agents/plugins/marketplace.json`.
