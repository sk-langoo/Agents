# Personal SOP Builder

Convert task steps into a delegation-ready procedure. Order dependencies, detect cycles and identify missing owners or acceptance checks.

Converts ordered checklist steps into an operating procedure with owners and verification checks.

## Run the example

From the repository root, using Python 3.11 or newer.

~~~sh
python3 sops/run.py sops/example.json --date 2027-01-01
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

Optional failure fields add exception instructions at the relevant step.

## Decision support

Optional step IDs, `depends` and `minutes` enable dependency ordering, cycle detection and delegation readiness checks.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
