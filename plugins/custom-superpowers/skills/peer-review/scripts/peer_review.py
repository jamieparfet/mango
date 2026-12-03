"""Launch the other coding agent for an independent review.

Usage:
  peer_review.py [--config NAME] [--model NAME] [--print-command] REVIEWER specs-and-plans SPEC PLAN|none [CONSTRAINTS]
  peer_review.py [--config NAME] [--model NAME] [--print-command] REVIEWER code PLAN BASE_SHA HEAD_SHA DESCRIPTION
  peer_review.py --print-models

REVIEWER is claude, codex, copilot, or prompt (print the filled prompt; launch nothing).
Run from the root of the checkout being reviewed. Prints the report, then
handle-the-report.md when the report is finished. Exits 0 only when the
reviewer exited 0 and the report has the kind's verdict line. Every launched
review is recorded in one file in $XDG_STATE_HOME/peer-review/logs/
(~/.local/state/peer-review/logs/ when XDG_STATE_HOME is not set).
"""  # noqa: E501

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SKILL = Path(__file__).resolve().parents[1]

# The config used when --config is not given, per reviewer and kind of review.
DEFAULT_CONFIGS: dict[tuple[str, str], str] = {
    ("claude", "specs-and-plans"): "claude-opus-high",
    ("claude", "code"): "claude-opus-high",
    ("codex", "specs-and-plans"): "codex-astra-high",
    ("codex", "code"): "codex-astra-high",
    ("copilot", "specs-and-plans"): "copilot-gemini-4-neon",
    ("copilot", "code"): "copilot-gemini-4-neon",
}
CONFIG_SUFFIXES = {"claude": ".json", "codex": ".toml", "copilot": ".json"}

# The line a finished report of each kind contains.
VERDICTS: dict[str, str] = {
    "specs-and-plans": r"Ready to (implement|plan):",
    "code": r"Ready to merge:",
}
# The answers a verdict line gives, the two-word ones first so `no` is not read from them.
ANSWERS = "with fixes|with corrections|cannot determine|yes|no"

# Printed after every finished report: how the requesting agent rules on it.
HANDLING = SKILL / "handle-the-report.md"


# --tools is the whole list of tools the Claude reviewer gets.
CLAUDE_TOOLS = "Bash,Read,WebFetch,WebSearch,Skill"


class UsageError(Exception):
    """A wrong argument or a file the review needs is missing: exit status 2."""


def _fenced(path: Path, fence: str) -> str:
    """The text between the first two lines of `path` that are exactly `fence`."""
    if not path.is_file():
        raise UsageError(f"no such template: {path}")
    lines = path.read_text().splitlines()
    marks = [index for index, line in enumerate(lines) if line == fence]
    text = "\n".join(lines[marks[0] + 1 : marks[1]]) if len(marks) >= 2 else ""
    if not text.strip():
        raise UsageError(f"no fenced prompt in {path}")
    return text


def _fill(template: str, values: dict[str, str], source: Path) -> str:
    """Replace each `[NAME]` in one pass, so a value is never filled a second time.

    The template must hold exactly the placeholders in `values`: one it lacks,
    or one this script does not know, would send the reviewer a half-filled
    prompt.
    """
    for name in values:
        if f"[{name}]" not in template:
            raise UsageError(f"no [{name}] placeholder in {source}")
    for name in re.findall(r"\[([A-Z][A-Z_]+)\]", template):
        if name not in values:
            raise UsageError(f"unknown [{name}] placeholder in {source}")
    names = "|".join(re.escape(name) for name in values)
    return re.sub(rf"\[({names})\]", lambda match: values[match.group(1)], template)


def _existing(path: str, what: str) -> str:
    if not Path(path).is_file():
        raise UsageError(f"no such {what} file: {path}")
    return path


def specs_and_plans_prompt(spec: str, plan: str, constraints: str) -> str:
    """The prompt for a review of one or more specs (comma-separated) and a plan."""
    specs = [_existing(path, "spec") for path in spec.split(",")]
    plan = "No plan yet; spec-only review" if plan == "none" else _existing(plan, "plan")
    source = SKILL / "specs-and-plans.md"
    values = {"SPEC": ", ".join(specs), "PLAN": plan, "CONSTRAINTS": constraints}
    return _fill(_fenced(source, "````"), values, source)


def code_prompt(plan: str, base_sha: str, head_sha: str, description: str) -> str:
    """The prompt for a review of a commit range against its plan or requirements."""
    source = SKILL / "code.md"
    values = {
        "DESCRIPTION": description,
        "PLAN": _existing(plan, "plan"),
        "BASE_SHA": base_sha,
        "HEAD_SHA": head_sha,
    }
    return _fill(_fenced(source, "````"), values, source)


def config_path(reviewer: str, kind: str, name: str | None) -> Path:
    """The settings file for a review: `name`, or the default for the reviewer and kind."""
    name = name or DEFAULT_CONFIGS[reviewer, kind]
    if not name.startswith(f"{reviewer}-"):
        raise UsageError(f"config {name} is not a {reviewer} config")
    path = SKILL / "configs" / f"{name}{CONFIG_SUFFIXES[reviewer]}"
    if not path.is_file():
        raise UsageError(f"no such config: {path}")
    return path


def _skill_files(*roots: Path) -> list[Path]:
    return [file for root in roots for file in sorted(root.glob("*/SKILL.md"))]


def claude_command(config: Path, model: str | None, prompt: str) -> list[str]:
    """The `claude -p` command for a review, with project and user skills turned off."""
    # Settings can only turn a skill off by name, so add the names found on
    # disk to the config's contents. Claude Code's bundled skills stay on.
    cwd, home = Path.cwd(), Path.home()
    overrides = {}
    for file in _skill_files(
        cwd / ".claude/skills", cwd / ".agents/skills", home / ".claude/skills"
    ):
        name = re.search(r"^name:[ \t]*(.+)$", file.read_text(), re.MULTILINE)
        if name:
            overrides[name.group(1)] = "off"
    settings = json.loads(config.read_text()) | {"skillOverrides": overrides}
    command = ["claude", "-p", "--settings"]
    command += [json.dumps(settings, separators=(",", ":"), ensure_ascii=False)]
    # json: the report comes with the session's token usage and cost.
    command += ["--output-format", "json", "--tools", CLAUDE_TOOLS]
    if model:
        command += ["--model", model]
    return [*command, "--", prompt]


def codex_config_args(config: Path) -> list[str]:
    """A Codex config file as `-c dotted.key=value` arguments, in file order.

    `codex exec -p` loads a profile only from ~/.codex; -c arguments carry the
    same settings from a file kept in this skill.
    """

    def pairs(prefix: str, value: Any) -> list[str]:
        if isinstance(value, dict):
            return [
                pair
                for key, item in value.items()
                for pair in pairs(f"{prefix}.{key}" if prefix else key, item)
            ]
        if isinstance(value, list) and any(isinstance(item, dict) for item in value):
            raise UsageError(f"{config}: {prefix} holds a table inside an array")
        # A JSON string, number, boolean, or array of those is valid TOML.
        return ["-c", f"{prefix}={json.dumps(value)}"]

    return pairs("", tomllib.loads(config.read_text()))


def codex_command(config: Path, model: str | None, report: Path) -> list[str]:
    """The `codex exec` command for a review; it reads the prompt from stdin.

    Project and user skills and every configured MCP server are turned off one
    by one: Codex has no single setting for either. A read-only sandbox does
    not stop a remote MCP server's side effects.
    """
    files = _skill_files(Path.cwd() / ".agents/skills", Path.home() / ".agents/skills")
    skills = ",".join(f'{{path="{file}",enabled=false}}' for file in files)
    # --skip-git-repo-check: codex exec refuses a directory that is not a git
    # repository even when it is trusted in ~/.codex/config.toml.
    # --json: stdout is Codex's events, one JSON object per line, with each turn's token usage.
    command = ["codex", "exec", *codex_config_args(config), "--skip-git-repo-check", "--json"]
    command += ["-c", f"skills.config=[{skills}]", "-o", str(report)]
    try:
        listed = subprocess.run(
            ["codex", "mcp", "list", "--json"], stdout=subprocess.PIPE, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise UsageError(f"cannot list Codex's MCP servers: {error}") from error
    for server in json.loads(listed.stdout):
        command += ["-c", f"mcp_servers.{server['name']}.enabled=false"]
    if model:
        command += ["-m", model]
    return [*command, "-"]


# The whole list of tools the Copilot reviewer sees: no skill, task, web or
# write tools. Read-only shell commands run without approval; in -p mode any
# other request is denied, so no allow or deny rules are needed.
COPILOT_TOOLS = ("bash", "view", "rg", "glob")


def copilot_home(folder: Path, login: str) -> Path:
    """A COPILOT_HOME holding only the reviewer's login.

    With no personal skills, agents, instructions, hooks, plugins, MCP servers
    or settings, and no trusted folders (so the checkout's own MCP servers,
    hooks and settings are skipped), the reviewer sees the prompt, the
    checkout's AGENTS.md, the four tools and the checkout. The token stays in the system keychain.
    """
    home = folder / "copilot-home"
    home.mkdir()
    user = {"host": "https://github.com", "login": login}
    state = {"loggedInUsers": [{**user, "kind": "githubDotCom"}], "lastLoggedInUser": user}
    (home / "config.json").write_text(json.dumps(state))
    return home


def copilot_environment(home: Path | None = None) -> dict[str, str]:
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


def copilot_command(config: Path, model: str | None, prompt: str, usage: Path) -> list[str]:
    """The `copilot -p` command for a review; run it with `copilot_environment`."""
    data = json.loads(config.read_text())
    command = [
        "copilot",
        "-p",
        prompt,
        "--output-format",
        "json",
        "--model",
        model or data["model"],
    ]
    if data.get("reasoningEffort"):
        command += ["--reasoning-effort", data["reasoningEffort"]]
    if data.get("contextTier"):
        command += ["--context", data["contextTier"]]
    # One flag per tool: the option takes a list, which would swallow what follows.
    command += [f"--available-tools={tool}" for tool in COPILOT_TOOLS]
    # The checkout's AGENTS.md (and other repository instruction files) load;
    # personal ones do not, because COPILOT_HOME holds none.
    command += ["--disable-builtin-mcps", "--no-auto-update"]
    return [*command, "--usage-output-file", str(usage)]


def config_settings(reviewer: str, config: Path, model: str | None) -> dict[str, Any]:
    """The model, effort, (Codex) service tier and (Copilot) context tier of a review, for its log.

    Codex also loads the user's own config, so a tier the review's config
    leaves out is the one set there.
    """
    tier = None
    if reviewer == "codex":
        data = tomllib.loads(config.read_text())
        home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        user = home / "config.toml"
        inherited = tomllib.loads(user.read_text()).get("service_tier") if user.is_file() else None
        effort, tier = data.get("model_reasoning_effort"), data.get("service_tier", inherited)
    else:
        data = json.loads(config.read_text())
        effort = data.get("effortLevel") or data.get("reasoningEffort")
    return {
        "model": model or data.get("model"),
        "effort": effort,
        "service_tier": tier,
        "context": data.get("contextTier"),
    }


def copilot_models() -> list[dict[str, Any]]:
    """The models the logged-in Copilot account can pick, from GitHub's catalog.

    The CLI has no command that lists them. It downloads the catalog at
    startup and writes it to its debug log, then rejects an unknown model
    before any model request, so this run costs nothing. It depends on that
    log line, and fails loudly if a CLI update changes it.
    """
    account = logged_in_account("copilot")
    assert account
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
            env=copilot_environment(copilot_home(folder, account)),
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
    for model in copilot_models():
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
    print("\n* the tier a model starts on when the config sets no contextTier")


def claude_result(stdout: str) -> tuple[str, dict[str, int] | None, float | None]:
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


def copilot_result(stdout: str, usage_file: Path) -> tuple[str, dict[str, int] | None]:
    """The report in `copilot --output-format json`'s output, and the session's token usage.

    The report is the last answer; output with none (the CLI failed early) is
    the report.
    """
    report = None
    for line in stdout.splitlines():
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
    if usage_file.is_file():
        details = json.loads(usage_file.read_text()).get("tokenDetails") or {}
        usage = {f"{name}_tokens": item.get("tokenCount", 0) for name, item in details.items()}
    return report if isinstance(report, str) else stdout, usage or None


def codex_usage(stdout: str) -> dict[str, int] | None:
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


def _tokens(reviewer: str, usage: dict[str, int] | None) -> int | None:
    """Input plus output tokens. Codex's input count holds its cached tokens; the others' do not."""
    if usage is None:
        return None
    if reviewer == "codex":
        return usage.get("input_tokens", 0) + usage.get("output_tokens", 0)
    return sum(usage.values())


def logged_in_account(reviewer: str) -> str | None:
    """The account the reviewer runs as, for the log. Secrets are never read.

    Copilot's is also the login its temporary home holds, so it must exist.
    """
    if reviewer == "claude":
        done = subprocess.run(
            ["claude", "auth", "status"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        try:
            status = json.loads(done.stdout)
        except ValueError:
            return None
        return status.get("email") or status.get("authMethod")
    if reviewer == "codex":
        done = subprocess.run(
            ["codex", "login", "status"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        lines = [line for line in done.stdout.splitlines() if not line.startswith("WARNING")]
        return lines[-1].strip() if done.returncode == 0 and lines else None
    # The review runs with these variables removed and a home that holds only
    # this login, so this is the account it uses.
    home = Path(copilot_environment().get("HOME", "~")).expanduser() / ".copilot"
    try:
        lines = (home / "config.json").read_text().splitlines()
        # The file starts with // comment lines.
        state = json.loads("\n".join(line for line in lines if not line.lstrip().startswith("//")))
        user = state["lastLoggedInUser"]
    except (OSError, ValueError, KeyError) as error:
        raise UsageError("Copilot is not logged in: run `copilot login`") from error
    if user.get("host") != "https://github.com":
        raise UsageError(f"refusing to review: Copilot is logged in to {user.get('host')}")
    return user["login"]


def logs_folder() -> Path:
    """`peer-review/logs/` in the XDG state folder: one place for every project's reviews."""
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "peer-review" / "logs"


def write_log(record: dict[str, Any]) -> None:
    """One review's record, as `logs/<its start time>.json`."""
    folder = logs_folder()
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps(record, indent=2, ensure_ascii=False)
    (folder / f"{record['at']}.json").write_text(text + "\n")


def _check_commits(*shas: str) -> None:
    """A code review covers a commit range: both ends must exist."""
    for sha in shas:
        found = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}"],
            stdout=subprocess.DEVNULL,
        )
        if found.returncode != 0:
            raise UsageError(f"no such commit: {sha}")
    status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=no"], stdout=subprocess.PIPE, text=True
    )
    if status.stdout.strip():
        print("warning: uncommitted changes are not part of the review", file=sys.stderr)


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="peer_review.py", description="Launch the other coding agent for a review."
    )
    parser.add_argument("--config", metavar="NAME", help="a file in configs/, without extension")
    parser.add_argument("--model", metavar="NAME", help="override the model the config sets")
    parser.add_argument(
        "--print-models",
        action="store_true",
        help="print the models Copilot can use (run it alone, with no other argument)",
    )
    parser.add_argument(
        "--print-command",
        action="store_true",
        help="print the config name and the reviewer command; launch nothing",
    )
    parser.add_argument(
        "reviewer", choices=["claude", "codex", "copilot", "prompt"], metavar="REVIEWER"
    )
    kinds = parser.add_subparsers(dest="kind", required=True, metavar="KIND")
    documents = kinds.add_parser("specs-and-plans")
    documents.add_argument("spec", metavar="SPEC", help="a spec path, or several joined by commas")
    documents.add_argument("plan", metavar="PLAN", help="a plan path, or `none`")
    documents.add_argument("constraints", metavar="CONSTRAINTS", nargs="?", default="None")
    code = kinds.add_parser("code")
    code.add_argument("plan", metavar="PLAN")
    code.add_argument("base_sha", metavar="BASE_SHA")
    code.add_argument("head_sha", metavar="HEAD_SHA")
    code.add_argument("description", metavar="DESCRIPTION")
    return parser.parse_args(argv)


def _review(args: argparse.Namespace) -> int:
    if args.kind == "code":
        _check_commits(args.base_sha, args.head_sha)
        prompt = code_prompt(args.plan, args.base_sha, args.head_sha, args.description)
    else:
        prompt = specs_and_plans_prompt(args.spec, args.plan, args.constraints)
    if args.reviewer == "prompt":
        print(prompt)
        return 0
    config = config_path(args.reviewer, args.kind, args.config)
    at, started = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), time.monotonic()
    cost = None
    with tempfile.TemporaryDirectory(prefix="peer-review-") as name:
        folder = Path(name)
        usage_file, last = folder / "usage.json", folder / "report"
        if args.reviewer == "claude":
            command = claude_command(config, args.model, prompt)
        elif args.reviewer == "codex":
            command = codex_command(config, args.model, last)
        else:
            command = copilot_command(config, args.model, prompt, usage_file)
        if args.print_command:
            print(f"config: {config.stem}")
            print(shlex.join(["PROMPT" if part == prompt else part for part in command]))
            return 0
        account = logged_in_account(args.reviewer)
        environment = None
        if args.reviewer == "copilot":
            assert account
            environment = copilot_environment(copilot_home(folder, account))
        # Codex reads the prompt from stdin. Codex and Copilot print their
        # progress as they work; keep it out of the report and show it only
        # when the review fails.
        done = subprocess.run(
            command,
            input=prompt if args.reviewer == "codex" else None,
            stdin=None if args.reviewer == "codex" else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=None if args.reviewer == "claude" else subprocess.STDOUT,
            text=True,
            env=environment,
        )
        if args.reviewer == "claude":
            report, usage, cost = claude_result(done.stdout)
        elif args.reviewer == "codex":
            report = last.read_text() if last.is_file() else ""
            usage = codex_usage(done.stdout)
            if done.returncode != 0:
                print(done.stdout, file=sys.stderr, end="")
        else:
            report, usage = copilot_result(done.stdout, usage_file)
            if done.returncode != 0:
                print(done.stdout, file=sys.stderr, end="")

    print(report, end="" if report.endswith("\n") else "\n")
    code = args.kind == "code"
    branch = subprocess.run(
        ["git", "branch", "--show-current"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    # The last one: a finding may quote a verdict line before the report's own.
    verdicts = list(re.finditer(rf"{VERDICTS[args.kind]}\s*({ANSWERS})", report))
    write_log(
        {
            "at": at,
            "kind": args.kind,
            "reviewer": args.reviewer,
            "config": config.stem,
            "account": account,
            **config_settings(args.reviewer, config, args.model),
            "checkout": str(Path.cwd()),
            "branch": branch.stdout.strip() or None,
            "spec": None if code else args.spec.split(","),
            "plan": None if args.plan == "none" else args.plan,
            "base_sha": args.base_sha if code else None,
            "head_sha": args.head_sha if code else None,
            # The free text the requesting agent passed to the reviewer.
            "description": args.description if code else None,
            "constraints": None if code or args.constraints == "None" else args.constraints,
            "seconds": round(time.monotonic() - started),
            "exit": done.returncode,
            "verdict": verdicts[-1].group(verdicts[-1].lastindex) if verdicts else None,
            "findings": len(re.findall(r"^\d+\. ", report, re.MULTILINE)),
            "tokens": _tokens(args.reviewer, usage),
            "usage": usage,
            "cost_usd": cost,
            "report": report,
        }
    )
    if done.returncode != 0:
        print(f"review failed: {args.reviewer} exited {done.returncode}", file=sys.stderr)
        return done.returncode
    if not re.search(VERDICTS[args.kind], report):
        print("review incomplete: the report has no verdict line", file=sys.stderr)
        return 1
    print(f"\n{'=' * 72}\n\n{HANDLING.read_text()}", end="")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        if argv == ["--print-models"]:
            print_models()
            return 0
        return _review(_arguments(argv))
    except UsageError as error:
        print(f"peer_review.py: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
