# Package & Return Deadline Tracker

Calculate return deadlines and shipping handoff dates from supplied policies. Account for business days and holidays when specified.

Calculates deadlines from delivery dates and supplied return windows. Surfaces five-day warnings and portal links.

## Run the example

From the repository root, using Python 3.11 or newer.

~~~sh
python3 returns/run.py returns/example.json --date 2027-01-01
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

Warnings distinguish expired, due-today and upcoming return deadlines.

## Decision support

Optional `business_days`, `holidays` and `shipping_lead_days` support business-day deadlines and earlier handoff reminders. Confirm the retailer policy.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
