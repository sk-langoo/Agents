# First-Draft Document & Deck Builder

Turn a brief and background documents into an editable decision memo and slide talking points. Trace claims to source matches and identify evidence gaps.

**Start a decision memo and a presentation from the same evidence.** Give the builder a short outline and background documents. It produces two editable Markdown files with citations and visible research gaps.

## Try the pilot proposal

After [setup](../PRODUCTIVITY.md), run **python -m first_draft first_draft/example** from the repository root.

| Output in example/generated/ | What to inspect |
|---|---|
| memo.md | Executive summary, sections, supporting excerpts and decision-owner placeholders |
| slides.md | Title slide, a slide per point, presenter notes and discussion prompts separated by horizontal rules |

The [brief](example/brief.md) asks about missed deliveries. The [background file](example/background/observations.md) supplies eight missed deliveries in April. The sponsorship section has no matching evidence and gets an explicit gap marker.

## Bring a rough brief

Create private/draft/background/ with Markdown or plain-text documents. Separate paragraphs with blank lines. Put a title and one point per line in private/draft/brief.md. For speech, supply memo.wav instead and install the optional openai-whisper CLI and FFmpeg. The base model may download on first use. Text takes precedence.

Run **python -m first_draft private/draft** after setting AGENT_TZ. Copy drafts elsewhere before editing.

The summary uses the opening points. Each section retrieves up to two paragraphs by vocabulary overlap and cites the filename and paragraph number. Review excerpts in context. This is a template-based first pass with slide talking points. It produces Markdown rather than a finished PowerPoint file.

[Builder](__main__.py) · [Retrieval](../fieldwork.py) · [Citation tests](../test_fieldwork.py)

## Additional review controls

The memo now includes an evidence coverage section listing points without matching background vocabulary.

## Decision support

The evidence map records ranked source matches and flags unsupported points for review.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
