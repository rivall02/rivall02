import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree


DAY = timedelta(days=1)
PROFILE_TIMEZONE = timezone(timedelta(hours=8), "Asia/Singapore")


class ContributionCalendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.dates = {}
        self.tooltips = {}
        self.tooltip = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "td" and "ContributionCalendar-day" in attributes.get("class", "").split():
            self.dates[attributes["id"]] = date.fromisoformat(attributes["data-date"])
        elif tag == "tool-tip" and "for" in attributes:
            self.tooltip = attributes["for"]
            self.tooltips[self.tooltip] = ""

    def handle_data(self, data):
        if self.tooltip is not None:
            self.tooltips[self.tooltip] += data

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tooltip = None

    def counts(self, start, end):
        counts = {}
        for cell, day in self.dates.items():
            if start <= day <= end:
                label = self.tooltips.get(cell, "").strip()
                match = re.match(r"^(No|[0-9,]+) contributions? on\b", label)
                if not match:
                    raise ValueError(f"Missing contribution count for {day}")
                value = match[1]
                counts[day] = 0 if value == "No" else int(value.replace(",", ""))
        if len(counts) != (end - start).days + 1:
            raise ValueError(f"GitHub calendar did not cover {start} through {end}")
        return counts


def fetch(url):
    request = Request(url, headers={"User-Agent": "GitHub-Profile-Cards", "Accept-Language": "en"})
    with urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8")


def calculate_streaks(counts, today):
    start = previous = None
    length = 0
    longest = (0, None, None)
    for day in sorted(day for day, count in counts.items() if count):
        if previous is None or day - previous != DAY:
            start, length = day, 0
        length += 1
        previous = day
        if length > longest[0]:
            longest = (length, start, day)
    current = (length, start, previous) if previous in (today, today - DAY) else (0, None, None)
    return current, longest


def date_label(day):
    return f"{day:%b} {day.day}"


def streak_range(streak, today):
    _, start, end = streak
    if start is None:
        return "No active streak"
    if start.year != today.year or end.year != today.year:
        return f"{date_label(start)}, {start.year} - {date_label(end)}, {end.year}"
    return f"{date_label(start)} - {date_label(end)}"


def main():
    owner = quote(os.environ["REPO_OWNER"], safe="")
    today = datetime.now(PROFILE_TIMEZONE).date()
    account = json.loads(fetch(f"https://api.github.com/users/{owner}"))
    created = date.fromisoformat(account["created_at"][:10])
    counts = {}
    for year in range(created.year, today.year + 1):
        start = date(year, 1, 1)
        end = min(date(year, 12, 31), today)
        query = urlencode({"from": start.isoformat(), "to": end.isoformat()})
        calendar = ContributionCalendar()
        calendar.feed(fetch(f"https://github.com/users/{owner}/contributions?{query}"))
        calendar.close()
        counts.update(calendar.counts(start, end))

    current, longest = calculate_streaks(counts, today)
    first = min((day for day, count in counts.items() if count), default=None)
    fields = {
        "Total Contributions big number": str(sum(counts.values())),
        "Total Contributions range": f"{date_label(first)}, {first.year} - Present" if first else "No contributions yet",
        "Current Streak big number": str(current[0]),
        "Current Streak range": streak_range(current, today),
        "Longest Streak big number": str(longest[0]),
        "Longest Streak range": streak_range(longest, today) if longest[0] else "No streak yet",
    }
    # Reuse the checked-in card's layout and update only the six data fields.
    card = Path("profile/streak.svg")
    svg = card.read_text(encoding="utf-8")
    for field, value in fields.items():
        pattern = rf"(<!-- {re.escape(field)} -->\s*<g[^>]*>\s*<text[^>]*>\s*)[^<]*?(\s*</text>)"
        svg, matches = re.subn(pattern, lambda match: f"{match[1]}{value}{match[2]}", svg)
        if matches != 1:
            raise ValueError(f"Expected one SVG field for {field}")
    ElementTree.fromstring(svg)
    card.write_text(svg, encoding="utf-8", newline="\n")
    print(f"GitHub calendar through {today} ({PROFILE_TIMEZONE}): {current[0]} current, {longest[0]} longest")


if __name__ == "__main__":
    main()
