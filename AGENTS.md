# Fieldbook feedback loop

At the start of a task, read [the project lessons](docs/feedback.md) and the
relevant tests or study protocol. Apply any open check that fits the task.
State what you expect to change and what result would make you reconsider.

## Code changes

1. Reproduce a bug before fixing it. For new behavior, define a small example
   with an expected result. Add a regression test when practical and check
   that it fails for the intended reason.
2. Make the smallest useful change. Rerun that example and the affected suite.
   Check a failure or boundary case. For UI changes, inspect the affected view.
3. Run `./check` for a quick baseline. Use `./check --full` for changes across
   components or release checks. Investigate failures, revise and rerun.
   Report any checks that remain blocked or skipped.

## Study work

1. Before collecting data, record the question, unit, planned denominator,
   exclusions, success criterion and stopping rule in the study protocol.
   Check existing evidence first. Keep recognition offline and require separate
   authorization and consent for new collection.
2. Preserve the original protocol and account for missing, failed and excluded
   observations. Recount the main result independently of the reporting code.
   Separate simulated, supervised and independently verified evidence.
3. Compare with the original criterion. Record the decision, limits and what
   would change the decision in the study results. Label post-hoc ideas exploratory.
   A failed criterion stands even if a different analysis looks better.

## Close the loop

Review the diff against the original expectation. When a correction or finding
changes future work, turn it into a test, protocol check or concise update to
[the project lessons](docs/feedback.md). Resolve or replace outdated guidance
with a link to the new evidence. Skip routine log entries.

In the handoff, say what changed, what you verified, what remains uncertain
and which next action follows. Keep private data, codes and credentials out
of shared notes and test fixtures.
