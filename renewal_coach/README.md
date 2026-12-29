# Personal Life Admin & Renewal Negotiator

Track notice dates for subscriptions, trials, leases and warranties. Produce review reminders and editable vendor drafts, ordered by urgency.

**Catch the notice period before the next charge.** Turn dated renewal messages into a review queue, calendar reminders and editable vendor requests. You decide whether to send anything.

## Run the sample

After [setup](../PRODUCTIVITY.md), run from the repository root.

~~~sh
python -m renewal_coach renewal_coach/example --at 2027-01-08T17:00:00+00:00
~~~

Open example/generated/review.md and preview reminders.ics. The [fictional inbox](example/mail/) contains three decisions.

| Vendor | Date | Suggested action |
|---|---|---|
| Pine Broadband | Jan 16 | Ask for a lower rate and full price before agreeing |
| Paper Studio | Jan 22 | Review the cancellation draft on Jan 8 |
| Echo Camera | Mar 5 | Confirm warranty claim documentation |

## Watch your inbox

Add exported .eml files to private/admin/mail/ or configure the shared read-only IMAP connection. Run **python -m renewal_coach private/admin --watch 3600** with AGENT_TZ set.

Use messages with a Date header and explicit ISO dates. For example, **Vendor: Paper Studio; Reference: T1; Started: 2027-01-01; 21-day trial**. Supported cues include Renews on, Expires, Ends and Cancel by. An explicit cancellation deadline takes priority. Include a stable reference so newer mail can supersede an earlier notice.

The agent schedules an all-day reminder 14 days before each upcoming date, with a display alarm nine hours after midnight. Inside that window it creates a catch-up reminder for today. Import the calendar file and confirm your calendar honors alarms. Reimport changes into a replacement calendar. Past dates and unknown deadlines require review.

Vendor messages are drafts. Verify notice rules, local cutoff times, eligibility and delivery instructions against the original agreement. The parser handles English email bodies and a limited set of date formats. It cannot cancel a contract or submit a dispute.

[Deadline rules](__main__.py) · [Reminder tests](../test_fieldwork.py)

## Additional review controls

Past deadlines now appear in the verification queue for checking changed terms.

## Decision support

The renewal risk report orders notices by days remaining for review.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
