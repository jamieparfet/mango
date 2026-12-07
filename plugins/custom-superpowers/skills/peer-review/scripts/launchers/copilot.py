"""GitHub Copilot CLI as the reviewer: `copilot -p`."""

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from launchers import Launch, UsageError

OPTIONAL = frozenset({"context"})

# The whole list of tools the Copilot reviewer sees: no skill, task, web or
# write tools. Read-only shell commands run without approval; in -p mode any
# other request is denied, so no allow or deny rules are needed.
TOOLS = ("bash", "view", "rg", "glob")


def home(folder: Path, login: str) -> Path:
    """A COPILOT_HOME holding only the reviewer's login.

    With no personal skills, agents, instructions, hooks, plugins, MCP servers
    or settings, and no trusted folders (so the checkout's own MCP servers,
    hooks and settings are skipped), the reviewer sees the prompt, the
    checkout's AGENTS.md, the four tools and the checkout. The token stays in
    the system keychain. Where there is none (a Codespace or other container),
    `copilot login` saves the token in config.json under `authTokens`; then
    only this login's github.com entries are copied, in a file only the user
    can read, inside the review's temporary folder.
    """
    home = folder / "copilot-home"
    home.mkdir()
    user = {"host": "https://github.com", "login": login}
    state: dict[str, Any] = {"loggedInUsers": [{**user, "kind": "githubDotCom"}], "lastLoggedInUser": user}
    prefix = f"https://github.com:{login}"
    tokens = {
        key: value
        for key, value in (saved_state().get("authTokens") or {}).items()
        if key == prefix or key.startswith(prefix + ":")
    }
    if tokens:
        state["authTokens"] = tokens
    config = home / "config.json"
    config.touch(mode=0o600)
    config.write_text(json.dumps(state))
    return home


def environment(home: Path | None = None) -> dict[str, str]:
    """Copilot's environment, without anything that changes its account or adds context.

    Tokens in the environment, another host, a custom model provider, extra
    skill or instruction folders and allow-all all come from COPILOT_*, GH_*
    or GITHUB_* variables, so every one of those is removed.
    """
    environment = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("COPILOT_", "GITHUB_COPILOT_", "GH_", "GITHUB_"))
    }
    if home:
        environment["COPILOT_HOME"] = str(home)
    return environment


def launch(config: dict[str, Any], prompt: str, folder: Path, account: str | None) -> Launch:
    """`copilot -p` with TOOLS, in a home that holds only the login, with a cleaned environment."""
    command = ["copilot", "-p", prompt, "--output-format", "json", "--model", config["model"]]
    command += ["--reasoning-effort", config["effort"]]
    if "context" in config:
        command += ["--context", config["context"]]
    # One flag per tool: the option takes a list, which would swallow what follows.
    command += [f"--available-tools={tool}" for tool in TOOLS]
    # The checkout's AGENTS.md (and other repository instruction files) load;
    # personal ones do not, because the home holds none.
    command += ["--disable-builtin-mcps", "--no-auto-update"]
    command += ["--usage-output-file", str(folder / "usage.json")]
    env = environment(home(folder, account)) if account else None
    return Launch(command, env=env, merge_stderr=True)


def result(output: str, folder: Path) -> tuple[str, dict[str, int] | None, float | None]:
    """The report in `copilot --output-format json`'s output, and the session's token usage.

    The report is the last answer; output with none (the CLI failed early) is
    the report.
    """
    report = None
    for line in output.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict) or event.get("type") != "assistant.message":
            continue
        data = event.get("data") or {}
        # Not every model marks its answer `phase: final_answer`; the last
        # message with text and no tool call is the answer either way.
        if data.get("content") and not data.get("toolRequests"):
            report = data["content"]
    usage = None
    usage_file = folder / "usage.json"
    if usage_file.is_file():
        details = json.loads(usage_file.read_text()).get("tokenDetails") or {}
        usage = {f"{name}_tokens": item.get("tokenCount", 0) for name, item in details.items()}
    # Copilot reports no cost.
    return (report if isinstance(report, str) else output), usage or None, None


def tokens(usage: dict[str, int] | None) -> int | None:
    return sum(usage.values()) if usage else None


def saved_state() -> dict[str, Any]:
    """Copilot's own config.json, from the user's home; empty when unreadable."""
    config_home = Path(environment().get("HOME", "~")).expanduser() / ".copilot"
    try:
        lines = (config_home / "config.json").read_text().splitlines()
        # The file starts with // comment lines.
        state = json.loads("\n".join(line for line in lines if not line.lstrip().startswith("//")))
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}


def account() -> str:
    """The github.com login Copilot runs as; its temporary home holds only this login."""
    # The review runs with these variables removed and a home that holds only
    # this login, so this is the account it uses.
    user = saved_state().get("lastLoggedInUser")
    if not isinstance(user, dict) or "login" not in user:
        raise UsageError("Copilot is not logged in: run `copilot login`")
    if user.get("host") != "https://github.com":
        raise UsageError(f"Copilot is logged in to {user.get('host')}, not github.com")
    return user["login"]


def log_settings(config: dict[str, Any]) -> dict[str, Any]:
    return {"context": config.get("context")}


def models() -> list[dict[str, Any]]:
    """The models the logged-in Copilot account can pick, from GitHub's catalog.

    The CLI has no command that lists them. It downloads the catalog at
    startup and writes it to its debug log, then rejects an unknown model
    before any model request, so this run costs nothing. It depends on that
    log line, and fails loudly if a CLI update changes it.
    """
    login = account()
    with tempfile.TemporaryDirectory(prefix="peer-review-") as name:
        folder = Path(name)
        logs = folder / "logs"
        subprocess.run(
            ["copilot", "-p", "list models", "--model", "peer-review-no-such-model"]
            + ["--available-tools=view", "--disable-builtin-mcps", "--no-auto-update"]
            + ["--log-level", "debug", "--log-dir", str(logs)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=environment(home(folder, login)),
        )
        for log in sorted(logs.glob("*.log")):
            for line in log.read_text().splitlines():
                if "fetched model catalog" in line:
                    try:
                        models = json.loads(json.loads(line[line.index("{") :])["models"])
                    except (ValueError, KeyError) as error:
                        raise UsageError(f"cannot read Copilot's model catalog: {error}") from error
                    return [
                        model
                        for model in models
                        if model.get("model_picker_enabled")
                        and (model.get("capabilities") or {}).get("type") == "chat"
                    ]
    raise UsageError("Copilot's debug log has no model catalog; did a CLI update change it?")


def print_models() -> None:
    """One line per model: id, efforts, context tiers (prompt tokens), name."""

    def thousands(count: Any) -> str:
        return f"{round(count / 1000)}k" if isinstance(count, int) else "?"

    rows = [("MODEL", "REASONING EFFORT", "CONTEXT TIER (max prompt)", "NAME")]
    for model in models():
        prices = (model.get("billing") or {}).get("token_prices") or {}
        preferred = prices.get("preferred_tier", "default")
        limits = (model.get("capabilities") or {}).get("limits") or {}
        tiers = [
            f"{tier} {thousands(prices[tier].get('max_prompt_tokens', limits.get('max_prompt_tokens')))}"
            + ("*" if tier == preferred and "long_context" in prices else "")
            for tier in ("default", "long_context")
            if isinstance(prices.get(tier), dict)
        ]
        efforts = (model.get("capabilities") or {}).get("supports", {}).get("reasoning_effort")
        rows.append(
            (
                model["id"],
                ",".join(efforts) if efforts else "-",
                ", ".join(tiers) or thousands(limits.get("max_prompt_tokens")),
                model.get("name", ""),
            )
        )
    widths = [max(len(row[column]) for row in rows) for column in range(3)]
    for row in rows:
        print("  ".join(cell.ljust(width) for cell, width in zip(row, widths)) + "  " + row[3])
    print("\n* the tier a model starts on when the config sets no context")
