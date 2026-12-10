"""Antigravity CLI as the reviewer: `agy -p`."""

import json
import os
from pathlib import Path
from typing import Any

from launchers import Launch

OPTIONAL: frozenset[str] = frozenset()

AGENT_NAME = "peer-reviewer"

# The custom agent restricts the reviewer to read-only tools plus web search
# (dropping write_file, edit_file, subagents, swarm, workflows, schedules, and
# built-in skills). `manage_task` stays paired with `run_command`.
AGENT_SPEC = f"""---
name: {AGENT_NAME}
description: Independent read-only peer reviewer.
tools:
  - read_file
  - run_command
  - search_web
mainAgent: true
subagent: false
---
You are an independent peer reviewer. Follow the review instructions in the user prompt.
"""

# The settings every review runs with (session-only via --settings, never saved).
# Deny rules always take precedence over allow rules and user settings:
# write_file(*) blocks file writes as defense in depth, mcp(*) blocks all MCP
# calls, and execute_url(*) blocks the browser subagent.
#
# Note: agy currently has no per-session flag or setting to skip discovering
# global plugins/skills (~/.gemini/config/plugins, ~/.agents/skills), hooks
# (~/.gemini/config/hooks.json, .agents/hooks.json), or MCP servers
# (~/.gemini/config/mcp_config.json, .agents/mcp_config.json). MCP execution is
# blocked here via permissions.deny, and slash/skill prompt expansion is
# disabled via --disable-slash-commands.
SETTINGS: dict[str, Any] = {
    "agentMode": "",
    "toolPermission": "proceed-in-sandbox",
    "enableTerminalSandbox": True,
    "allowNonWorkspaceAccess": False,
    "artifactReviewPolicy": "always-proceed",
    "disableSlashCommands": True,
    "permissions": {
        "allow": ["command(*)"],
        "ask": [],
        "deny": ["write_file(*)", "mcp(*)", "execute_url(*)"],
    },
}


def agent_workspace(folder: Path) -> Path:
    """A temporary workspace holding only the read-only peer-reviewer agent."""
    root = folder / "agy-agent"
    agents = root / ".agents" / "agents"
    agents.mkdir(parents=True, exist_ok=True)
    (agents / f"{AGENT_NAME}.md").write_text(AGENT_SPEC)
    return root


def launch(config: dict[str, Any], prompt: str, folder: Path, account: str | None) -> Launch:
    """`agy -p` with the read-only custom agent and session-only SETTINGS."""
    command = [
        "agy",
        "-p",
        prompt,
        "--add-dir",
        str(agent_workspace(folder)),
        "--agent",
        AGENT_NAME,
        "--settings",
        json.dumps(SETTINGS, separators=(",", ":"), ensure_ascii=False),
        "--disable-slash-commands",
        "--output-format",
        "json",
        "--model",
        config["model"],
        "--effort",
        config["effort"],
    ]
    return Launch(command)


def result(output: str, folder: Path) -> tuple[str, dict[str, int] | None, float | None]:
    """The report and token usage in `agy -p --output-format json`'s output.

    A session that ended in an error has `error` in place of `response`; it is the report.
    Output that is not a JSON object (the CLI failed before its session) is the report.
    """
    try:
        data = json.loads(output)
    except ValueError:
        return output, None, None
    if not isinstance(data, dict):
        return output, None, None
    report = data.get("response")
    if not isinstance(report, str) or not report:
        report = data.get("error") or output
    usage = data.get("usage")
    if isinstance(usage, dict):
        usage = {
            name: count
            for name, count in usage.items()
            if name.endswith("_tokens") and isinstance(count, int)
        }
    # agy reports no cost.
    return report, usage or None, None


def tokens(usage: dict[str, int] | None) -> int | None:
    """Total tokens: agy's usage already includes total_tokens (input + output)."""
    if usage is None:
        return None
    if "total_tokens" in usage:
        return usage["total_tokens"]
    return usage.get("input_tokens", 0) + usage.get("output_tokens", 0)


def account() -> str | None:
    """The non-OAuth auth method when configured; agy has no CLI command to print the OAuth email."""
    if os.environ.get("AGY_ADC_AUTH", "").lower() == "true":
        project = os.environ.get("GOOGLE_CLOUD_QUOTA_PROJECT")
        return f"adc:{project}" if project else "adc"
    settings_path = Path.home() / ".gemini" / "antigravity-cli" / "settings.json"
    try:
        data = json.loads(settings_path.read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    if data.get("modelProvider") == "gemini":
        return "gemini-api-key"
    gcp = data.get("gcp")
    if isinstance(gcp, dict) and isinstance(gcp.get("project"), str) and gcp["project"]:
        return f"gcp:{gcp['project']}"
    return None


def log_settings(config: dict[str, Any]) -> dict[str, Any]:
    return {}
