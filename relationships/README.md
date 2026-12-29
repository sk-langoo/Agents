# Relationship & Network Nurturer

Rank overdue check-ins using contact cadence, importance and upcoming milestones. Respect do-not-contact preferences and prepare drafts for review.

Flags 60-day gaps and upcoming milestones using recorded contact history. Drafts a personal check-in for review.

## Run the example

From the repository root, using Python 3.11 or newer.

~~~sh
python3 relationships/run.py relationships/example.json --date 2027-01-01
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

Outreach is ranked by contact gap, upcoming milestones and optional importance.

## Decision support

Optional `cadence_days`, `importance` and `do_not_contact` control outreach ranking and exclusions.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
