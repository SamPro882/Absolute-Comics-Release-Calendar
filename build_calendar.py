#!/usr/bin/env python3
"""Build comics.ics from the Absolute Universe release-date Google Sheet.

Pulls:
  * 1st-print release dates for the single issues of the series in ISSUE_SERIES
    (from the "Issue Release Dates" tab)
  * every TPB / HC release (from the "TPB/HC Release Dates" tab)

Uses only the Python standard library.
"""

import csv
import hashlib
import io
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone

SHEET_ID = "1oFJ4HOkfexnPqw1TJqrC6SXpO3vPOwY4T6ntoC3TqHs"
ISSUES_GID = "0"            # "Issue Release Dates" tab
COLLECTIONS_GID = "885703566"  # "TPB/HC Relase Dates" tab

# Series whose single issues go on the calendar (TPB/HC: all series).
ISSUE_SERIES = {"Absolute Superman", "Absolute Green Arrow"}

OUTPUT = "comics.ics"
CAL_NAME = "Absolute Comics"

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun",
     "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}


def fetch_tab(gid):
    url = (f"https://docs.google.com/spreadsheets/d/{SHEET_ID}"
           f"/gviz/tq?tqx=out:csv&gid={gid}")
    with urllib.request.urlopen(url, timeout=30) as resp:
        text = resp.read().decode("utf-8")
    return list(csv.DictReader(io.StringIO(text)))


def parse_date(raw):
    """Parse sheet dates like 'Oct 9th, 2024', 'March 4th, 2026', 'Dec 25/26th, 2024'.

    Returns None for blanks, 'N/A', 'TBA' and anything unrecognised.
    """
    m = re.match(r"\s*([A-Za-z]+)\.?\s+(\d{1,2})(?:/\d{1,2})?(?:st|nd|rd|th)?,?\s+(\d{4})",
                 raw or "")
    if not m:
        return None
    month = MONTHS.get(m.group(1)[:3].lower())
    if not month:
        return None
    try:
        return date(int(m.group(3)), month, int(m.group(2)))
    except ValueError:
        return None


def clean(s):
    return " ".join((s or "").split())


def issue_events(rows):
    for row in rows:
        series = clean(row.get("Series"))
        if series not in ISSUE_SERIES:
            continue
        issue = clean(row.get("Issue Number"))
        raw = row.get("1st Print")
        d = parse_date(raw)
        if not d:
            if clean(raw):
                print(f"warning: skipping {series} {issue}: can't read date {raw!r}",
                      file=sys.stderr)
            continue
        yield {
            "key": f"issue|{series}|{issue}",
            "title": f"{series} {issue}",
            "date": d,
            "notes": "Single issue, 1st print",
        }


def volume_label(name):
    """'Volume 1: The Zoo' -> ('Vol. 1', 'The Zoo');
    'Deluxe Edition Volume 1' -> ('Deluxe Edition Vol. 1', '')."""
    label, _, subtitle = name.partition(":")
    # Shorten "Volume 3" to "Vol. 3" for event titles.
    label = re.sub(r"\bVolume\b", "Vol.", clean(label), flags=re.I)
    return label, clean(subtitle)


def collection_events(rows):
    for row in rows:
        series = clean(row.get("Series"))
        name = clean(row.get("Name"))
        if not series or not name:
            continue
        label, subtitle = volume_label(name)
        collected = clean(row.get("Issues Collected"))
        tpb = parse_date(row.get("TPB Release Date"))
        hc = parse_date(row.get("HC Release Date"))

        if tpb and hc and tpb == hc:
            formats = [("TPB & HC", tpb)]
        else:
            formats = [(f, d) for f, d in (("TPB", tpb), ("HC", hc)) if d]
        if not formats:
            print(f"warning: no usable date for {series} {name}", file=sys.stderr)

        for fmt, d in formats:
            # Only tag the title with the format when TPB and HC land on
            # different days, so the two events can be told apart.
            title = f"{series} {label}"
            if len(formats) > 1:
                title += f" ({fmt})"
            details = [subtitle, f"Collects {collected}" if collected else "", fmt]
            yield {
                "key": f"collection|{series}|{label}|{fmt}",
                "title": title,
                "date": d,
                "notes": " · ".join(x for x in details if x),
            }


def ics_escape(s):
    return (s.replace("\\", "\\\\").replace(";", "\\;")
             .replace(",", "\\,").replace("\n", "\\n"))


def fold(line):
    """Fold lines to 75 octets as RFC 5545 requires."""
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode("utf-8")) > 75:
            out.append(cur)
            cur = " " + ch
        else:
            cur += ch
    out.append(cur)
    return "\r\n".join(out)


def build_ics(events):
    # Fixed DTSTAMP derived from content keeps the file byte-identical between
    # runs when nothing changed, so the workflow only commits real changes.
    stamp = "20240101T000000Z"
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//absolute-comics-calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{CAL_NAME}",
        "X-WR-CALDESC:Absolute Universe release dates from the community sheet",
        "REFRESH-INTERVAL;VALUE=DURATION:PT6H",
        "X-PUBLISHED-TTL:PT6H",
    ]
    for ev in sorted(events, key=lambda e: (e["date"], e["title"])):
        uid = hashlib.sha1(ev["key"].encode()).hexdigest()[:16]
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uid}@absolute-comics-calendar",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{ev['date']:%Y%m%d}",
            f"DTEND;VALUE=DATE:{ev['date'] + timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{ics_escape(ev['title'])}",
            f"DESCRIPTION:{ics_escape(ev['notes'])}",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(l) for l in lines) + "\r\n"


def main():
    issues = fetch_tab(ISSUES_GID)
    collections = fetch_tab(COLLECTIONS_GID)
    # Sanity check: refuse to overwrite the calendar with an empty one if the
    # sheet layout changed or Google returned something unexpected.
    if not issues or "Series" not in issues[0] or not collections:
        sys.exit("error: sheet came back empty or in an unexpected layout; "
                 "leaving the existing calendar untouched")

    events = list(issue_events(issues)) + list(collection_events(collections))
    if not events:
        sys.exit("error: no events found; leaving the existing calendar untouched")

    # If the sheet ever lists the same item twice, keep the first one.
    seen, unique = set(), []
    for ev in events:
        if ev["key"] not in seen:
            seen.add(ev["key"])
            unique.append(ev)

    with open(OUTPUT, "w", encoding="utf-8", newline="") as f:
        f.write(build_ics(unique))
    print(f"wrote {len(unique)} events to {OUTPUT}")


if __name__ == "__main__":
    main()
