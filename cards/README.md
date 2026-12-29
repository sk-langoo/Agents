# Learning & Flashcard Synthesizer

Review due flashcards and record recall grades to propose new intervals. Save graded cards to a new workspace without overwriting the source.

Surfaces due questions and answers from a saved card deck for a daily review.

## Run the example

From the repository root, using Python 3.11 or newer.

~~~sh
python3 cards/run.py cards/example.json --date 2027-01-01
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

Due cards are ordered by due date and capped with daily_limit (default 10). The report counts the full due queue.

## Decision support

The report proposes intervals and ease factors. Use [card_review.py](../card_review.py) to save grades to a new workspace with `--grade ID=0..5`.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
