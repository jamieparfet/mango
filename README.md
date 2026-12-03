# jamies-plugins

Skills for coding agents, one plugin per folder under `plugins/`. Each plugin
works in Claude Code, Codex and Antigravity: it carries one manifest per
harness (`.claude-plugin/`, `.codex-plugin/`, `.antigravity-plugin/`) and
shares one `skills/` folder.

| Plugin | Skills |
|---|---|
| `reference-coding` | `find-code-references`: ground design choices in real mature projects |

Skills read project specifics (reference folders, project facts) from the
project's `AGENTS.md`; each skill says which section.

## Install

Claude Code (a local folder is read in place: edits apply at the next session
or after `/reload-plugins`):

```bash
claude plugin marketplace add /home/research/jamies-plugins
claude plugin install reference-coding@jamies-plugins
```

Codex (copies the plugin into its cache: reinstall after edits):

```bash
codex plugin marketplace add /home/research/jamies-plugins
codex plugin add reference-coding@jamies-plugins
```

Antigravity (no marketplace command; copies the plugin: rerun after edits):

```bash
agy plugin install /home/research/jamies-plugins/plugins/reference-coding
```

## Adding a plugin

1. Create `plugins/<name>/` with `skills/` and the three manifests.
2. Add it to `.claude-plugin/marketplace.json` and `.agents/plugins/marketplace.json`.
