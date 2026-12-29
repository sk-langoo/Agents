"""Write a new flashcard workspace after grading. Never overwrite the source."""
import argparse
from datetime import date
import json
from pathlib import Path
from personal_planning import cards


def apply_grades(data, grades, today):
    import copy
    result = copy.deepcopy(data)
    by_id = {str(c['id']): c for c in result['cards']}
    if len(by_id) != len(result['cards']):
        raise ValueError('Duplicate card IDs')
    unknown = set(grades) - by_id.keys()
    if unknown:
        raise ValueError('Unknown card IDs: ' + ', '.join(sorted(unknown)))
    for key, grade in grades.items():
        if grade not in range(6):
            raise ValueError('Grade must be 0–5')
        card = by_id[key]
        # Evaluate even a card reviewed ahead of its scheduled date.
        card['grade'] = grade
        card['due'] = today.isoformat()
        finding = cards({'cards': [card], 'daily_limit': 1}, today)[0]['metrics']
        card.update(due=finding['proposed_due'], interval=finding['proposed_interval'],
                    ease=finding['proposed_ease'])
        card.pop('grade')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path, help='New file; must not exist')
    parser.add_argument('--grade', action='append', required=True, metavar='ID=0..5')
    parser.add_argument('--date', type=date.fromisoformat, default=date.today())
    args = parser.parse_args()
    try:
        grades = {}
        for entry in args.grade:
            key, value = entry.split('=', 1)
            if key in grades:
                raise ValueError('Duplicate grade: ' + key)
            grades[key] = int(value)
        result = apply_grades(json.loads(args.input.read_text()), grades, args.date)
        with args.output.open('x', encoding='utf8') as stream:
            json.dump(result, stream, indent=2, ensure_ascii=False)
            stream.write('\\n')
    except (ValueError, OSError, KeyError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
