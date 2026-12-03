"""Claude Code as the reviewer: `claude -p`."""

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from launchers import Launch, UsageError, skill_files

OPTIONAL: frozenset[str] = frozenset()

# The settings every review runs with. Read-only work is enforced by the
# permissions: dontAsk denies whatever is not allowed.
SETTINGS: dict[str, Any] = {
    "disableAllHooks": True,
    "autoMemoryEnabled": False,
    "disableClaudeAiConnectors": True,
    "allowedMcpServers": [],
    "permissions": {
        "defaultMode": "dontAsk",
        "allow": ["Read", "Bash", "WebFetch", "WebSearch", "Skill"],
        "deny": ["mcp__*"],
    },
}
# --tools is the whole list of tools the reviewer gets.
TOOLS = "Bash,Read,WebFetch,WebSearch,Skill"


def launch(config: dict[str, Any], prompt: str, folder: Path, account: str | None) -> Launch:
    """`claude -p` with SETTINGS, and the project's and user's skills turned off."""
    # Settings can only turn a skill off by name, so add the names found on
    # disk. Claude Code's bundled skills stay on.
    cwd, home = Path.cwd(), Path.home()
    overrides = {}
    for file in skill_files(
        cwd / ".claude/skills", cwd / ".agents/skills", home / ".claude/skills"
    ):
        name = re.search(r"^name:[ \t]*(.+)$", file.read_text(), re.MULTILINE)
        if name:
            overrides[name.group(1)] = "off"
    settings = SETTINGS | {"skillOverrides": overrides, "enabledPlugins": installed_plugins_off()}
    command = ["claude", "-p", "--settings"]
    command += [json.dumps(settings, separators=(",", ":"), ensure_ascii=False)]
    # json: the report comes with the session's token usage and cost.
    command += ["--output-format", "json", "--tools", TOOLS]
    command += ["--model", config["model"], "--effort", config["effort"]]
    return Launch([*command, "--", prompt])


def installed_plugins_off() -> dict[str, bool]:
    """Every installed plugin turned off, except Claude Code's built-in ones.

    skillOverrides only reaches skill folders on disk; a plugin's skills (and
    its MCP servers, hooks and agents) go with the plugin.
    """
    try:
        listed = subprocess.run(
            ["claude", "plugin", "list", "--json"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=True,
        )
        plugins = json.loads(listed.stdout)
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        raise UsageError(f"cannot list Claude Code's plugins: {error}") from error
    return {plugin["id"]: False for plugin in plugins if not plugin["id"].endswith("@builtin")}


def result(output: str, folder: Path) -> tuple[str, dict[str, int] | None, float | None]:
    return result_from_output(output)


def result_from_output(stdout: str) -> tuple[str, dict[str, int] | None, float | None]:
    """The report, token usage and cost in `claude -p --output-format json`'s output.

    A session that ended in an error has `errors` in place of `result`; they are the report.
    Output that is not a JSON object (the CLI failed before its session) is the report.
    """
    try:
        data = json.loads(stdout)
    except ValueError:
        return stdout, None, None
    if not isinstance(data, dict):
        return stdout, None, None
    report = data.get("result")
    if not isinstance(report, str):
        report = "\n".join(data.get("errors") or []) or stdout
    usage = data.get("usage")
    if isinstance(usage, dict):
        usage = {name: count for name, count in usage.items() if name.endswith("_tokens")}
    return report, usage or None, data.get("total_cost_usd")


def tokens(usage: dict[str, int] | None) -> int | None:
    return sum(usage.values()) if usage else None


def account() -> str | None:
    """The claude.ai email, or the auth method when there is none. Secrets are never read."""
    done = subprocess.run(
        ["claude", "auth", "status"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True
    )
    try:
        status = json.loads(done.stdout)
    except ValueError:
        return None
    return status.get("email") or status.get("authMethod")


def log_settings(config: dict[str, Any]) -> dict[str, Any]:
    return {}
