---
name: peer-review
description: >
  Use when an implementation plan is complete and ready for the operator's review,
  when a plan has been implemented (before its full suites are run), or when the
  operator requests independent peer review of a spec, a plan or code.
---

# Peer Review

Offer an independent review by another coding agent at two handoffs.
After the operator picks a config, launch that agent for one kind of review:

| Kind | Reviews | Handoff where it is offered |
|---|---|---|
| `specs-and-plans` | a spec and its plan, against the repo | the plan is written and self-reviewed |
| `code` | a commit range, against its plan | the plan is implemented, before the full suites are run |

## When to Use

```dot
digraph when_to_use {
    "Operator requested peer review?" [shape=diamond];
    "At a handoff: plan self-reviewed, or implementation finished?" [shape=diamond];
    "Already offered or declined at this handoff?" [shape=diamond];
    "Config named?" [shape=diamond];
    "Ask only for the config" [shape=box];
    "Launch one peer review" [shape=box];
    "Continue current workflow" [shape=box];
    "Offer the review for that handoff" [shape=box];
    "Wait for the operator's decision" [shape=doublecircle];

    "Operator requested peer review?" -> "Config named?" [label="yes"];
    "Config named?" -> "Launch one peer review" [label="yes"];
    "Config named?" -> "Ask only for the config" [label="no"];
    "Ask only for the config" -> "Wait for the operator's decision";
    "Operator requested peer review?" -> "At a handoff: plan self-reviewed, or implementation finished?" [label="no"];
    "At a handoff: plan self-reviewed, or implementation finished?" -> "Continue current workflow" [label="no"];
    "At a handoff: plan self-reviewed, or implementation finished?" -> "Already offered or declined at this handoff?" [label="yes"];
    "Already offered or declined at this handoff?" -> "Continue current workflow" [label="yes"];
    "Already offered or declined at this handoff?" -> "Offer the review for that handoff" [label="no"];
    "Offer the review for that handoff" -> "Wait for the operator's decision";
}
```

Make the offer once per handoff, inside the handoff message that already
exists:

- **`specs-and-plans`:** after `superpowers:writing-plans` finishes its
  self-review: "Would you like a peer review of this plan and its spec
  before implementation?"
- **`code`:** when the last task is done and before the full test suites
  are run: "Would you like a peer review of the code before the full
  suites?"

A project's `AGENTS.md` may name the step of its own workflow where each
offer is made, or ask for a repeat (for example, after each `code` report is
handled); follow it. Otherwise do not repeat the offer or add another gate.

Under the question, write "Reply with the name of the peer review config I
should use:" and a bullet list: the name of every file in
[configs/](configs/) without its extension, then these two bullets last:

- "Custom: (reply `custom:` and name the CLI, model and effort)"
- "No peer review"

Launch only when the operator names a config or replies `custom:`. An
explicit request for a review authorizes it: when it names no config, ask
only which config, with the same list. Approval to write, implement or
merge a plan does not authorize a review, and neither does reviewing this
skill's instructions.

## How to Request

**1. Select the config.**

Every review names a config: a file in [configs/](configs/), named
`<cli>-<model>-<effort>` by convention. There is no default. A config holds
only what is chosen per review:

```toml
cli = "codex"              # agy, claude, codex or copilot
model = "gpt-6.2-astra"
effort = "high"
service_tier = "priority"  # optional, codex only
context = "long_context"   # optional, copilot only: default or long_context
```

Everything else about the command, including the read-only lockdown, is
built by `scripts/launchers/<cli>.py`; read that file to see exactly what a
reviewer gets. A key the config's CLI does not take is an error.

`--model NAME`, `--effort LEVEL` and `--service-tier TIER` (Codex only)
override the config for one review; the log records them. Use them only for
values the operator named. On a `custom:` reply, take any config of the
CLI the operator named and pass the model and effort as overrides; a
Copilot context tier cannot be overridden, so a context no config has needs
a new file in `configs/`. `peer_review.py --print-models` lists the models,
efforts and context tiers the Copilot account can use, without a model
request.

**2. Run the script.**

Run this skill's
`python3 scripts/peer_review.py --config NAME [--model NAME] [--effort LEVEL] [--service-tier TIER] KIND ...`
by its absolute path, from the root of the checkout being reviewed. The
arguments after `KIND` depend on the kind:

`specs-and-plans SPEC PLAN [CONSTRAINTS]`

- `SPEC`: path to the spec, from the plan's `**Spec:**` line. To review
  several specs together in one session, give their paths separated by
  commas, with no spaces.
- `PLAN`: path to the plan, or `none` for a spec-only review.
- `CONSTRAINTS`: requirements the operator stated that neither document
  records, in the operator's words. Leave it out when there are none.

`code PLAN BASE_SHA HEAD_SHA DESCRIPTION`

- `PLAN`: path to the plan that was implemented.
- `BASE_SHA`: the commit the branch started from: `git merge-base <base branch> HEAD`,
  where the base branch is the one it will merge into (usually `main`).
- `HEAD_SHA`: the output of `git rev-parse HEAD`.
- `DESCRIPTION`: one factual line: what was built, and which tests were run
  (before the full suites, say they have not been run). No self-assessment.

Commit the work before a `code` review: the reviewer sees the commit range
only.

A Copilot review needs `copilot login` to github.com.

Add `--print-command` before `KIND` to print the config's name and the
reviewer's command without launching it, or `--print-prompt` (no config
needed) to print the filled prompt.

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

The script records every review it launches, finished or failed, in
`$XDG_STATE_HOME/peer-review/logs/<start time, UTC>.json`
(`~/.local/state/peer-review/logs/` when `XDG_STATE_HOME` is not set), for
every project: the settings and overrides, the account, the inputs you
passed, the time it took, the exit status, the verdict, the tokens, the
cost when the reviewer reports one, and the report. `--print-prompt` and
`--print-command` record nothing.

## Handle the report

If the script exited non-zero, report the command, exit status and output
to the operator, and stop. A failed review is not a clean result.

Otherwise follow [handle-the-report.md](handle-the-report.md), which the
script printed after the report. It is the only guide for a report: do
not load `superpowers:receiving-code-review` in its place.

One request produces one review. A re-review after corrections, a second
opinion, or a debate needs a new request from the operator. A "peer review" in answer
to a repeat question the project's `AGENTS.md` asks is such a request.

A `code` peer review does not replace implementation tests or the
whole-branch review in `superpowers:subagent-driven-development`.
