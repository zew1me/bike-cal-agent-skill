from datetime import date
import json
from pathlib import Path
import subprocess
import sys

from pnw_bike_events.semantic_duplicates import review_duplicates
from pnw_bike_events.models import CalendarEvent


def event(name, day, event_id, **kwargs):
    return CalendarEvent(name, day, day, "test", event_id, event_id=event_id, **kwargs)


def test_nearby_requires_corroboration():
    early = event("Vicious Cycles - GF Leavenworth", "2099-05-02", "early", location="Leavenworth")
    late = event(
        "Vicious - Gran Fondo Leavenworth", "2099-05-03", "late", location="Leavenworth",
        extended_private={"pnw_source_key": "synced"},
    )
    report = review_duplicates([early, late], earliest=date(2099, 1, 1))
    assert report[0]["suggested_canonical"] == "late"
    assert "same location" in report[0]["reason"]
    early.location = ""
    assert review_duplicates([early, late], earliest=date(2099, 1, 1)) == []


def test_excludes_exact_and_past_matches():
    names = ["Cowichan Crusher", "Cowichan Crusher", "Cowichan Crusher Gravel Fondo"]
    events = [event(name, "2099-05-02", str(i)) for i, name in enumerate(names)]
    report = review_duplicates(events, earliest=date(2099, 1, 1))
    assert len(report) == 2
    assert all("2" in (row["suggested_canonical"], row["other_event_id"]) for row in report)
    assert review_duplicates(events, earliest=date(2099, 6, 1)) == []


def test_cli_reads_fixture_without_calendar(tmp_path):
    source, output = tmp_path / "events.json", tmp_path / "report.json"
    source.write_text(json.dumps([
        {"id": str(i), "summary": name, "start": {"date": "2099-05-02"}, "end": {"date": "2099-05-03"}}
        for i, name in enumerate(["Cowichan Crusher", "Cowichan Crusher Gravel Fondo"])
    ]))
    script = Path(".agents/skills/pnw-bike-events-sync/scripts/review_semantic_duplicates.py")
    subprocess.run([sys.executable, str(script), "--input", str(source), "--output", str(output)], check=True)
    report = json.loads(output.read_text())
    assert len(report) == 1
    assert report[0]["date_difference_days"] == 0
