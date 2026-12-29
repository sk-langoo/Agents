# Personal Finance & Receipt Tracker

Extract receipt details into an Excel ledger. Review possible duplicates and subscription price changes against vendor and currency baselines.

**Start with the two transactions that deserve attention.** A fictional subscription increases from USD 10 to USD 12. A second message reports the same USD 12 charge on the same date. Open the Review sheet to investigate both.

## Generate the sample workbook

Complete the [shared setup](../PRODUCTIVITY.md), then run from the repository root.

```sh
python -m receipt_tracker receipt_tracker/example
```

Open receipt_tracker/example/ledger.xlsx in Excel or a compatible viewer.

| Sheet | Expected result |
|---|---|
| Review | Two entries, one price increase and one possible duplicate |
| Ledger | Three messages with vendor, date, type, category, currency, amount and source ID |

Run again. The [three example emails](example/mail/) still produce three entries. The SQLite history distinguishes reprocessing the same message from finding a similar transaction under another message ID.

## Watch a private mailbox

```sh
mkdir -p private/receipts/mail
export AGENT_TZ=America/New_York
# Drop .eml files in mail/ or supply the shared IMAP settings.
python -m receipt_tracker private/receipts --watch 300
```

See [mailbox setup and privacy](../PRODUCTIVITY.md). Keep the process running for unattended polling. The workbook is regenerated from history.sqlite. Save annotations in a separate file. Removing a source email does not erase past entries.

## What to verify

[Extraction rules](ledger.py) look for English receipt, invoice, payment, debit, refund and subscription cues in email subjects and bodies. They favor labeled totals, ISO dates and Vendor or Merchant fields. Fallback sender names and email dates are marked for review. Supported currency formats include USD, EUR, GBP and their symbols. A bare dollar sign is treated as USD. Check currency manually for international accounts.

Possible duplicates share vendor, date, currency and amount across separate charge messages. Subscription increases compare successive recognized subscription charges for a vendor in the same currency. Multiple plans from one vendor, billing cycles or taxes can cause false positives. Invoices and refunds are labeled separately and excluded from charge comparisons. This tool does not reconcile bank balances. Review the original email before acting. Attachments and scanned images are outside the parser.

[Repeat-scan and currency tests](../test_productivity.py)

## Additional review controls

The workbook includes a Price trends sheet comparing successive subscription charges by vendor and currency.

## Decision support

The workbook includes a subscription analysis sheet with median historical baseline, change and review threshold, grouped by vendor and currency.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
