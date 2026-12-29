# Meeting Prep & Context Briefing

Prepare a five-point brief before an external meeting using recent correspondence, notes and optional news. Review evidence coverage and suggested questions before the call.

**Walk into the pilot review knowing what Maya requested and which decision is still open.** The agent looks ahead 30 minutes and prepares a five-bullet Markdown brief for each external meeting. Optional email delivery sends it to your own mailbox.

## Reproduce the Northwind call

Follow the [shared setup](../PRODUCTIVITY.md), then run from the repository root.

```sh
python -m meeting_prep meeting_prep/example --at 2027-01-04T09:00:00+00:00
```

Open the generated file in meeting_prep/example/briefs. The included fictional event starts at 09:30 UTC.

- **Attendees** — maya@northwind.test
- **Latest email** — Maya asks for the baseline defect rate and a site owner.
- **Notes** — The customer requested a two-site pilot.
- **Recent headline** — Northwind opens a second lab.
- **Ask** — Who owns the pilot acceptance criteria?

## Use your own calendar

```sh
mkdir -p private/meetings/mail private/meetings/notes
export AGENT_TZ=America/New_York
export MY_DOMAIN=your-company.example
# Add private/meetings/calendar.ics or configure CALENDAR_URL first.
python -m meeting_prep private/meetings --watch 60
```

Replace MY_DOMAIN with your exact internal email domain. Add exported messages to mail/ and Markdown or text notes to notes/. Include the attendee email address on the relevant note line. See [mail, SMTP and RSS settings](../PRODUCTIVITY.md) to enable optional connections before starting the watcher.

## How context is selected

[The briefing code](brief.py) expands recurring calendar entries, ignores cancelled and all-day events, and looks for external organizers or attendees. It matches email addresses across From, To and Cc and selects the newest dated message. The first two matching note lines are included. The first label of each external email domain is compared with RSS headlines published in the past 30 days. Verify matches, especially for generic email domains. The closing prompt comes from the event description or a default decision question.

The brief filename identifies the event UID and start time. Existing files suppress repeat sends. Rescheduling creates a new occurrence. Deleting the file permits regeneration and can resend email. Delivery and disk writes are separate operations, so a crash between them can cause a repeat. Start with local delivery and inspect the output before enabling SMTP.

[Example calendar](example/calendar.ics) · [Example notes](example/notes/pilot.md) · [Tests](../test_productivity.py)

## Additional review controls

Questions found in matching notes and emails now inform the closing ask.

## Decision support

The brief includes evidence coverage and ranked contextual notes. Connected mail remains read-only except for the explicitly configured self-addressed SMTP delivery.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
