"""Launch another coding agent for an independent review.

Usage:
  peer_review.py --config NAME [--model M] [--effort E] [--service-tier T] [--print-command] specs-and-plans SPEC PLAN|none [CONSTRAINTS]
  peer_review.py --config NAME [--model M] [--effort E] [--service-tier T] [--print-command] code PLAN BASE_SHA HEAD_SHA DESCRIPTION
  peer_review.py --print-prompt specs-and-plans|code ...
  peer_review.py --print-models

NAME is a file in configs/ without its .toml extension. The config names the
CLI (agy, claude, codex or copilot), the model and the effort; launchers/<cli>.py
builds the rest of the command. Run from the root of the checkout being
reviewed. Prints the report, then handle-the-report.md when the report is
finished. Exits 0 only when the reviewer exited 0 and the report has the
kind's verdict line. Every launched review is recorded in one file in
$XDG_STATE_HOME/peer-review/logs/ (~/.local/state/peer-review/logs/ when
XDG_STATE_HOME is not set).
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
from types import ModuleType
from typing import Any

from launchers import UsageError, agy, claude, codex, copilot

SKILL = Path(__file__).resolve().parents[1]

LAUNCHERS: dict[str, ModuleType] = {"agy": agy, "claude": claude, "codex": codex, "copilot": copilot}
# The keys every config has; a launcher's OPTIONAL lists the others it accepts.
REQUIRED = ("cli", "model", "effort")

# The line a finished report of each kind contains.
VERDICTS: dict[str, str] = {
    "specs-and-plans": r"Ready to (implement|plan):",
    "code": r"Ready to merge:",
}
# The answers a verdict line gives, the two-word ones first so `no` is not read from them.
ANSWERS = "with fixes|with corrections|cannot determine|yes|no"

# Printed after every finished report: how the requesting agent rules on it.
HANDLING = SKILL / "handle-the-report.md"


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


def load_config(name: str) -> dict[str, Any]:
    """configs/<name>.toml, checked: required keys, a known CLI, only keys that CLI takes."""
    path = SKILL / "configs" / f"{name}.toml"
    if not path.is_file():
        names = ", ".join(sorted(file.stem for file in path.parent.glob("*.toml")))
        raise UsageError(f"no such config: {name} (the configs are: {names})")
    try:
        config = tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as error:
        raise UsageError(f"{path}: {error}") from error
    missing = [key for key in REQUIRED if not isinstance(config.get(key), str)]
    if missing:
        raise UsageError(f"{path}: missing {', '.join(missing)}")
    if config["cli"] not in LAUNCHERS:
        raise UsageError(f"{path}: cli is {config['cli']}, not one of {', '.join(LAUNCHERS)}")
    unknown = set(config) - set(REQUIRED) - LAUNCHERS[config["cli"]].OPTIONAL
    if unknown:
        raise UsageError(f"{path}: {config['cli']} takes no {', '.join(sorted(unknown))}")
    return config


def with_overrides(config: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    """The config with --model, --effort and --service-tier applied."""
    if args.service_tier and config["cli"] != "codex":
        raise UsageError(f"--service-tier is only for codex; this config's cli is {config['cli']}")
    given = {"model": args.model, "effort": args.effort, "service_tier": args.service_tier}
    return config | {key: value for key, value in given.items() if value}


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


def _arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="peer_review.py", description="Launch another coding agent for a review."
    )
    parser.add_argument("--config", metavar="NAME", help="a file in configs/, without .toml")
    parser.add_argument("--model", metavar="NAME", help="override the config's model")
    parser.add_argument("--effort", metavar="LEVEL", help="override the config's effort")
    parser.add_argument(
        "--service-tier", metavar="TIER", help="set Codex's service tier (codex configs only)"
    )
    parser.add_argument(
        "--print-command",
        action="store_true",
        help="print the config name and the reviewer command; launch nothing",
    )
    parser.add_argument(
        "--print-prompt", action="store_true", help="print the filled prompt; launch nothing"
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
    args = parser.parse_args(argv)
    if not args.print_prompt and not args.config:
        parser.error("--config is required: name a file in configs/")
    return args


def _review(args: argparse.Namespace) -> int:
    if args.kind == "code":
        _check_commits(args.base_sha, args.head_sha)
        prompt = code_prompt(args.plan, args.base_sha, args.head_sha, args.description)
    else:
        prompt = specs_and_plans_prompt(args.spec, args.plan, args.constraints)
    if args.print_prompt:
        print(prompt)
        return 0
    config = with_overrides(load_config(args.config), args)
    launcher = LAUNCHERS[config["cli"]]
    at, started = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), time.monotonic()
    with tempfile.TemporaryDirectory(prefix="peer-review-") as name:
        folder = Path(name)
        if args.print_command:
            launch = launcher.launch(config, prompt, folder, None)
            print(f"config: {args.config}")
            print(shlex.join(["PROMPT" if part == prompt else part for part in launch.command]))
            return 0
        account = launcher.account()
        launch = launcher.launch(config, prompt, folder, account)
        done = subprocess.run(
            launch.command,
            input=launch.input,
            stdin=subprocess.DEVNULL if launch.input is None else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT if launch.merge_stderr else None,
            text=True,
            env=launch.env,
        )
        report, usage, cost = launcher.result(done.stdout, folder)
        if done.returncode != 0 and launch.merge_stderr:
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
            "reviewer": config["cli"],
            "config": args.config,
            "model": config["model"],
            "effort": config["effort"],
            **launcher.log_settings(config),
            "overrides": {
                key: value
                for key, value in {
                    "model": args.model,
                    "effort": args.effort,
                    "service_tier": args.service_tier,
                }.items()
                if value
            }
            or None,
            "account": account,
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
            "tokens": launcher.tokens(usage),
            "usage": usage,
            "cost_usd": cost,
            "report": report,
        }
    )
    if done.returncode != 0:
        print(f"review failed: {config['cli']} exited {done.returncode}", file=sys.stderr)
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
            copilot.print_models()
            return 0
        return _review(_arguments(argv))
    except UsageError as error:
        print(f"peer_review.py: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
