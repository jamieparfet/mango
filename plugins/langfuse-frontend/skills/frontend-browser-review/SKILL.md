---
name: frontend-browser-review
description: |
  Workflow for browser-based review of user-visible frontend changes.
  Use when a change affects UI behavior, layout, styling, navigation, or browser-visible
  regressions and should be checked with the Playwright MCP tools before signoff.
---

# Frontend Browser Review

Use this skill when a change affects what users see or do in the browser.

## Start Here

- Read the frontend folder's AGENTS.md (for example `ui/AGENTS.md`). This skill takes from it and from the root one: the start command, the status command (it prints each checkout's host and ports), and the command that copies the main checkout's data into a worktree. When a command or the browser tools are missing, use the `setting-up-a-langfuse-frontend` skill.
- Use the Playwright MCP server's browser tools (`browser_navigate`, `browser_resize` …; in Claude Code their names start `mcp__playwright__`) and nothing else. Never write a substitute browser script. If the tools are not loaded, load them (in Claude Code, with ToolSearch); if they cannot be loaded, say so and mark the check unconfirmed.

## When To Use It

Drive a browser when the outcome is uncertain:

- Changes to navigation or page flows, or anything carrying state across steps
- Layout or responsive behavior that could reflow in a way you cannot predict
- Bug fixes where the failure mode is visible in the browser
- Final signoff for a substantial piece of user-visible work

## When To Offer Instead

A small, self-contained visual change you are confident in does not need an
automated pass. Spacing, a colour token, a label, an icon swap: say what you
changed, hand over the exact URL, and let the operator take the two-second look.
It is faster for them than waiting while you confirm something you already know.

Two conditions. **Be explicit**: name what you did not check and why, so the
choice is visible and they can overrule it. And **do it while they are there**:
offering is a handoff, not a way of ending your turn. If nobody is around to
look, and the change is user-visible, check it yourself.

## Prefill Test Data First

Most flows are only reviewable against meaningful data. Before opening the
browser in a worktree, run the project's command that copies the main
checkout's data into it. Do not hand-write seed scripts or insert rows by
hand.

## Review Loop

1. Start the app with its start command as a background command unless
   its status command shows it already running. Leave it running when you
   finish: the URL in your report has to work.
2. Open the primary changed flow with the Playwright MCP tools, on the web port
   of the checkout you changed (or the Storybook port for a component story).
3. Exercise the main happy path affected by the change.
4. Inspect the changed state, not only the first paint: open the dialog, submit
   the form, trigger the error, wait for the data.
5. Check both themes (light and dark) and a narrow width (`browser_resize` to
   about 390 px wide).
6. Check for obvious visual regressions:
   - broken layout or spacing
   - banner overlap or viewport anchoring issues
   - missing loading, empty, or error states
   - broken responsive behavior on narrow widths
7. Read the console (`browser_console_messages`). A new error or warning is a
   finding.
8. Take screenshots (`browser_take_screenshot`) to see the page for
   yourself. Never offer them to the operator, who looks in the browser; send
   one only when they ask.
9. If the page changed materially, compare the resulting UI state against the
   intended behavior from the task or existing patterns.
10. If a Playwright MCP session fails, inspect the Playwright output folder and
    the output of the start command.

## Output Expectations

Report:

1. What flow you reviewed
2. Whether the primary flow worked
3. Any visible regressions or follow-up risks
4. If review was blocked, exactly what prevented browser verification
5. The working URL of the checkout that was changed (with that checkout's own
   web port, as the status command prints it), with the exact click-path steps

## Scope Notes

- This skill complements, not replaces, targeted tests and linting.
- Use this as the browser-signoff workflow, not as a generic frontend coding
  guide.
