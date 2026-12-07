# mango

- Skills for coding agents, delivered in plugins.
- Each plugin works in Claude Code, Codex and Antigravity: it carries one manifest per harness and shares one `skills/` folder.
- Skills hold no project facts. A project keeps its own in tracked files, listed under each plugin.

## Install

Clone the repository once, anywhere, and run the commands below from the same folder where you ran `git clone`. If you move the clone later, run the `marketplace add` commands again.

```bash
git clone https://github.com/jamieparfet/mango.git
```

Claude Code (reads the plugins from the clone: edits apply at the next session or after `/reload-plugins`):

```bash
claude plugin marketplace add ./mango
claude plugin install reference-coding@mango
claude plugin install custom-superpowers@mango
claude plugin install frontend-work@mango
```

Codex (copies the plugins into its cache: reinstall after edits):

```bash
codex plugin marketplace add ./mango
codex plugin add reference-coding@mango
codex plugin add custom-superpowers@mango
codex plugin add frontend-work@mango
```

Antigravity (no marketplace command; copies the plugins: rerun after edits):

```bash
agy plugin install ./mango/plugins/reference-coding
agy plugin install ./mango/plugins/custom-superpowers
agy plugin install ./mango/plugins/frontend-work
```

## Adding a plugin

1. Create `plugins/<name>/` with `skills/` and the three manifests.
2. Add it to `.claude-plugin/marketplace.json` and `.agents/plugins/marketplace.json`.

# Current plugins
### reference-coding

- `finding-code-references`: ground design choices in real mature projects.
- `managing-code-references`: set up, fetch and refresh a project's `.code-references/` clones.
- `searching-github`: search GitHub code, only with the operator's yes.
- `using-xerj`: install, index and search the clones with xerj.

Project files: `.code-references/manifest.toml` and `.code-references/INDEX.md`, created by `fetch_references.py --init` (see `managing-code-references`).

The plugin starts an MCP server, `github-readonly`: GitHub's hosted server, limited to four read-only tools (`.mcp.json`; the token comes from `gh auth token`). Claude Code and Codex start it. Antigravity cannot run the token command, so there `searching-github` uses the `gh` CLI instead.

### custom-superpowers

- `peer-review`: an independent review of a spec, a plan or code by another agent (Claude, Codex or Copilot), offered at the handoffs and launched only with the operator's yes.

Project files: the "Threat model" section of the project's `AGENTS.md`, which sets how high the reviewer's bar for a finding is.

### frontend-work

- `frontend-browser-review`: check a user-visible change in the browser with the Playwright MCP tools before signoff.
- `storybook`: write Storybook stories (CSF Next) for components.
- `react-component-guidelines`: props, composition and styling rules for React components.
- `building-prototypes`: build options for a page's open design choice inside the real app (`src/prototypes/<topic>/<option>.tsx`, a development-only switcher), hand over their URLs, and build the operator's pick; `setting-up.md` installs the switcher in a Vite and TanStack Router frontend.
- `copying-from-langfuse`: copy Langfuse's UI files into the project with every difference recorded, and merge later Langfuse commits into the copies with `langfuse_sync.py`.

Project files: `ui/AGENTS.md`, which the skills read for the frontend's commands and rules; and, optionally, `<frontend folder>/.langfuse-copies.toml` (the Langfuse clone and extra folders that hold copies; its keys are in the docstring of `langfuse_sync.py`). Every script command takes `--app <folder>`. The Langfuse clone comes from `reference-coding` (`managing-code-references`).

Tests for `langfuse_sync.py`: `uv run --with pytest pytest plugins/frontend-work/tests`.
