# How to handle this report

`scripts/peer_review.py` prints this file after every finished report.

The reviewer has not seen your conversation or the operator's decisions.
Its findings, labels and fixes are claims. A true finding is not yet a
reason to change anything: rule on each finding yourself, with the four
checks below, and give it one of three outcomes. A report in which most
findings are declined is a normal result.

## Four checks for each finding

1. **True?** Open the code or document at `Where` and `Evidence`. Does it
   do what the finding says?
2. **Reached?** Find how real use reaches it: a caller in the repository,
   a command, an action in the UI, data that is in the database. Check the reviewer's `Trigger` yourself. An input no caller
   produces is not reached. Then judge how often real use would reach it.
3. **Consequence?** What happens when it is reached, one of:
   - **severe:** a wrong result nobody sees, or lost data;
   - **real:** a failure in normal use, or behaviour the plan or spec
     asks for that is missing or different;
   - **small:** an error message on unusual input, a cosmetic flaw.
4. **Cost of the fix?** Work out the smallest fix. Use what the codebase
   or a library already defines (a validator, an allowlist, a type, a
   constant); never write a guard by hand for a rule that is defined
   elsewhere. The fix has a cost when it does any of these:
   - changes behaviour the plan, the spec or the operator asked for;
   - changes results beyond correcting the defect, or makes a result less
     accurate;
   - makes anything slower or adds work per request or row;
   - adds validation, configuration, an abstraction, a dependency or a
     process step;
   - contradicts a decision the operator made;
   - reaches beyond the code or section the finding names.

## Three outcomes

| Outcome | When | What you do |
|---|---|---|
| **Fix** | True, reached, and the fix has no cost. | Apply it. |
| **Decline** | Not true. Or not reached. Or reaching it needs improbable timing (two events landing in the same instant). Or the consequence is small and it is rarely reached. Or the consequence is small and the fix has a cost. | Change nothing. Give the reason in one line. |
| **Operator's decision** | True, reached, the consequence is real or severe, and the fix has a cost. Or you cannot check whether it is true. | Change nothing. Present the decision. |

A severe consequence is not declined for being rare: it is Fix when the
fix has no cost, otherwise Operator's decision. The one exception is a
finding that needs improbable timing (two events landing in the same
instant): Decline it, and name the two events in the reason. A race
that normal use would hit is not improbable timing.

The reviewer's labels (Critical, Important, Minor) do not choose the
outcome; the four checks do.

Applying a fix:

- **`code`:** fix the code, run the narrowest tests for the fix, and
  commit. The full suites wait for the operator's word.
- **`specs-and-plans`:** edit the plan or spec. For check 2, "reached"
  means an implementer following the plan would hit it, or the software
  built from it would meet it in real use. For an `Unverified` line,
  check the claim yourself and treat a false claim as a finding.

## Order of work

1. Rule on every finding before changing anything.
2. Apply every Fix.
3. Report to the operator, with every Operator's decision in the same
   message. Do not wait on a decision before fixing the rest.

## Report to the operator

Give the verdict line, then three lists. Leave out an empty list.

```
Fixed
- <finding name>: <what changed>

Declined
- <finding name>: <not true | not reached | improbable timing | small
  consequence>, <the fact that shows it>

Needs your decision
<finding name>
- What the reviewer found: <in plain words, no jargon>
- How it happens: <the trigger, and how often real use reaches it>
- If we change it: <what changes in behaviour, results, speed or code>
- If we leave it: <what happens, and to whom>
- Recommendation: <change it | leave it>, because <reason>
```

Then return to the handoff.
