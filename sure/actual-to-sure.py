#!/usr/bin/env python3
"""Prepare an Actual Budget transaction export for Sure's "Actual Budget" import.

Actual: open "All accounts", show reconciled transactions, clear filters,
then menu (...) > Export. Pass that CSV (or several, one per account) here:

    python3 actual-to-sure.py actual-export.csv -o sure-import

It writes sure-import-1.csv, sure-import-2.csv, ... in the column layout
Sure's Actual importer expects (Account, Date, Payee, Notes, Category_Group,
Category, Amount), each below Sure's limit of 10,000 rows per import.

What it fixes compared to uploading the Actual export directly:
- Removes the byte order mark Actual puts in front of the header. Sure does
  not strip it, so the "Account" column is not found.
- Drops the parent row of split transactions (always 0.00 in the export),
  keeps the splits and removes the "(SPLIT 1 OF 3)" note prefix.
- Removes the ' that Actual puts in front of text starting with = + - @.
- Transfers have no payee in Actual. They get "Transfer to <account>" /
  "Transfer from <account>" when the other side is in the export, so Sure
  shows a useful name and can match both sides as a transfer.

Only the Python standard library is used.
"""

import argparse
import csv
import re
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation

OUT_COLUMNS = ["Account", "Date", "Payee", "Notes", "Category_Group", "Category", "Amount"]
SPLIT_PARENT = re.compile(r"^\(SPLIT INTO \d+\) ?")
SPLIT_CHILD = re.compile(r"^\(SPLIT \d+ OF \d+\) ?")
FORMULA_ESCAPED = re.compile(r"^'[=+\-@\t\r]")
SURE_MAX_ROWS = 10_000


def unescape(value):
    value = (value or "").strip()
    return value[1:] if FORMULA_ESCAPED.match(value) else value


def parse_amount(value):
    try:
        return Decimal(unescape(value) or "0")
    except InvalidOperation:
        raise SystemExit(f"Cannot read amount {value!r}")


def read_rows(paths):
    rows = []
    for path in paths:
        # utf-8-sig removes the byte order mark
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            missing = {"Account", "Date", "Amount"} - set(reader.fieldnames or [])
            if missing:
                raise SystemExit(f"{path}: missing columns {sorted(missing)}, is this an Actual export?")
            for raw in reader:
                rows.append({k: unescape(v) for k, v in raw.items() if k})
    return rows


def convert(rows, since=None, split_category_group=True):
    out = []
    dropped_split_parents = 0
    for row in rows:
        notes = row.get("Notes", "")
        split_amount = parse_amount(row.get("Split_Amount", "0"))
        if SPLIT_PARENT.match(notes) or split_amount != 0:
            dropped_split_parents += 1
            continue
        if since and row["Date"] < since:
            continue
        group, category = row.get("Category_Group", ""), row.get("Category", "")
        if not split_category_group:
            group = ""
        out.append({
            "Account": row["Account"],
            "Date": row["Date"],
            "Payee": row.get("Payee", ""),
            "Notes": SPLIT_CHILD.sub("", notes),
            "Category_Group": group,
            "Category": category,
            "Amount": parse_amount(row["Amount"]),
        })
    return out, dropped_split_parents


def name_transfers(rows):
    """Give payee-less transfers the name of the account on the other side."""
    by_key = defaultdict(list)
    for i, row in enumerate(rows):
        if not row["Payee"] and row["Amount"] != 0:
            by_key[(row["Date"], row["Amount"])].append(i)

    named = 0
    used = set()
    for i, row in enumerate(rows):
        if i in used or row["Payee"] or row["Amount"] == 0:
            continue
        for j in by_key.get((row["Date"], -row["Amount"]), []):
            other = rows[j]
            if j in used or j == i or other["Account"] == row["Account"]:
                continue
            for a, b in ((row, other), (other, row)):
                direction = "to" if a["Amount"] < 0 else "from"
                a["Payee"] = f"Transfer {direction} {b['Account']}"
            used.update((i, j))
            named += 2
            break
    return named


def write_chunks(rows, prefix, max_rows):
    rows.sort(key=lambda r: (r["Date"], r["Account"]))
    chunks = [rows[i:i + max_rows] for i in range(0, len(rows), max_rows)] or [[]]
    paths = []
    for n, chunk in enumerate(chunks, 1):
        path = f"{prefix}-{n}.csv"
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=OUT_COLUMNS)
            writer.writeheader()
            for row in chunk:
                writer.writerow({**row, "Amount": f"{row['Amount']:.2f}"})
        paths.append((path, len(chunk), chunk[0]["Date"] if chunk else "", chunk[-1]["Date"] if chunk else ""))
    return paths


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("exports", nargs="+", help="CSV file(s) exported from Actual")
    p.add_argument("-o", "--output", default="sure-import", help="output prefix (default: sure-import)")
    p.add_argument("--since", help="only transactions on or after this date (YYYY-MM-DD)")
    p.add_argument("--max-rows", type=int, default=9_000,
                   help=f"rows per output file, Sure allows {SURE_MAX_ROWS} (default: 9000)")
    p.add_argument("--no-category-group", action="store_true",
                   help='use "Category" instead of "Group: Category" as the Sure category name')
    args = p.parse_args()

    if not 0 < args.max_rows <= SURE_MAX_ROWS:
        p.error(f"--max-rows must be between 1 and {SURE_MAX_ROWS}")

    rows = read_rows(args.exports)
    out, dropped = convert(rows, args.since, not args.no_category_group)
    named = name_transfers(out)
    files = write_chunks(out, args.output, args.max_rows)

    accounts = defaultdict(lambda: [0, Decimal(0)])
    for row in out:
        accounts[row["Account"]][0] += 1
        accounts[row["Account"]][1] += row["Amount"]
    unnamed = sum(1 for r in out if not r["Payee"])

    print(f"Read {len(rows)} rows, wrote {len(out)} transactions "
          f"({dropped} split parents dropped, {named} transfers named, {unnamed} still without payee).")
    for path, count, first, last in files:
        print(f"  {path}: {count} rows, {first} to {last}")
    print("\nPer account (compare the sums with the balances in Actual):")
    width = max((len(a) for a in accounts), default=0)
    for name in sorted(accounts):
        count, total = accounts[name]
        print(f"  {name:<{width}}  {count:>6} rows  {total:>14.2f}")
    if args.since:
        print("\nWith --since the sums only cover that period, not the full balance.")


if __name__ == "__main__":
    sys.exit(main())
