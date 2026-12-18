"""Conservative, read-only review of renamed calendar entries."""

from datetime import date
from itertools import combinations
import re
from urllib.parse import urlsplit

from .dedupe import _canonical_score
from .models import CalendarEvent
from .normalize import normalized_summary


def _identity(summary: str) -> set[str]:
    words = re.findall(r"[^\W_]+", summary.casefold())
    return set(words) - {"gf", "gran", "gravel", "fondo", "cycles", "cycling"}


def _domain(event: CalendarEvent) -> str:
    url = event.source_url or event.extended_private.get("pnw_source_url", "")
    try:
        return (urlsplit(url).hostname or "").removeprefix("www.")
    except ValueError:
        return ""


def review_duplicates(events: list[CalendarEvent], *, earliest: date) -> list[dict]:
    dated = []
    for event in events:
        if not event.event_id or event.status == "cancelled":
            continue
        try:
            day = date.fromisoformat(event.start[:10])
        except ValueError:
            continue
        if day >= earliest:
            dated.append((day, event))
    dated.sort(key=lambda item: (item[0], item[1].event_id))
    report = []
    for (left_day, left), (right_day, right) in combinations(dated, 2):
        days = (right_day - left_day).days
        if days > 3 or left.event_id == right.event_id:
            continue
        if normalized_summary(left.summary) == normalized_summary(right.summary):
            continue
        left_words, right_words = _identity(left.summary), _identity(right.summary)
        if len(left_words) < 2 or left_words != right_words:
            continue
        signals = []
        if _domain(left) and _domain(left) == _domain(right):
            signals.append("same source domain")
        left_location = normalized_summary(left.location)
        if left_location and left_location == normalized_summary(right.location):
            signals.append("same location")
        left_family = left.extended_private.get("pnw_source_family")
        if left_family and left_family == right.extended_private.get("pnw_source_family"):
            signals.append("same source family")
        if days and not signals:
            continue
        preferred, other = sorted(
            (left, right), key=lambda e: (_canonical_score(e), e.event_id), reverse=True
        )
        report.append({
            "suggested_canonical": preferred.event_id,
            "canonical_summary": preferred.summary,
            "other_event_id": other.event_id,
            "other_summary": other.summary,
            "date_difference_days": days,
            "reason": ["same distinctive title words", "same date" if not days else "nearby date", *signals],
            "canonical_reason": (
                "more complete source metadata or event details"
                if _canonical_score(preferred) != _canonical_score(other)
                else "stable event ID tie-break; neither event scored higher"
            ),
        })
    return report
