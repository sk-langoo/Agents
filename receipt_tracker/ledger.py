from decimal import Decimal
from email.utils import parsedate_to_datetime
from hashlib import sha256
import re
import sqlite3
from contextlib import closing

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from productivity import messages

MONEY = r'(USD|EUR|GBP|\$|€|£)\s*(\d+(?:,\d{3})*(?:\.\d{2})?)(?![\d.,]\d)'
CURRENCIES = {'$': 'USD', '€': 'EUR', '£': 'GBP'}


def parse(msg, body):
    subject = str(msg.get('Subject', ''))
    text = subject + ' ' + body
    if not re.search(r'receipt|invoice|purchase|charged|transaction|payment|subscription|refund|debit', text, re.I):
        return
    kind = 'Invoice' if 'invoice' in text.lower() else 'Refund' if 'refund' in text.lower() else 'Charge'
    vendor = re.search(r'(?:merchant|vendor)\s*:\s*(.+?)(?=\s+(?:date|total|amount|currency|reference)\b|[;|]|$)', body, re.I)
    name = vendor[1].strip() if vendor else str(msg.get('From', '')).split('<')[0].strip()
    values = re.findall(r'\b(?:grand total|total|amount paid|amount|charged|payment of)\s*:?\s*' + MONEY, body, re.I)
    values = values or re.findall(MONEY, body, re.I)
    flags = []
    currency, amount = '', ''
    if len(values) == 1:
        unit, number = values[0]
        currency = CURRENCIES.get(unit, unit.upper())
        amount = str(Decimal(number.replace(',', '')))
    else:
        flags.append('Check amount')
    if not vendor:
        flags.append('Verify vendor')
    date = re.search(r'\b\d{4}-\d\d-\d\d\b', body)
    try:
        from datetime import date as day
        when = day.fromisoformat(date[0]) if date else parsedate_to_datetime(msg['Date']).date()
        if not date:
            flags.append('Email date')
    except (TypeError, ValueError, AttributeError):
        when = ''
        flags.append('Check date')
    category = next((label for label, pattern in [
        ('Subscriptions', 'subscription|recurring|renewal|monthly'),
        ('Travel', 'hotel|airline|taxi|flight'), ('Meals', 'restaurant|cafe|lunch'),
        ('Supplies', 'equipment|office|supplies')] if re.search(pattern, text, re.I)), 'Other')
    key = sha256((msg.get('Message-ID') or str(msg)).encode()).hexdigest()
    return key, str(when), name, kind, category, currency, amount, ', '.join(flags)


def review(rows):
    seen, prior = set(), {}
    for key, when, name, kind, category, currency, amount, note in rows:
        flags = [note] if note else []
        if kind == 'Charge' and name and amount and when:
            vendor = name.casefold(), currency
            signature = vendor, when, Decimal(amount)
            if signature in seen:
                flags.append('Possible duplicate')
            elif category == 'Subscriptions':
                if vendor in prior and Decimal(amount) > prior[vendor]:
                    flags.append('Increase from ' + str(prior[vendor]))
                prior[vendor] = Decimal(amount)
            seen.add(signature)
        yield [when, name, kind, category, currency, float(amount) if amount else None,
               ' · '.join(flags), key[:12]]


def track(folder, now, demo):
    with closing(sqlite3.connect(folder / 'history.sqlite')) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS entries(id TEXT PRIMARY KEY, day, vendor, kind, category, currency, amount, note)')
        for message, body in messages(folder):
            row = parse(message, body)
            if row:
                db.execute('INSERT OR IGNORE INTO entries VALUES(?,?,?,?,?,?,?,?)', row)
        rows = list(review(db.execute('SELECT * FROM entries ORDER BY day, id')))
    from review_tools import price_changes
    subscription_rows = [dict(date=r[0], vendor=r[1], currency=r[4], amount=r[5])
                         for r in rows if r[2] == 'Charge' and r[3] == 'Subscriptions' and r[5] is not None]
    changes = price_changes(subscription_rows)
    book = Workbook()
    book.remove(book.active)
    for title in ('Review', 'Ledger'):
        sheet = book.create_sheet(title)
        sheet.append(['Date', 'Vendor', 'Type', 'Category', 'Currency', 'Amount', 'Review reason', 'Source ID'])
        for row in rows:
            if title == 'Review' and not row[6]:
                continue
            sheet.append(row)
            for cell in sheet[sheet.max_row]:
                if isinstance(cell.value, str):
                    cell.data_type = 's'
            sheet.cell(sheet.max_row, 6).number_format = '#,##0.00'
        for index, width in enumerate([16, 32, 15, 21, 13, 16, 50, 19], 1):
            sheet.column_dimensions[get_column_letter(index)].width = width
            cell = sheet.cell(1, index)
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor='153854')
        sheet.freeze_panes = 'C2'
        sheet.auto_filter.ref = sheet.dimensions
    trends = book.create_sheet('Price trends')
    trends.append(['Vendor', 'Currency', 'Previous', 'Current', 'Increase'])
    for (vendor, currency), before, after, delta in changes:
        trends.append([vendor, currency, float(before), float(after), float(delta)])
    for column in 'ABCDE':
        trends.column_dimensions[column].width = 22
    from workflow_intelligence import spending
    anomalies = book.create_sheet('Subscription analysis')
    anomalies.append(['Vendor', 'Currency', 'Baseline', 'Latest', 'Change', 'Review'])
    for item in spending(rows):
        anomalies.append([item['vendor'], item['currency'], item['baseline'], item['latest'],
                          item['delta'], 'Check price increase' if item['review'] else 'Within threshold'])
    anomalies.freeze_panes = 'C2'
    anomalies.auto_filter.ref = anomalies.dimensions
    for col in 'ABCDEF':
        anomalies.column_dimensions[col].width = 23
    temp = folder / 'ledger.tmp.xlsx'
    book.save(temp)
    temp.replace(folder / 'ledger.xlsx')
