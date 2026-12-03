"""One module per reviewer CLI. Each one builds the whole command for a review.

A module holds the settings every review with that CLI runs with (read-only,
no hooks, no MCP servers, no personal skills), and takes only the model, the
effort and its own optional keys from the config. Each exposes:

- `OPTIONAL`: the config keys it accepts beyond `cli`, `model` and `effort`;
- `launch(config, prompt, folder, account) -> Launch`;
- `result(output, folder) -> (report, usage, cost)`;
- `tokens(usage)`, `account()` and `log_settings(config)`.
"""

from dataclasses import dataclass
from pathlib import Path


class UsageError(Exception):
    """A wrong argument or a file the review needs is missing: exit status 2."""


@dataclass
class Launch:
    """How to start a reviewer."""

    command: list[str]
    # Text sent on stdin; None closes stdin.
    input: str | None = None
    # The whole environment; None inherits this process's.
    env: dict[str, str] | None = None
    # Whether stderr goes into the captured output (progress shown only on failure).
    merge_stderr: bool = False


def skill_files(*roots: Path) -> list[Path]:
    """The SKILL.md of every skill folder directly under each root."""
    return [file for root in roots for file in sorted(root.glob("*/SKILL.md"))]
