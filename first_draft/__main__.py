import re
import subprocess
import tempfile
from pathlib import Path
from fieldwork import related, save
from productivity import run


def draft(root, now, demo):
    brief = root / 'brief.md'
    if brief.exists():
        raw = brief.read_text()
    else:
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(['whisper', str(root / 'memo.wav'), '--model', 'base',
                            '--output_format', 'txt', '--output_dir', tmp], check=True, timeout=600)
            raw = (Path(tmp) / 'memo.txt').read_text()
    points = [s.strip(' #*-') for s in re.split(r'\n+|;\s*|(?<=[.!?])\s+', raw) if s.strip(' #*-\n')]
    if not points:
        raise ValueError('Empty project brief')
    title = points.pop(0) if len(points) > 1 else 'Decision brief'
    records = [(f'{p.name} §{i}', para.strip()) for p in sorted((root / 'background').glob('*'))
               if p.suffix in ('.txt', '.md') for i, para in enumerate(p.read_text().split('\n\n'), 1) if para.strip()]
    summary = ' '.join(s.rstrip('.') + '.' for s in points[:2])
    doc = ['# ' + title, '## Executive summary', summary]
    slides = ['# ' + title, 'Presenter notes — ' + summary]
    for i, point in enumerate(points, 1):
        hits = related(point, records)[:2]
        evidence = [f'> {text[:400]}  \n> Source — {source}' for _, source, text, _ in hits]
        if not evidence:
            evidence = ['[Evidence needed]']
        heading = ' '.join(point.split()[:7]).rstrip('.')
        lead = f'The proposed action is to {point[0].lower() + point[1:].rstrip(".")}.'
        if hits:
            lead += ' The closest background material concerns ' + ', '.join(hits[0][3][:3]) + '.'
        else:
            lead += ' Confirm this proposal with the project owner before circulation.'
        doc += [f'## {i}. {heading}', lead, *evidence, '**Decision owner / deadline** — [confirm]']
        slides += ['---', '## ' + heading, '- ' + point, 'Presenter notes — ' + evidence[0].removeprefix('> '),
                   'Ask the room which assumption could change this decision.']
    from review_tools import evidence_gaps
    gaps = [point for point, sources in evidence_gaps(points, records) if not sources]
    doc += ['## Evidence to collect', *['- ' + point for point in gaps]] if gaps else ['## Evidence coverage', 'All sections have vocabulary matches. Verify relevance.']
    from workflow_intelligence import draft_review
    import json
    save(root, 'evidence-map.json', json.dumps(draft_review(points, records), indent=2) + '\n')
    save(root, 'memo.md', '\n\n'.join(doc) + '\n')
    save(root, 'slides.md', '\n\n'.join(slides) + '\n')


if __name__ == '__main__':
    run(draft)
