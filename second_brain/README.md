# Second-Brain Auto-Linker

Organize Markdown inbox notes into linked, tagged copies while preserving the originals. Audit related-note scores and find notes with no incoming links.

**Find the earlier idea that belongs beside today's note.** The example turns two rough bullets about supplier delays into a linked note pointing to an older observation about assembly buffers.

## Try the example

After [setup](../PRODUCTIVITY.md), run **python -m second_brain second_brain/example** from the repository root. Compare [the original](example/Inbox/Planning.md) with example/generated/Inbox/Planning.md. Open example/generated/index.md for the tag index.

## Watch a Markdown vault

Point the agent at a vault with Inbox/ for capture and Library/ for existing notes. Use AGENT_TZ as described in setup.

~~~sh
python -m second_brain private/vault --watch 60
~~~

Open the workspace as an Obsidian vault. The generated copies use paths relative to the vault root. Exported Markdown from other apps can be placed in the same folders.

## Why did these notes link?

The agent normalizes common bullet markers outside fenced code and assigns up to four frequent terms as tags. It ranks other notes by shared words, discounts common terms and favors focused notes. Each of the top three matches includes shared terms and an excerpt. Compare [Resilience](example/Library/Resilience.md) with [Discovery](example/Library/Discovery.md).

Source notes remain untouched. Removed inputs drop out of the index, though their older generated copies remain on disk. Matching uses vocabulary, so synonyms and very short terms can be missed. Large vaults require more time because polling rescans the collection.

[Organizer](__main__.py) · [Ranking](../fieldwork.py) · [Preservation tests](../test_fieldwork.py)

## Additional review controls

The linked copies flag notes whose generated tags have no shared vocabulary elsewhere in the vault.

## Decision support

The generated link audit records ranked note links and identifies notes with no incoming links.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
