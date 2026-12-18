"""Generate a review report; never modify Google Calendar."""

import argparse
from datetime import date, datetime, time
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from pnw_bike_events.calendar_cli import list_events
from pnw_bike_events.normalize import google_event_to_model
from pnw_bike_events.semantic_duplicates import review_duplicates


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calendar", default="PNW Bike Events")
    parser.add_argument("--time-min")
    parser.add_argument("--time-max")
    parser.add_argument("--input", type=Path, help="Read a local JSON list of Google events instead.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    pacific = ZoneInfo("America/Los_Angeles")
    today = datetime.now(pacific).date()
    earliest = date.fromisoformat(args.time_min[:10]) if args.time_min else today
    if args.input:
        items = json.loads(args.input.read_text(encoding="utf-8"))
    else:
        items = list_events(
            args.calendar,
            time_min=args.time_min or datetime.combine(today, time.min, pacific).isoformat(),
            time_max=args.time_max or datetime(today.year + 2, 1, 1, tzinfo=pacific).isoformat(),
        )
    events = [
        google_event_to_model(item) for item in items
        if item.get("status") != "cancelled"
        and (item.get("start", {}).get("date") or item.get("start", {}).get("dateTime"))
    ]
    report = review_duplicates(events, earliest=earliest)
    output = json.dumps(report, indent=2)
    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")
    else:
        print(output)


if __name__ == "__main__":
    main()
