"""Command-line entry point.

Examples:
  python send.py --to you@example.com --subject "Hi" --text "Hello there"
  python send.py --to you@example.com --template welcome --subject "Welcome, $name" --var name=Yukta
  python send.py --bulk recipients.csv --template welcome --subject "Welcome, $name"
"""
import argparse
import csv
import logging
import sys

from mailer import Attachment, Email, from_env


def main() -> int:
    ap = argparse.ArgumentParser(description="Send email through the configured provider")
    ap.add_argument("--to", action="append", default=[], help="recipient (repeatable)")
    ap.add_argument("--cc", action="append", default=[])
    ap.add_argument("--subject", required=True)
    ap.add_argument("--text")
    ap.add_argument("--html")
    ap.add_argument("--template", help="name of a file in templates/ (without extension)")
    ap.add_argument("--var", action="append", default=[], help="template variable key=value")
    ap.add_argument("--attach", action="append", default=[], help="file path (repeatable)")
    ap.add_argument("--bulk", help="CSV with an 'email' column; other columns become variables")
    ap.add_argument("--env", default=".env")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    service = from_env(args.env)

    if args.bulk:
        if not args.template:
            ap.error("--bulk requires --template")
        with open(args.bulk, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        results = service.send_bulk(args.template, args.subject, rows)
        failed = [r for r in results if not r.ok]
        print(f"Sent {len(results) - len(failed)}/{len(results)}")
        return 1 if failed else 0

    if not args.to:
        ap.error("--to is required unless using --bulk")
    attachments = [Attachment.from_path(p) for p in args.attach]

    if args.template:
        variables = dict(v.split("=", 1) for v in args.var)
        result = service.send_template(args.template, args.to, args.subject, variables,
                                       cc=args.cc, attachments=attachments)
    else:
        result = service.send(Email(to=args.to, cc=args.cc, subject=args.subject,
                                    text=args.text, html=args.html, attachments=attachments))

    print("OK" if result.ok else f"FAILED: {result.error}", f"({result.provider})")
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())
