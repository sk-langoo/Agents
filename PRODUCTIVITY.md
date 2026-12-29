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

## Decision support and review outputs

The local agents now produce structured review evidence alongside their existing outputs. Scores and proposals are deterministic and require human review. They do not authorize external actions.

| Workflow | New review output |
|---|---|
| Read-It-Later | Cross-project source coverage and missing search terms |
| Meeting prep | Evidence coverage and ranked contextual notes in the brief |
| Task planner | Dependency-aware seven-day proposals and backlog reasons in `schedule-review.json` |
| Receipt tracker | Subscription baseline, change and review threshold in the workbook |
| Weekly review | `generated/goal-trajectory.json` with quarter-to-date pace |
| Second brain | `generated/link-audit.json` with ranked links and orphan notes |
| First draft | `generated/evidence-map.json` with source matches and gaps |
| Travel | `generated/transit-risk.json` with overlapping transit holds |
| Renewal coach | `generated/renewal-risk.json` ordered by notice proximity |

### Task scheduling

Set `FOCUS_MINUTES` to the daily maximum (default 240). An optional `planning.json` in the workspace can specify `start` and `end` as local HH:MM, and `dependencies` as a mapping of exact task text to lists of prerequisite task texts. The scheduler respects calendar conflicts, weekday working hours, daily capacity and dependency order. It reports infeasible work. ISO dates in task text are surfaced for review, and are not hard deadlines.

### Personal planning

The ten JSON-based agents produce advisory Markdown by default. Add `--insights-json PATH` for machine-readable findings, `--legacy-summary` for the original summary, or `--feedback PATH` with a JSON list of subject names to suppress reviewed findings. See each folder for examples.

Review a card and save a new workspace without overwriting the source.

~~~sh
python3 card_review.py cards/example.json /tmp/cards-reviewed.json --grade 1=4 --date 2027-01-01
python3 cards/run.py /tmp/cards-reviewed.json --date 2027-01-03
~~~

The planning engine supports optional contact cadence and do-not-contact flags, decision confidence and outcomes, meal ingredient exclusions, SOP dependency IDs, gift interests, card grades, business-day return windows, project dependency float and shutdown task value. Example inputs remain usable without these fields.

### Verification

~~~sh
python -m unittest -v test_productivity test_fieldwork test_personal_agents test_review_tools test_integration_contracts test_advanced_workflows
python -m unittest discover -s Read-It-Later -v
~~~

GitHub Actions runs these checks on Python 3.11 and 3.12. Calendar and rebate checks run separately. Public weather smoke checks contact Open-Meteo. Private account connections still require your own configuration and separate verification.
