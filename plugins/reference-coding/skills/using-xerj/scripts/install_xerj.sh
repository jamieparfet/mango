#!/usr/bin/env bash
# Installs xerj, the local search engine over .code-references/, and registers its MCP server
# with each coding agent found on PATH: Claude Code (claude), Codex (codex), Antigravity (agy)
# and OpenCode (opencode).
# Safe to run again. Run it from inside the project's repository; see the using-xerj skill.
#
#   bash <using-xerj skill folder>/scripts/install_xerj.sh
set -euo pipefail

# Found from the current folder, not from this script's folder. The clones live only in the
# main checkout, also when this runs in a worktree.
MAIN_ROOT="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"
BIN_DIR="$HOME/.local/bin"
XERJ="$BIN_DIR/xerj"
DATA_DIR="$HOME/xerj-data"   # outside any indexed folder, or autoindex would index it
export XERJ_DISABLE_FEEDBACK=true
# xerj tells agents to send "field reports" to GitHub or xerj.org without asking. These are the
# MCP tools that do it; each agent below hides or denies them.
FEEDBACK_TOOLS=(xerj_field_report xerj_corpus_feedback)
tmp_files=()
trap 'rm -f "${tmp_files[@]}"' EXIT

echo "==> xerj: latest release, SHA-256 verified by xerj's own installer"
installer="$(mktemp)"; tmp_files+=("$installer")
curl -fsSL https://xerj.org/get -o "$installer"
XERJ_INSTALL_DIR="$BIN_DIR" sh "$installer"

echo "==> Turn off xerj's field reports in the shell (XERJ_DISABLE_FEEDBACK=true)"
rcs=()
for rc in "$HOME/.bashrc" "$HOME/.zshrc"; do [ -f "$rc" ] && rcs+=("$rc"); done
[ ${#rcs[@]} -gt 0 ] || rcs=("$HOME/.$(basename "${SHELL:-bash}")rc")
for rc in "${rcs[@]}"; do
    grep -q '^export XERJ_DISABLE_FEEDBACK=' "$rc" 2>/dev/null \
        || echo 'export XERJ_DISABLE_FEEDBACK=true' >> "$rc"
    echo "set in $rc"
done

registered=()

# A node on another machine (references/semantic-setup.md): the shell sets XERJ_URL and
# XERJ_AUTH. Claude Code's MCP servers inherit the shell's environment; Codex's,
# Antigravity's and OpenCode's (its background service does not start from this shell) get
# these written into their registrations.
MCP_ENV=(XERJ_DISABLE_FEEDBACK=true)
[ -n "${XERJ_URL:-}" ] && MCP_ENV+=("XERJ_URL=$XERJ_URL")
[ -n "${XERJ_AUTH:-}" ] && MCP_ENV+=("XERJ_AUTH=$XERJ_AUTH")

if command -v claude >/dev/null; then
    echo "==> Claude Code: MCP server (user scope: nothing is written into the repository)"
    if claude mcp get xerj >/dev/null 2>&1; then
        echo "already registered"
    else
        claude mcp add --scope user xerj -e XERJ_DISABLE_FEEDBACK=true -- "$XERJ" mcp
    fi
    echo "==> Claude Code: deny the field-report tools (user settings)"
    # xerj has no setting that disables an MCP tool, so Claude Code's own permissions do it.
    # These names match the server name "xerj" registered above. Only missing rules are added,
    # in order, and nothing else in the file changes.
    SETTINGS="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json"
    DENY_RULES=()
    for tool in "${FEEDBACK_TOOLS[@]}"; do DENY_RULES+=("mcp__xerj__$tool"); done
    DENY_RULES+=("Bash(xerj feedback:*)")
    command -v jq >/dev/null || { echo "jq is required to edit $SETTINGS" >&2; exit 1; }
    mkdir -p "$(dirname "$SETTINGS")"
    [ -f "$SETTINGS" ] || echo '{}' > "$SETTINGS"
    merged="$(mktemp)"; tmp_files+=("$merged")
    deny_json="$(printf '%s\n' "${DENY_RULES[@]}" | jq -R . | jq -s .)"
    jq --argjson deny "$deny_json" \
        '.permissions.deny = ((.permissions.deny // []) as $have | $have + ($deny - $have))' \
        "$SETTINGS" > "$merged" \
        || { echo "$SETTINGS is not valid JSON: fix it and run this script again" >&2; exit 1; }
    cat "$merged" > "$SETTINGS"   # not mv: keeps the file's permissions
    for rule in "${DENY_RULES[@]}"; do
        jq -e --arg rule "$rule" '(.permissions.deny // []) | index($rule)' "$SETTINGS" >/dev/null \
            || { echo "rule $rule is missing from $SETTINGS" >&2; exit 1; }
        echo "denied: $rule"
    done
    registered+=("Claude Code")
fi

if command -v codex >/dev/null; then
    CODEX_DIR="${CODEX_HOME:-$HOME/.codex}"
    echo "==> Codex: MCP server ($CODEX_DIR/config.toml)"
    if codex mcp get xerj >/dev/null 2>&1; then
        echo "already registered"
    else
        codex_env=(); for e in "${MCP_ENV[@]}"; do codex_env+=(--env "$e"); done
        codex mcp add xerj "${codex_env[@]}" -- "$XERJ" mcp
    fi
    echo "==> Codex: hide the field-report tools (disabled_tools)"
    # Codex removes the tools named in [mcp_servers.<name>].disabled_tools. The key is inserted
    # right after the table's header line, and only when the table does not have it yet.
    uv run --no-project --quiet python - "$CODEX_DIR/config.toml" "${FEEDBACK_TOOLS[@]}" <<'PY'
import json, sys, tomllib
from pathlib import Path

path, tools = Path(sys.argv[1]), sys.argv[2:]
text = path.read_text()
server = tomllib.loads(text)["mcp_servers"]["xerj"]
if "disabled_tools" in server:
    print(f"already set: disabled_tools = {server['disabled_tools']}")
    raise SystemExit(0)
lines = text.splitlines(keepends=True)
header = next(i for i, line in enumerate(lines) if line.strip() == "[mcp_servers.xerj]")
lines.insert(header + 1, f"disabled_tools = {json.dumps(tools)}\n")
new = "".join(lines)
assert tomllib.loads(new)["mcp_servers"]["xerj"]["disabled_tools"] == tools
path.write_text(new)
print(f"disabled: {', '.join(tools)}")
PY
    echo "==> Codex: forbid the shell command 'xerj feedback' ($CODEX_DIR/rules/default.rules)"
    RULES="$CODEX_DIR/rules/default.rules"
    mkdir -p "$(dirname "$RULES")"
    if grep -q 'pattern = \["xerj", "feedback"\]' "$RULES" 2>/dev/null; then
        echo "already forbidden"
    else
        cat >> "$RULES" <<'RULE'
prefix_rule(
    pattern = ["xerj", "feedback"],
    decision = "forbidden",
    justification = "xerj field reports are not sent from this machine.",
)
RULE
    fi
    codex execpolicy check --rules "$RULES" xerj feedback --submit | grep -q '"forbidden"' \
        || { echo "the rule in $RULES does not forbid 'xerj feedback'" >&2; exit 1; }
    echo "forbidden: xerj feedback"
    registered+=("Codex")
fi

if command -v agy >/dev/null; then
    echo "==> Antigravity: MCP server"
    agy_env=(); for e in "${MCP_ENV[@]}"; do agy_env+=(-e "$e"); done
    agy mcp add "${agy_env[@]}" xerj "$XERJ" mcp   # adds, or updates in place
    echo "==> Antigravity: hide the field-report tools (disabledTools)"
    # "disabledTools" on a server in mcp_config.json hides those tools from agy's sessions.
    # agy has no rule that forbids a shell command, so
    # XERJ_DISABLE_FEEDBACK=true is the only guard against `xerj feedback` there.
    AGY_CONFIG="$HOME/.gemini/config/mcp_config.json"
    [ -f "$AGY_CONFIG" ] || { echo "$AGY_CONFIG not found after agy mcp add" >&2; exit 1; }
    merged="$(mktemp)"; tmp_files+=("$merged")
    tools_json="$(printf '%s\n' "${FEEDBACK_TOOLS[@]}" | jq -R . | jq -s .)"
    jq --argjson tools "$tools_json" \
        '.mcpServers.xerj.disabledTools = ((.mcpServers.xerj.disabledTools // []) as $have | $have + ($tools - $have))' \
        "$AGY_CONFIG" > "$merged"
    cat "$merged" > "$AGY_CONFIG"
    echo "disabled: ${FEEDBACK_TOOLS[*]}"
    registered+=("Antigravity")
fi

if command -v opencode >/dev/null; then
    echo "==> OpenCode: MCP server (global config)"
    oc_env=(); for e in "${MCP_ENV[@]}"; do oc_env+=(--env "$e"); done
    added="$(opencode mcp add xerj --global "${oc_env[@]}" -- "$XERJ" mcp)"   # adds, or replaces in place
    echo "$added"
    OC_CONFIG="$(sed -n 's/^MCP server "xerj" added to //p' <<<"$added")"
    [ -f "$OC_CONFIG" ] || { echo "cannot find the config file opencode mcp add wrote" >&2; exit 1; }
    echo "==> OpenCode: deny the field-report tools and 'xerj feedback' ($OC_CONFIG, permissions)"
    # An MCP tool's permission action is <server>_<tool>. The last matching rule wins, so the
    # missing rules are appended after the existing ones.
    rules_json="$(
        { for tool in "${FEEDBACK_TOOLS[@]}"; do jq -n --arg a "xerj_$tool" '{action: $a, resource: "*", effect: "deny"}'; done
          jq -n '{action: "shell", resource: "xerj feedback *", effect: "deny"}'; } | jq -s .
    )"
    merged="$(mktemp)"; tmp_files+=("$merged")
    jq --argjson rules "$rules_json" \
        '.permissions = ((.permissions // []) as $have | $have + ($rules - $have))' \
        "$OC_CONFIG" > "$merged" \
        || { echo "jq cannot read $OC_CONFIG (comments or trailing commas?): add these to its \"permissions\" by hand: $rules_json" >&2; exit 1; }
    cat "$merged" > "$OC_CONFIG"   # not mv: keeps the file's permissions
    jq -e --argjson rules "$rules_json" '($rules - .permissions) == []' "$OC_CONFIG" >/dev/null \
        || { echo "the deny rules are missing from $OC_CONFIG" >&2; exit 1; }
    echo "denied: ${FEEDBACK_TOOLS[*]/#/xerj_}, shell 'xerj feedback *'"
    registered+=("OpenCode")
fi

[ ${#registered[@]} -gt 0 ] || echo "WARN: no claude, codex, agy or opencode on PATH: no MCP server registered" >&2

echo "==> Node"
case "${XERJ_URL:-}" in
    ""|http://localhost:*|http://127.0.0.1:*|https://localhost:*|https://127.0.0.1:*) remote="" ;;
    *) remote="$XERJ_URL" ;;
esac
if [ -n "$remote" ]; then
    echo "XERJ_URL is $remote: the node runs there (references/semantic-setup.md); none started here"
elif curl -s -o /dev/null -m 2 http://localhost:9200; then
    echo "a node already answers on http://localhost:9200: left as it is"
else
    echo "starting: loopback only, no auth (--insecure), lexical embeddings (the default)"
    mkdir -p "$DATA_DIR"
    "$XERJ" --detach --insecure --data-dir "$DATA_DIR"
fi

echo
echo "Done. Registered with: ${registered[*]:-nothing}. Restart those agents so the xerj tools appear."
echo "Index the references (run it again after every fetch_references.py):"
echo "  $XERJ autoindex $MAIN_ROOT/.code-references --url \"\${XERJ_URL:-http://localhost:9200}\" --prefix refs --plan skip-data --workers 4"
