# Deep-Work Gatekeeper

Merge overlapping focus blocks and separate urgent messages from queued work. Review proposed status, reply and escalation guidance before applying it.

Creates focus status and reply suggestions and separates urgent messages. Supply calendar blocks and messages as JSON.

## Run the example

From the repository root, using Python 3.11 or newer.

~~~sh
python3 focus/run.py focus/example.json --date 2027-01-01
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

Focus intervals are checked for reversed times and overlaps before you use the proposed status.

## Decision support

Overlapping focus intervals are merged. The report separates urgent messages from queued suggestions and shows the proposed escalation channel.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
