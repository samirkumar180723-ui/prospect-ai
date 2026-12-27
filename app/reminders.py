"""CLI for due follow-ups: ``python -m app.reminders [--within-days N]``.

Prints a human-readable table by default (handy for cron) and JSON with
``--format json`` (handy for n8n's Execute Command node or a Slack webhook).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date

from app.database import session_scope
from app.services import reminders


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List due follow-up reminders")
    parser.add_argument("--within-days", type=int, default=7)
    parser.add_argument("--format", choices=["table", "json"], default="table")
    args = parser.parse_args(argv)

    with session_scope() as db:
        rows = reminders.due_followups(db, within_days=args.within_days)
        payload = [
            {
                "id": row.id,
                "company_id": row.company_id,
                "company": reminders.company_name(db, row.company_id),
                "title": row.title,
                "note": row.note,
                "due_date": row.due_date.isoformat(),
                "overdue": row.due_date < date.today(),
            }
            for row in rows
        ]

    if args.format == "json":
        print(json.dumps(payload, indent=2))
        return 0

    if not payload:
        print("No follow-ups due in the next %d days." % args.within_days)
        return 0
    print(f"{'DUE':<12}{'STATUS':<10}{'COMPANY':<32}REMINDER")
    for item in payload:
        marker = "OVERDUE" if item["overdue"] else "due"
        print(
            f"{item['due_date']:<12}{marker:<10}{item['company'][:30]:<32}{item['title']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
