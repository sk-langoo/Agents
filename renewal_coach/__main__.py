from datetime import date, timedelta
from email.utils import parsedate_to_datetime
import re
from fieldwork import calendar, save
from productivity import messages, run

DATE = r'(\d{4}-\d\d-\d\d)'


def coach(root, now, demo):
    records, issues = {}, []
    for msg, body in messages(root):
        subject = str(msg.get('Subject', ''))
        text = subject + ' ' + body
        if not re.search('renew|trial|warranty|lease|contract|expir', text, re.I):
            continue
        try:
            vendor = re.search(r'vendor:\s*([^;]+)', body, re.I)
            name = vendor[1].strip() if vendor else str(msg['From']).split('<')[0].strip()
            key = re.search(r'reference:\s*([^;]+)', body, re.I)
            ref = key[1].strip() if key else subject
            if not name or not ref:
                raise ValueError()
            stamp = parsedate_to_datetime(msg['Date']).timestamp()
            if (name, ref) not in records or stamp > records[name, ref][0]:
                records[name, ref] = stamp, text
        except (ValueError, TypeError, AttributeError):
            issues.append(subject)
    reminders, drafts = [], []
    for (name, ref), (_, text) in records.items():
        if re.search(r'cancellation confirmed|has been cancel[l]?ed', text, re.I):
            continue
        kind = next((k for k in ('warranty', 'trial', 'lease', 'contract') if k in text.lower()), 'subscription')
        notice = re.search(r'cancel by[: ]+' + DATE, text, re.I)
        end = notice or re.search(r'(?:renews?|renewal date|expires?|ends?|expiry|cancel by)[: ]+(?:on )?' + DATE, text, re.I)
        trial = re.search(r'(?:signed up|started)[: ]+' + DATE + r'.*?(\d+)[ -]day', text, re.I)
        try:
            if end:
                due = date.fromisoformat(end[1])
            elif trial:
                due = date.fromisoformat(trial[1]) + timedelta(days=int(trial[2]))
            else:
                raise ValueError()
        except (ValueError, OverflowError):
            issues.append(name + ' · ' + ref)
            continue
        remaining = (due - now.date()).days
        if remaining < 0:
            issues.append(f'{name} · {ref} · Verify whether the date has changed')
        label = 'Past date' if remaining < 0 else 'Review now' if remaining <= 14 else 'Upcoming'
        title = f'{name} · {ref} · {kind} · {due}'
        alert = due - timedelta(days=14)
        notify = max(now.date(), alert)
        if remaining >= 0:
            reminders.append((name + '/' + ref, 'Review ' + title, notify, notify + timedelta(days=1)))
        request = {
            'trial': 'Please cancel my trial before paid billing begins and confirm by email.',
            'warranty': 'Please confirm the warranty claim process and any documents required.',
            'lease': 'Please share renewal terms and the required notice period before I decide.',
        }.get(kind, 'Can you offer a lower renewal rate or remove optional charges? Please quote the full cost before any change.')
        drafts.append((due, f'## {label} · {title}\n\nReminder date {alert}\n\nHello {name},\n\nI am writing about {ref} with a listed date of {due}. {request}'))
    from workflow_intelligence import renewal_risk
    import json
    save(root, 'renewal-risk.json', json.dumps(renewal_risk(reminders, now.date()), indent=2) + '\n')
    save(root, 'review.md', '\n\n'.join(['# Renewal review', *[s for _, s in sorted(drafts)], '## Verify dates', *issues]) + '\n')
    save(root, 'reminders.ics', calendar(reminders))


if __name__ == '__main__':
    run(coach)
