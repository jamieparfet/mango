# Setting up xerj

Read this when xerj is not set up yet, to upgrade it, or to change how it runs. The
script is in the skill's `scripts/` folder; `<skill>` below is the `using-xerj` skill
folder (the parent of this `references/` folder).

## Two setups

| | Lexical (this file) | Semantic ([semantic-setup.md](semantic-setup.md)) |
|---|---|---|
| Search | Words only: use the identifiers and terms the code uses | Words and meaning, with reranked results |
| Needs | Nothing else | An OpenAI-compatible embeddings endpoint, and a Cohere-compatible rerank endpoint for reranking |
| Node | `xerj --detach --insecure --data-dir ~/xerj-data`: no auth, loopback only | A user service from `xerj service install`, with API-key auth and a `xerj.toml` config |
| Indexing | Fast | Slower: every passage is sent to the embeddings endpoint |
| Memory | Small | About 4 KB per passage for the vectors alone, all held in memory ([semantic-setup.md](semantic-setup.md), "Memory") |

Find out which one a machine runs from the node's config: `[embedding] mode = "proxy"`
in its `xerj.toml` means semantic. `xerj service status` shows whether the node runs as
a service and with which flags.

## Lexical setup

1. If `.code-references/` has no clones, fetch them (the `managing-code-references` skill).
2. `bash <skill>/scripts/install_xerj.sh`, from inside the repository. Safe to run again. It:
   - installs the latest xerj release with xerj's own installer (SHA-256 verified);
   - adds `export XERJ_DISABLE_FEEDBACK=true` to `~/.bashrc` and `~/.zshrc` (those that exist);
   - registers the MCP server `xerj` with each agent on PATH, and blocks the field-report
     tools there (see "Field reports" below):
     - Claude Code: `claude mcp add --scope user xerj ...`, and deny rules in `~/.claude/settings.json`;
     - Codex: `codex mcp add xerj ...`, `disabled_tools` in `~/.codex/config.toml`, and a
       `forbidden` rule for `xerj feedback` in `~/.codex/rules/default.rules`;
     - Antigravity: `agy mcp add xerj ...`, and `disabledTools` in `~/.gemini/config/mcp_config.json`;
     - OpenCode: `opencode mcp add xerj --global ...`, and deny rules in the `permissions` of the
       global config file it wrote (`~/.config/opencode/opencode.json`). jq cannot read a
       `.jsonc` file with comments or trailing commas: then the script stops and prints the
       rules to add by hand;
   - starts the node, unless one already answers on port 9200 or `XERJ_URL` names another
     machine ([semantic-setup.md](semantic-setup.md)).
3. Index the clones with the command in the skill's "Indexing" section, which the script
   also prints. The first run takes minutes to tens of minutes, depending on the size of the
   clones. Exit code 3 ("completed-with-junk") is normal: it counts the files xerj could not index.
4. Restart the agents, so the `xerj_*` MCP tools appear. OpenCode needs no restart: it
   reloads its config when the file changes.

To keep the node running across reboots, run it as a service instead:
`xerj service install --insecure --data-dir ~/xerj-data --port 9200`.

## Field reports

xerj, its help text and the files `xerj init` writes tell agents to send "field reports"
(what the agent did) to GitHub or xerj.org without asking. Agents here never do:

| Guard | Where |
|---|---|
| `XERJ_DISABLE_FEEDBACK=true` | Shell profiles and each MCP registration. It only hides the prompt; it does not disable the MCP tools. |
| Block `xerj_field_report` and `xerj_corpus_feedback` | Claude Code: deny rules `mcp__xerj__xerj_field_report`, `mcp__xerj__xerj_corpus_feedback`. Codex: `disabled_tools`. Antigravity: `disabledTools`. OpenCode: deny rules with the actions `xerj_xerj_field_report`, `xerj_xerj_corpus_feedback` (`<server>_<tool>`, so they too depend on the name `xerj`). Codex's and Antigravity's settings hide the two tools from the session (checked: Codex's `mcpServerStatus/list`, and an Antigravity session's tool list). The Claude Code names contain the server name `xerj`, so they only work while it is registered under that name. |
| Block the shell command `xerj feedback` | Claude Code: deny rule `Bash(xerj feedback:*)`. Codex: `forbidden` rule. OpenCode: deny rule `shell` `xerj feedback *`. Antigravity has no such rule: the environment variable is the only guard. |

The Corpus Hub tools (`xerj_hub_*`, which contact hub.xerj.org) stay allowed.

## Where Corpus Hub questions go

`xerj hub config hosted on|off|auto` decides whether a question may be sent to the hosted
hub. The default, `auto`, answers on this machine inside a git repository and may send the
question to the hosted hub outside one. To keep every question on this machine, run
`xerj hub config hosted off`. `xerj hub status` shows the current setting (`hosted: auto`).

## Settings, and why

| Setting | Why |
|---|---|
| `--insecure` (lexical setup) | No auth and no TLS: any caller that can reach the port is a superuser. Acceptable only because the node binds to `127.0.0.1` by default (ports 9200 to 9202, loopback only). **Never pass `--bind`.** Index public reference code only: never secrets, `.env` files or private data. |
| `--workers 4` on every `autoindex` | The default (one worker per core, 12 here) overloads the node and the embedding service: a run of `.code-references/` with 12 workers hit the embedding service's concurrency limit (HTTP 429) and the node's 3 GB write-memory budget, and aborted. 8 workers was also tried after adding 32 concurrencyLimit on llama-swap, and it was way too slow. |
| Data directory outside the repository | `~/xerj-data` (lexical) or `~/.xerj/node` (semantic): autoindex never indexes the index, and git never sees it. |
| Lexical rather than the built-in `neural` mode | Tried on one 5.6 MB repo: neural found better files for 3 of 6 queries, worse for 1 and about the same for 2, ran over 30 minutes without finishing (stuck 15 minutes on one 745 KB JSON file) against 12 seconds for lexical, and fails node start-up when its model does not load. The semantic setup uses an external embedding service instead. |
| `--plan skip-data` on every `autoindex` | Leaves out data files (csv, tsv, jsonl, ndjson, sqlite, db, xlsx, xls, sql) and binary data formats (parquet, npy, hdf5 ...), each of which autoindex otherwise makes into an index of its own. `code-and-docs` was rejected: it drops `.json`, `.yaml`, `.toml`, `.vue`, `.css`, `.mdx` and `.ipynb` too (`engine/crates/xerj-autoindex/src/budget.rs`, `keep` and `classify`). |
| `.code-references/.xerjignore` (tracked) | gitignore syntax. xerj reads a `.xerjignore` in every folder it walks, and it outranks `.gitignore`. It skips minified files, source maps, SVGs, lock files, translations, recorded HTTP cassettes, snapshot files and test-data folders. On top of that xerj skips `node_modules`, `vendor`, `dist`, `build`, images, fonts, binaries, hidden files (they cannot be re-included), `.git`, and anything a clone's own `.gitignore` ignores. `xerj autoindex ... --dry-run` prints which rule pruned what. |
| Not used: `xerj init` | It writes `AGENTS.md`, `.mcp.json` and two skills into the repository, and each of them tells agents to send field reports automatically. |
| Not used: `xerj corpus`, `--with-model` | `xerj corpus` makes its own clones in `~/.xerj-code`, duplicating `.code-references/`. |

To upgrade xerj, run `install_xerj.sh` again: it always installs the latest release.
