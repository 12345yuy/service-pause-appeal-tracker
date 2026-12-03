# service-pause-appeal-tracker

A small shell for one incident-tracking discipline: **when a cloud
service is suspended, track the pause and the appeal as timestamps,
and derive the state from those timestamps — never from memory.**
It records when the service was paused, when the appeal was
submitted, when the lift is expected, and which actions were deferred
until after the lift, so the "what do we retry now?" question always
has a timestamped answer.

This is a **shell only**: structure, config shape, pure state
functions, and design notes. It is not an incident-response platform,
and it never marks a deferred action due on the expected date alone.

## Where the idea comes from

This shell is distilled from a real incident in early December 2026:
a cloud jump-host machine was paused by its platform for abuse, an
appeal was sent the same day with an expected lift the next day, and
two jobs (a retry and a health check) had to wait for the lift. The
work that mattered was not the appeal itself but the bookkeeping:
the pause time, the appeal time, the expected lift, and the deferred
queue had to live in one place, or the retry would either fire too
early (against a still-paused service) or be forgotten after the
lift.

The differentiating point of this shell is the combination, not any
single field: "pause time — appeal submitted — expected lift —
deferred actions due only after a recorded lift" as one derived
state machine. Generic incident checklists cover triage and review;
none of them model a suspension appeal with a deferred-retry queue.

## Design notes

- **States (derived, in `pause_state()`):** `paused`,
  `appeal_submitted`, `lift_expected`, `overdue`, `lifted`. The
  state is computed from timestamps only — it is never stored as a
  free-form string. `lifted` wins over everything else; past the
  expected lift with no recorded lift is `overdue`, with or without
  an appeal.
- **Deferred actions become due only on a recorded lift.** A
  deferred action is never due on the expected date alone — the
  expectation is a forecast, the lift is a fact. `due_deferred_actions()`
  returns the queue only when the state is `lifted`.
- **Naive timestamps are UTC.** `hours_until_lift()` returns `None`
  when no expected lift is set, so "no forecast" is visible instead
  of defaulting to zero.
- **Pure functions vs I/O.** State derivation, the lift countdown,
  the due-action rule, and the summary are pure; loading the records
  file and the CLI live below the `# --- I/O ---` marker.
- **No real data.** Only `example-cloud` and placeholder timestamps
  appear. Real service names and dates belong in the untracked
  records file, never in the repo.

## Usage

```bash
python3 src/service_pause_appeal_tracker.py --records /tmp/records.json --out /tmp/enriched.json
```

`/tmp/records.json` is a JSON list of records, each with `service`,
`paused_at`, optional `appeal_at`, `expected_lift_at`, `lifted_at`
(all ISO-8601), and `deferred_actions` (action names to retry after
the lift). `--now` accepts an ISO-8601 time (default: current UTC).
The output JSON holds per-record `state`, `hours_until_lift`, and
`due_deferred_actions`, plus a `summary` (counts per state, total
records, total due actions).

## Tests

Tests cover only the pure functions — the state derivation is the
part that must not be wrong:

```bash
python3 -m unittest discover -s test -t .
```

9 tests: `paused` with no dates, `appeal_submitted`,
`lift_expected` before the deadline, `overdue` past the expected
lift with and without an appeal, `lifted` overriding everything,
deferred actions due only when lifted, the lift countdown (positive
and `None`), and summary counts including total due actions.

## License

MIT — see `LICENSE`.
