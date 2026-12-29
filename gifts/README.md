# Gift & Occasion Concierge

Rank saved gift options against occasion dates, budgets and interests. Review shortlisted links and price headroom before purchasing.

Finds occasions within 21 days and filters recorded gift ideas by budget, including their supplied purchase links.

## Run the example

From the repository root, using Python 3.11 or newer.

~~~sh
python3 gifts/run.py gifts/example.json --date 2027-01-01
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

Eligible gifts are filtered for availability and budget, then ranked by recorded tags. Missing choices are flagged.

## Decision support

Optional occasion `interests` and gift `tags` rank available HTTPS options within budget. Verify current price and delivery.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
