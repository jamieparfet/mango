---
name: peer-review
description: >
  Use when an implementation plan is complete and ready for user review,
  when a plan has been implemented (before its full suites are run), or when the user
  requests independent peer review of a spec, a plan or code.
---

# Peer Review

Offer an independent review by the other coding agent at two handoffs.
After the user accepts, launch that agent for one kind of review:

| Kind | Reviews | Handoff where it is offered |
|---|---|---|
| `specs-and-plans` | a spec and its plan, against the repo | the plan is written and self-reviewed |
| `code` | a commit range, against its plan | the plan is implemented, before the full suites are run |

## When to Use

```dot
digraph when_to_use {
    "User requested peer review?" [shape=diamond];
    "At a handoff: plan self-reviewed, or implementation finished?" [shape=diamond];
    "Already offered or declined at this handoff?" [shape=diamond];
    "Launch one peer review" [shape=box];
    "Continue current workflow" [shape=box];
    "Offer the review for that handoff" [shape=box];
    "Wait for the user's decision" [shape=doublecircle];

    "User requested peer review?" -> "Launch one peer review" [label="yes"];
    "User requested peer review?" -> "At a handoff: plan self-reviewed, or implementation finished?" [label="no"];
    "At a handoff: plan self-reviewed, or implementation finished?" -> "Continue current workflow" [label="no"];
    "At a handoff: plan self-reviewed, or implementation finished?" -> "Already offered or declined at this handoff?" [label="yes"];
    "Already offered or declined at this handoff?" -> "Continue current workflow" [label="yes"];
    "Already offered or declined at this handoff?" -> "Offer the review for that handoff" [label="no"];
    "Offer the review for that handoff" -> "Wait for the user's decision";
}
```

The first offer at a handoff is made once, inside the handoff message that
already exists:

- **`specs-and-plans`:** after `superpowers:writing-plans` finishes its
  self-review: "Would you like a peer review of this plan and its spec
  before implementation?"
- **`code`:** when the last task is done and before the full test suites
  are run: "Would you like a peer review of the code before the full
  suites?"

A project's `AGENTS.md` may name the step of its own workflow where each
offer is made; follow it.

Under the question, write "Reply with the name of the peer review config I
should use:" and a bullet list: the name of every file in
[configs/](configs/) without its extension, then these two bullets last:

- "Custom: (reply `custom:` and describe the model/effort)"
- "No peer review"

Launch only when the user names a config or replies `custom:`.

Do not add a separate mandatory gate or repeat the first offer at the same
handoff, unless the project's `AGENTS.md` asks for a repeat (for example,
after each `code` report is handled).

Approval to write, implement or merge a plan does not authorize peer
review. Never launch automatically. An explicit request to review is
authorization; do not ask again. Reviewing this skill's instructions is
not authorization to launch its reviewer.

## How to Request

**1. Select the reviewer and its config.**

Model, effort and permissions come from a config file in
[configs/](configs/), named `<reviewer>-<model>-<effort>`. The config the
user named sets the reviewer: `REVIEWER` is the start of its name,
`claude`, `codex` or `copilot`.

When the user requested a review without naming a config, the reviewer is
another agent than the one asking: Claude Code asks Codex, and any other
agent asks Claude. It uses the default config for that reviewer and kind:
`DEFAULT_CONFIGS` at the top of [scripts/peer_review.py](scripts/peer_review.py).

- `--config NAME` selects another config: the file's name without its
  extension, such as `--config codex-astra-high`.
- A Claude config is a Claude Code settings file (JSON). A Codex config is
  TOML of Codex's `config.toml` keys, passed as `-c` arguments.
- A Copilot config is JSON with `model`, and optionally `reasoningEffort`
  and `contextTier` (`default` or `long_context`). `peer_review.py
  --print-models` lists the models the Copilot account can pick, with the
  efforts and context tiers each supports; it makes no model request.
- `--model NAME` overrides the config's model when the user names a model
  no config has. Report unavailable models instead of silently
  substituting.
- On a `custom:` reply, use the config closest to what the user described
  and pass the model with `--model NAME`. The script has no option for
  effort: an effort no config sets needs a new file in `configs/`. Say so
  instead of substituting.

**2. Run the script.**

Run this skill's
`python3 scripts/peer_review.py [--config NAME] [--model NAME] REVIEWER KIND ...`
by its absolute path, from the root of the checkout being reviewed.
`REVIEWER` is `claude`, `codex` or `copilot`. The arguments after it depend on the
kind:

`specs-and-plans SPEC PLAN [CONSTRAINTS]`

- `SPEC`: path to the spec, from the plan's `**Spec:**` line. To review
  several specs together in one session, give their paths separated by
  commas, with no spaces.
- `PLAN`: path to the plan, or `none` for a spec-only review.
- `CONSTRAINTS`: requirements the user stated that neither document
  records, in the user's words. Leave it out when there are none.

`code PLAN BASE_SHA HEAD_SHA DESCRIPTION`

- `PLAN`: path to the plan that was implemented.
- `BASE_SHA`: the commit the branch started from: `git merge-base <base branch> HEAD`,
  where the base branch is the one it will merge into (usually `main`).
- `HEAD_SHA`: the output of `git rev-parse HEAD`.
- `DESCRIPTION`: one factual line: what was built, and which tests were run
  (before the full suites, say they have not been run). No self-assessment.

Commit the work before a `code` review: the reviewer sees the commit range
only.

Each reviewer runs read-only, with no hooks, MCP servers or personal
skills:

- **Claude:** the config's settings, the tools Bash, Read, WebFetch,
  WebSearch and Skill, and the project's and user's skills turned off by
  name.
- **Codex:** a read-only sandbox from the config; the project's and user's
  skills and every configured MCP server turned off one by one.
- **Copilot:** a temporary `COPILOT_HOME` that holds only the current login,
  and no `COPILOT_*`, `GH_*` or `GITHUB_*` environment variable, so it loads
  no personal skills, MCP servers, hooks, plugins or instructions; it does
  load the checkout's `AGENTS.md`. It gets the tools bash, view, rg and glob.
  It needs a `copilot login` to github.com.

Add `--print-command` before `REVIEWER` to print the config's name and the
reviewer's command without launching the reviewer.

The script starts the reviewer in a fresh session that reads the files on
disk. The reviewer receives one prompt and nothing else:

- `specs-and-plans`: [specs-and-plans.md](specs-and-plans.md), filled in.
- `code`: [code.md](code.md), filled in. The script is the dispatch: do
  not run `superpowers:requesting-code-review` in its place.

Do not pass your conversation, self-assessment, or suggested findings.

**3. Wait for the script to exit.**

A review can run for many minutes. Run the command in the background so
you are notified when it exits; if your harness cannot do that, run it
with its longest timeout. The script exits zero only when the reviewer
finished and the report has its verdict line: `Ready to implement` or
`Ready to plan` for `specs-and-plans`, `Ready to merge` for `code`. It
then prints the report, a line of `=`, and
[handle-the-report.md](handle-the-report.md).

## The log

The script records every review it launches, finished or failed, in one
file: `<start time, UTC>.json` in `$XDG_STATE_HOME/peer-review/logs/`
(`~/.local/state/peer-review/logs/` when `XDG_STATE_HOME` is not set), for
every project. The file holds the kind, reviewer, config, model, effort,
the Codex service tier or Copilot context tier, the account the reviewer
was logged in as, the checkout and branch, the spec and plan
or the plan and commit range, the `DESCRIPTION` or `CONSTRAINTS` text you
passed, the seconds it took, the exit status, the verdict, the number of
findings, the token usage, the cost when the reviewer reports one (only Claude does), and the report. `prompt` and `--print-command` launch nothing
and record nothing.

## Handle the report

If the script exited non-zero, report the command, exit status and output
to the user, and stop. A failed review is not a clean result.

Otherwise follow [handle-the-report.md](handle-the-report.md), which the
script printed after the report. It is the only guide for a report: do
not load `superpowers:receiving-code-review` in its place. In short:

- A true finding is not yet a reason to change anything. Rule on each
  one: is it true, does real use reach it, what happens when it does,
  and what would the fix cost.
- Each finding gets one outcome: **Fix**, **Decline** with a one-line
  reason, or **Operator's decision** with the trade-off and your
  recommendation.
- The reviewer's labels do not choose the outcome.

One request produces one review. A re-review after corrections, a second
opinion, or a debate needs a new user request. A "peer review" in answer
to a repeat question the project's `AGENTS.md` asks is such a request.

A `code` peer review does not replace implementation tests or the
whole-branch review in `superpowers:subagent-driven-development`.
