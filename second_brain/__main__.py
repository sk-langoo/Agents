import re
from fieldwork import related, save, words
from productivity import run


def organize(root, now, demo):
    files = sorted(p for folder in ('Library', 'Inbox') for p in (root / folder).rglob('*.md') if not p.is_symlink())
    records = [(p.relative_to(root).as_posix(), p.read_text()) for p in files]
    index = ['# Knowledge map']
    for key, raw in records:
        if not key.startswith('Inbox/'):
            continue
        tags = ' '.join('#' + tag for tag, _ in words(raw).most_common(4))
        links = related(raw, [(k, v) for k, v in records if k != key])[:3]
        body = []
        fenced = False
        for line in raw.splitlines():
            if line.lstrip().startswith(('~~~', chr(96)*3)):
                fenced = not fenced
            body.append(line if fenced else re.sub(r'^(\s*)[•*+–-]\s+', r'\1- ', line))
        output = ['\n'.join(body), tags, '## Related ideas']
        for _, path, text, terms in links:
            excerpt = next((s for s in text.splitlines() if words(s).keys() & set(terms)), '')
            output.append(f'- [[{path[:-3]}]] · {", ".join(terms[:4])}\n  > {excerpt[:170]}')
        save(root, key, '\n\n'.join(output) + '\n')
        index.append(f'- [[generated/{key[:-3]}]] {tags}')
    save(root, 'index.md', '\n'.join(index) + '\n')


if __name__ == '__main__':
    run(organize)
