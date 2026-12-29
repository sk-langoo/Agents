# Weekly Review & Habit Coach

Compare completed milestones and calendar time with quarterly goals. Review goal trajectory and choose three adjustments for the coming week.

**Did this week move the quarter forward?** Compare the milestones you finished with the time you scheduled. A full calendar and a productive week can tell different stories.

## Friday walkthrough

After [setup](../PRODUCTIVITY.md), run from the repository root.

~~~sh
python -m weekly_review weekly_review/example --at 2027-01-08T17:00:00+00:00
~~~

Open example/generated/review.md. The pilot has one completed milestone out of six and one hour on the calendar against four planned. The coach recommends protecting Tuesday morning for acceptance tests. Research has a completed interview but no matching calendar entry. That discrepancy is worth checking.

## Make the feedback loop yours

| Input | How to maintain it |
|---|---|
| [goals.json](example/goals.json) | Give each goal a quarterly milestone target, weekly hours, calendar keywords and a concrete next action. |
| [completed.csv](example/completed.csv) | Export one completed milestone per row. Use ISO dates and exact goal names. |
| [calendar.ics](example/calendar.ics) | Export your schedule or configure CALENDAR_URL. |
| [journal](example/journal/) | Add one YYYY-MM-DD.md file per day. |

Run **python -m weekly_review private/week --watch 900** with AGENT_TZ set to refresh on Friday evenings. Leave the process running. Omit --watch for immediate review.

The seven-day window includes today through the current time and six prior local dates. Quarterly progress resets at the calendar quarter boundary. The first matching goal receives each event. Concurrent categories share elapsed time equally. All-day, cancelled and transparent events are excluded. Calendar time is a proxy for effort. The coach ranks unfinished goals by hours below plan, then fills remaining suggestions with review habits.

[Inspect the logic](__main__.py) · [Overlap and date tests](../test_fieldwork.py)

## Additional review controls

The review shows signed hours above or below each goal’s weekly plan.

## Decision support

The generated goal trajectory compares completed milestones with expected quarter-to-date pace.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
