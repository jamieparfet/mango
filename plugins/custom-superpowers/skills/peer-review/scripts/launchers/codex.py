"""Codex as the reviewer: `codex exec`."""

import json
import os
import subprocess
import tomllib
from pathlib import Path
from typing import Any

from launchers import Launch, UsageError, skill_files

OPTIONAL = frozenset({"service_tier"})

# The settings every review runs with. `apps` is Codex's built-in codex_apps
# server; the configured MCP servers and the skills are turned off in launch().
SETTINGS: dict[str, Any] = {
    "approval_policy": "never",
    "sandbox_mode": "read-only",
    "web_search": "live",
    "features": {
        "apps": False,
        "plugins": False,
        "remote_plugin": False,
        "multi_agent": False,
        "goals": False,
        "image_generation": False,
        "view_image": False,
        "hooks": False,
        "browser_use": False,
        "computer_use": False,
        "in_app_browser": False,
    },
    "agents": {"enabled": False},
}


def config_args(values: dict[str, Any]) -> list[str]:
    """Codex settings as `-c dotted.key=value` arguments, in order."""

    def pairs(prefix: str, value: Any) -> list[str]:
        if isinstance(value, dict):
            return [
                pair
                for key, item in value.items()
                for pair in pairs(f"{prefix}.{key}" if prefix else key, item)
            ]
        if isinstance(value, list) and any(isinstance(item, dict) for item in value):
            raise UsageError(f"{prefix} holds a table inside an array")
        # A JSON string, number, boolean, or array of those is valid TOML.
        return ["-c", f"{prefix}={json.dumps(value)}"]

    return pairs("", values)


def launch(config: dict[str, Any], prompt: str, folder: Path, account: str | None) -> Launch:
    """`codex exec` with SETTINGS; it reads the prompt from stdin.

    Project and user skills and every configured MCP server are turned off one
    by one: Codex has no single setting for either. A read-only sandbox does
    not stop a remote MCP server's side effects.
    """
    chosen = {"model": config["model"], "model_reasoning_effort": config["effort"]}
    if "service_tier" in config:
        chosen["service_tier"] = config["service_tier"]
    files = skill_files(Path.cwd() / ".agents/skills", Path.home() / ".agents/skills")
    skills = ",".join(f'{{path="{file}",enabled=false}}' for file in files)
    # --skip-git-repo-check: codex exec refuses a directory that is not a git
    # repository even when it is trusted in ~/.codex/config.toml.
    # --json: stdout is Codex's events, one JSON object per line, with each turn's token usage.
    settings = config_args(SETTINGS | chosen)
    command = ["codex", "exec", *settings, "--skip-git-repo-check", "--json"]
    command += ["-c", f"skills.config=[{skills}]", "-o", str(folder / "report")]
    # List the servers with the review's own settings: with plugins off, a
    # plugin's server is not loaded, and `-c mcp_servers.<name>.enabled=false`
    # for a server no config file defines makes Codex reject the config
    # ("invalid transport").
    try:
        listed = subprocess.run(
            ["codex", *settings, "mcp", "list", "--json"],
            stdout=subprocess.PIPE,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise UsageError(f"cannot list Codex's MCP servers: {error}") from error
    for server in json.loads(listed.stdout):
        command += ["-c", f"mcp_servers.{server['name']}.enabled=false"]
    return Launch([*command, "-"], input=prompt, merge_stderr=True)


def result(output: str, folder: Path) -> tuple[str, dict[str, int] | None, float | None]:
    """The report Codex wrote with -o, and the token usage in its events. Codex reports no cost."""
    report = folder / "report"
    return (report.read_text() if report.is_file() else ""), usage_from_events(output), None


def usage_from_events(stdout: str) -> dict[str, int] | None:
    """The token usage of every finished turn in `codex exec --json`'s output, summed."""
    total: dict[str, int] = {}
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue  # stderr is on the same stream
        if isinstance(event, dict) and event.get("type") == "turn.completed":
            for name, count in (event.get("usage") or {}).items():
                total[name] = total.get(name, 0) + count
    return total or None


def tokens(usage: dict[str, int] | None) -> int | None:
    """Input plus output tokens: Codex's input count already holds its cached tokens."""
    if usage is None:
        return None
    return usage.get("input_tokens", 0) + usage.get("output_tokens", 0)


def account() -> str | None:
    """How Codex is logged in (`codex login status`'s last line). Secrets are never read."""
    done = subprocess.run(
        ["codex", "login", "status"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    lines = [line for line in done.stdout.splitlines() if not line.startswith("WARNING")]
    return lines[-1].strip() if done.returncode == 0 and lines else None


def log_settings(config: dict[str, Any]) -> dict[str, Any]:
    """The service tier the review ran on: the config's, else the one in the user's config.toml."""
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    user = home / "config.toml"
    inherited = tomllib.loads(user.read_text()).get("service_tier") if user.is_file() else None
    return {"service_tier": config.get("service_tier", inherited)}
