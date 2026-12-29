# Running the productivity agents

[Meeting prep](meeting_prep/) · [Task planner](task_planner/) · [Receipt tracker](receipt_tracker/)

Use Python 3.11 or newer. Run all commands from the repository root. These agents share [calendar and mailbox readers](productivity.py). Each example has its own fictional workspace. No model, calendar account or email login is needed to try the included text examples.

```sh
git clone https://github.com/sk-langoo/Agents.git
cd Agents
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-productivity.txt
python -m unittest -v test_productivity test_fieldwork
```

## Connect only what you need

Create the private folders shown in each project guide. Example mode is selected by a directory named **example** and disables remote calendars, mail and news. Choose another name for your personal workspace. Use a separate terminal per agent and configure only the environment variables it needs.

| Setting | Purpose |
|---|---|
| AGENT_TZ | Required for private runs. Use an IANA name such as America/New_York. Floating calendar times use this zone. |
| CALENDAR_URL | Optional private HTTPS iCalendar feed. Otherwise supply calendar.ics in the workspace. Feed freshness depends on your provider. |
| IMAP_HOST | Optional TLS mailbox server on port 993. Local mail/*.eml files work independently. |
| MAIL_USER, MAIL_PASSWORD | Mailbox address and provider-approved app password. Supply through a local secret manager. OAuth-only providers require exported files instead. |
| MAIL_FOLDER | Defaults to INBOX. Point to a dedicated folder for a smaller search scope. |
| SMTP_HOST | Meeting agent only. Enables delivery to MAIL_USER through SMTP over TLS on port 465 with the same credentials. |
| NEWS_RSS | Optional HTTPS RSS 2.0 feed, ideally curated for your industry. |

The mailbox reader opens a single folder read-only and fetches the last 200 messages by mailbox order on each scan. Older or sent messages can be added as local .eml exports. This is a rolling window. For large imports use local files. Set --watch to a polling interval in seconds, minimum 15. Leave the process running, or use your own scheduler. Ctrl-C stops polling. A sleeping machine can miss a meeting. A failed polling cycle prints the exception type and retries. Run once without --watch for detailed troubleshooting.

## Privacy and operating limits

The default examples are local. Connected runs contact the configured providers. Treat exported calendar feeds, transcripts, mail, SQLite files and generated reports as private. Use trusted feeds and protect your workspace with local access controls. The private/ directory is ignored by Git. Review generated Markdown before opening links. Avoid running multiple writers against one workspace. The agents use explicit rules so a reviewer can trace each decision. They do not require paid inference.

## Five more workflows

Run from the repository root after setup. These examples use UTC and fictional January 2027 records. Open the generated/ subfolder inside each example to inspect the result.

~~~sh
python -m weekly_review weekly_review/example --at 2027-01-08T17:00:00+00:00
python -m second_brain second_brain/example
python -m first_draft first_draft/example
python -m travel_concierge travel_concierge/example
python -m renewal_coach renewal_coach/example --at 2027-01-08T17:00:00+00:00
~~~

For personal runs, build a separate workspace under private/ using the example layout. Replace fictional inputs before connecting accounts. Keep edits outside generated/ because each run can replace output files. Run with --watch 300 for five-minute polling. Weekly review watches only on Fridays from 17:00 local time. All agents also support one-shot execution. The calendar exports are snapshots. Review them before importing into a separate calendar and replace old holds when bookings change. No agent in this group sends mail or writes to an external calendar.

[Weekly review](weekly_review/) · [Notes](second_brain/) · [Drafts](first_draft/) · [Travel](travel_concierge/) · [Renewals](renewal_coach/)
