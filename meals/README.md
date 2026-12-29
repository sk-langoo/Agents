# Smart Meal Planner

Plan a week of meals around away dates, pantry stock and ingredient exclusions. Review the proposed menu and aisle-grouped shopping needs.

Plans seven days around supplied away dates, consumes pantry quantities and groups missing ingredients by aisle.

## Run the example

From the repository root, using Python 3.11 or newer.

~~~sh
python3 meals/run.py meals/example.json --date 2027-01-01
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

The planner penalizes immediate recipe repetition while consuming pantry quantities and aggregating purchases.

## Decision support

Add `exclude_ingredients` to exclude recipes. A bounded seven-day search balances pantry consumption, missing ingredients and repetition. Check dietary suitability yourself.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
