# Daily Shutdown

Review daily wins and select next-day carryovers within a time budget. Compare task value and effort to produce a feasible sign-off plan.

Summarizes wins and proposes next-day carryovers with effort estimates and a sign-off checklist.

## Run the example

From the repository root, using Python 3.11 or newer.

~~~sh
python3 shutdown/run.py shutdown/example.json --date 2027-01-01
~~~

The command prints a Markdown review. Add `--output review.md` to save it locally. Edit a copy of [example.json](example.json) to use your own data.

## Inputs and behavior

The example JSON defines the fields consumed by [the shared engine](../personal_agents.py). Dates use YYYY-MM-DD. The supplied date controls time-sensitive results. The engine runs locally with no API key or network connection. Review generated suggestions before acting.

This version uses structured input. Connectors for live calendars, inboxes, messaging, screen recordings and external services are not included. It does not send messages, change calendars, close tabs or make purchases. Keep personal input files outside version control.

## Verify

~~~sh
python3 -m unittest -v test_personal_agents
~~~

## Additional review controls

Carryovers respect tomorrow_minutes and priority. Tasks exceeding the budget remain in the backlog.

## Decision support

A bounded capacity optimizer selects the highest-value carryovers within `tomorrow_minutes`. Optional task `value` overrides priority-based value.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
