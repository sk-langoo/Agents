# Read-It-Later Synthesis Agent

Connect saved articles, newsletters and PDFs to project questions. Review cited excerpts, missing topics and cross-project sources in a local reading brief.

Drop articles, newsletters, PDFs and links into one folder. Get a Markdown reading brief organized around the decisions on your desk. One source can matter to several projects.

[Read the sample brief](example/briefing.md) · [Edit the project profile](example/projects.json) · [Inspect the agent](agent.py)

The fictional example connects a supplier delay to a maintenance window. A planner who follows both topics sees the same source under both questions. Shared terms point to connections worth checking. They do not establish agreement between authors.

## Try it in a minute

Start in this directory with Python 3.11 or later. The example runs without an API key.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python agent.py example
python -m unittest -v
```

Open [example/briefing.md](example/briefing.md). Each S-number points to an entry in the source index.

## Make it yours

```sh
mkdir -p personal/inbox
cp example/projects.json personal/projects.json
python agent.py personal --watch 30
```

Edit the project names, questions and keywords in the copied JSON. Save material directly in personal/inbox. Keep each article in its own file. Every 30 seconds the agent checks for new, modified or removed files and profile changes. Open personal/briefing.md to read the latest result. Ctrl-C stops monitoring. The personal directory is ignored by Git.

| Input | How to save it |
|---|---|
| Article or notes | UTF-8 .txt or .md, or saved .html |
| Newsletter | Export an .eml message. Only its body is read. |
| PDF | Text layer required, up to 100 pages. Scans need OCR first. |
| Web article | Put one public HTTPS URL in a .url file and enable --web. |

Run once with web retrieval and an optional local Ollama model already installed on your machine. Replace the model name with yours.

```sh
python agent.py personal --web --model llama3.2
```

Both flags work independently and can be combined with --watch. Web mode contacts publishers and fetches links again on each rebuild. It cannot sign in, render JavaScript or bypass paywalls. A one-shot run refreshes unchanged links.

## How the briefing works

1. Parse readable text, discard very short or long lines, and deduplicate identical normalized sentence sequences.
2. Rank sources by the number of distinct project keywords matched. Within each source, rank sentences by project matches and recurring vocabulary.
3. Show up to two verbatim extracts from each of the five strongest matches per project. List further matches, unrelated readings and skipped files separately.
4. With --model, send only the project profile entry and selected extracts to Ollama on loopback. Ask for a short cross-source interpretation. Missing or unknown S-number citations trigger an extract-only fallback. Check the original text before relying on any inference.

## Boundaries

Use a trusted personal folder. Files and web responses are limited to 8 MB each. Basic destination checks reject private addresses and recheck redirects, but DNS changes and hostile documents are outside this local tool’s security boundary. Avoid confidential links, as URLs appear in the report. Source text may contain misleading instructions. The model has no agent tools. Default mode uses local extractive ranking and makes no web or model requests.

## Additional review controls

The brief lists project keywords with no matching source as research gaps.

## Decision support

The research coverage map shows source coverage, cross-project reuse and missing keywords. These are leads for human review.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
