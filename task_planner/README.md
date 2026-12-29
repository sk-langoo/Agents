# Brain-Dump & Task Prioritization

Turn messy task captures into proposed focus blocks. The planner respects calendar conflicts, daily capacity and dependencies, and explains what remains in the backlog.

**Capture the thought now. Decide when to do it later.** Drop short notes or audio recordings into an inbox. The planner estimates effort and fits tasks around your calendar. You review the Markdown plan and choose whether to import the proposed blocks.

## Try a busy Monday

Complete the [shared setup](../PRODUCTIVITY.md) and run from the repository root.

```sh
python -m task_planner task_planner/example --at 2027-01-04T09:00:00+00:00
```

The [inbox](example/inbox/monday.txt) contains a proposal, groceries, a dentist call and an idea. A meeting occupies 09:30–10:30. The urgent proposal needs an uninterrupted hour, so it starts at 10:30. Smaller tasks fill the earlier gap. Pottery stays in the backlog.

## Capture throughout the day

```sh
mkdir -p private/tasks/inbox
export AGENT_TZ=America/New_York
# Add private/tasks/calendar.ics or configure CALENDAR_URL first.
python -m task_planner private/tasks --watch 60
```

Save messages as UTF-8 .txt files. Separate tasks with newlines, punctuation or commas. Add explicit durations such as 45 min or 2 hours. Remove completed items from the inbox. Optional voice capture accepts .wav, .m4a and .mp3 files with the Whisper CLI and FFmpeg installed. Install openai-whisper in the active environment and make ffmpeg available on PATH. The first transcription may download the base model. Transcriptions remain beside recordings as text files.

## Review the schedule

- **plan.md** lists tasks, categories, estimates and unscheduled items.
- **focus.ics** contains proposed events. Import into a separate calendar after review. Replace earlier proposals to avoid duplicates. The agent never writes to your calendar account.

[Scheduling rules](plan.py) rank urgent or today first, then tomorrow, then remaining tasks. Those words express priority, not strict deadlines. Work, Personal, Errands and Someday are keyword categories. Unspecified durations default to 15, 30 or 60 minutes. Tasks are placed whole at the earliest free quarter hour between 09:00 and 17:00 on weekdays over seven calendar days. Someday and oversized tasks stay unscheduled. The plan is rebuilt on each scan. Check ambiguous text and estimates before importing.

[Example calendar](example/calendar.ics) · [Conflict tests](../test_productivity.py)

## Additional review controls

FOCUS_MINUTES sets the daily selection budget (default 240). Deferred tasks remain in the backlog.

## Decision support

An optional workspace `planning.json` supplies working hours and exact-text dependencies. Proposals respect daily focus capacity and calendar conflicts. See `schedule-review.json` for backlog reasons.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
