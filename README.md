# mango

- Skills for coding agents, delivered in plugins.
- Each plugin works in Claude Code, Codex, Antigravity and OpenCode: it carries one manifest per harness (for OpenCode, `package.json` and `opencode.js`) and shares one `skills/` folder.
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
claude plugin install langfuse-frontend@mango
```

Codex (copies the plugins into its cache: reinstall after edits):

```bash
codex plugin marketplace add ./mango
codex plugin add reference-coding@mango
codex plugin add custom-superpowers@mango
codex plugin add langfuse-frontend@mango
```

Antigravity (no marketplace command; copies the plugins: rerun after edits):

```bash
agy plugin install ./mango/plugins/reference-coding
agy plugin install ./mango/plugins/custom-superpowers
agy plugin install ./mango/plugins/langfuse-frontend
```

OpenCode V2 (reads the plugins from the clone: edits apply after `/reload`). `opencode plugin add` takes only npm and Git packages, so link each plugin folder into OpenCode's global `plugins/` folder, which it loads without any config entry:

```bash
oc_plugins="${XDG_CONFIG_HOME:-$HOME/.config}/opencode/plugins"
mkdir -p "$oc_plugins"
for p in "$PWD"/mango/plugins/*/; do ln -sfn "${p%/}" "$oc_plugins/mango-$(basename "$p")"; done
```

Each plugin's `opencode.js` registers its skills and its `.mcp.json` servers. OpenCode names a skill after its folder alone: `custom-superpowers:peer-review` is `peer-review` there.

## Adding a plugin

1. Create `plugins/<name>/` with `skills/`, the three manifests, a `package.json` named `mango-<name>` (copy another plugin's and change the name) and a copy of another plugin's `opencode.js`. The `opencode.js` copies stay identical: a change to one goes into all of them.
2. Add it to `.claude-plugin/marketplace.json` and `.agents/plugins/marketplace.json`.

# Current plugins
### reference-coding

- `finding-code-references`: ground design choices in real mature projects.
- `managing-code-references`: set up, fetch and refresh a project's `.code-references/` clones.
- `searching-github`: search GitHub code, only with the operator's yes.
- `using-xerj`: install, index and search the clones with xerj.

Project files: `.code-references/manifest.toml` and `.code-references/INDEX.md`, created by `fetch_references.py --init` (see `managing-code-references`).

The plugin starts an MCP server, `github-readonly`: GitHub's hosted server, limited to four read-only tools (`.mcp.json`; the token comes from `gh auth token`). Claude Code, Codex and OpenCode start it (in OpenCode, `opencode.js` runs the token command once, when the plugin loads). Antigravity cannot run the token command, so there `searching-github` uses the `gh` CLI instead.

### custom-superpowers

- `peer-review`: an independent review of a spec, a plan or code by another agent (Claude, Codex or Copilot), offered at the handoffs and launched only with the operator's yes.

Project files: the "Threat model" section of the project's `AGENTS.md`, which sets how high the reviewer's bar for a finding is.

### langfuse-frontend

For a frontend built on Langfuse's UI (Vite, TanStack Router, Langfuse's components copied in).

- `setting-up-a-langfuse-frontend`: what a project needs once, before the other skills work: the Langfuse clone, a new app on Langfuse's UI, the prototype switcher, the Playwright MCP server, what its `AGENTS.md` gives, and a dev server light enough to load over a network.
- `copying-from-langfuse`: copy Langfuse's UI files into the project with every difference recorded.
- `syncing-with-langfuse`: merge later Langfuse commits into the copies with `langfuse_sync.py`.
- `building-prototypes`: build options for a page's open design choice inside the real app (`src/prototypes/<topic>/<option>.tsx`, a development-only switcher), hand over their URLs, and build the operator's pick.
- `frontend-browser-review`: check a user-visible change in the browser with the Playwright MCP tools before signoff.
- `storybook`: write Storybook stories (CSF Next) for components.
- `react-component-guidelines`: props, composition and styling rules for React components.

Project files: the project's root `AGENTS.md` and `<frontend folder>/AGENTS.md`, which give the commands and files the skills ask for, and, optionally, `<frontend folder>/.langfuse-copies.toml`. `setting-up-a-langfuse-frontend` lists them, with the two things the plugin does not ship: the Langfuse clone (from `reference-coding`) and a Playwright MCP server.

Tests for `langfuse_sync.py`: `uv run --with pytest pytest plugins/langfuse-frontend/tests`.
