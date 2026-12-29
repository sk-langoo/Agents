# Decision Journal & Devil’s Advocate

Record decisions, assumptions and alternatives. Schedule outcome reviews and score recorded predictions when confidence and results are available.

Records rationale, predictions and assumptions. Produces a counterquestion and a review date approximately six months later.

## Run the example

From the repository root, using Python 3.11 or newer.

~~~sh
python3 decisions/run.py decisions/example.json --date 2027-01-01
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

Optional alternatives and risks appear beside the assumption challenge. Record actual to include an outcome comparison at review.

## Decision support

Optional `confidence` (0–1) and boolean `outcome` produce a Brier score. Record alternatives, risks and disconfirming evidence for review.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
