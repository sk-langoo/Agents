# Agents

Small, practical AI-agent projects with synthetic data and reproducible local demos.

## Projects

- [Relationship & Network Nurturer](relationships/) — Flags 60-day gaps and upcoming milestones using recorded contact history. Drafts a personal check-in for review.
- [Decision Journal & Devil’s Advocate](decisions/) — Records rationale, predictions and assumptions. Produces a counterquestion and a review date approximately six months later.
- [Smart Meal Planner](meals/) — Plans seven days around supplied away dates, consumes pantry quantities and groups missing ingredients by aisle.
- [Deep-Work Gatekeeper](focus/) — Creates focus status and reply suggestions and separates urgent messages. Supply calendar blocks and messages as JSON.
- [Personal SOP Builder](sops/) — Converts ordered checklist steps into an operating procedure with owners and verification checks.
- [Gift & Occasion Concierge](gifts/) — Finds occasions within 21 days and filters recorded gift ideas by budget, including their supplied purchase links.
- [Learning & Flashcard Synthesizer](cards/) — Surfaces due questions and answers from a saved card deck for a daily review.
- [Package & Return Deadline Tracker](returns/) — Calculates deadlines from delivery dates and supplied return windows. Surfaces five-day warnings and portal links.
- [Project Pre-Mortem](premortem/) — Checks ownership, stakeholders, date order and dependency timing to produce a kickoff risk checklist.
- [Daily Shutdown](shutdown/) — Summarizes wins and proposes next-day carryovers with effort estimates and a sign-off checklist.

| Agent | Input | What you get |
|---|---|---|
| [Weekly Review & Habit Coach](weekly_review/) | Goals, completed tasks, calendar and journal | Friday progress review and three actions |
| [Second-Brain Auto-Linker](second_brain/) | Markdown vault | Tagged copies, related ideas and a searchable index |
| [First-Draft Builder](first_draft/) | Brief or voice memo plus background notes | Decision memo and slide-by-slide speaker notes |
| [Travel & Logistics Concierge](travel_concierge/) | Booking emails and optional status feeds | Trip timeline, packing advice and transit holds |
| [Life Admin & Renewal Coach](renewal_coach/) | Trial, contract and warranty emails | Deadline alerts and vendor drafts |

[Run the examples locally](PRODUCTIVITY.md) · [Review the workflow tests](test_fieldwork.py)

### More agents

- [Prometheus](PROMETHEUS/) — manufacturing decision tools with evidence-based sandbox authorization.
- [Google Calendar Autonomous Agent](Google%20Calendar%20Autonomous%20Agent/) — calendar automation.

- [Meeting Prep & Context Briefing](meeting_prep/) — five bullets before a client call, grounded in email, notes and recent headlines.
- [Brain-Dump & Task Prioritization](task_planner/) — turn a stream of thoughts into a proposed calendar with protected focus time.
- [Personal Finance & Receipt Tracker](receipt_tracker/) — review subscription increases and possible duplicate charges in Excel.

- [Read-It-Later Synthesis Agent](Read-It-Later/README.md) — monitors a reading folder and connects articles, newsletters and PDFs to project questions. Includes an offline example and optional local AI synthesis.

- [Rebate Investigation Agent](Rebate%20Investigation%20Agent/README.md) — a Python and OpenAI Agents SDK prototype for investigating customer rebates. Its spreadsheet-backed demo and unit tests run without an API key. Using the AI agent is optional and requires your own OpenAI API key.

Each project README includes setup instructions and scope. The examples use fictional data.

All sample customer and transaction data is fictional. This repository is for learning and demonstration, not production financial decisions.

Licensed under the MIT License; see [LICENSE](LICENSE). 
