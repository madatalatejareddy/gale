"""Save NESO's plan for tomorrow's grid, and note exactly when it came out.

NESO publishes how much power it expects to cross each grid boundary, and the
most each boundary can carry. This script checks for a new plan. When there is
one, it saves a copy and works out whether it arrived before the power auctions
for that day. Run it every half hour or so.

It needs only Python. On Windows, run "pip install tzdata" once first.
"""
import csv
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

API = "https://api.neso.energy/api/3/action/"
FILE_ID = "38a18ec1-9e40-465d-93fb-301e80fd1352"  # Day Ahead Constraint Flows and Limits
UK = ZoneInfo("Europe/London")

# The auctions for a day are held the day before it, at these UK times.
AUCTIONS = {"09:20": (9, 20), "09:50": (9, 50), "15:30": (15, 30)}

ROWS = 8000  # The newest rows to read: more than eight days, enough for any holiday.
PAUSE = 31  # NESO asks for no more than two data requests a minute.
RETRY_HOURS = 6  # How long to keep looking if a new file has no new days in it yet.

DATA = Path(__file__).resolve().parent / "data"
UPDATES = DATA / "updates.csv"  # One line each time NESO changes its file.
ARRIVALS = DATA / "arrivals.csv"  # One line for each day's plan: when it came, and was it in time?
UPDATE_COLUMNS = ["published_utc", "first_seen_utc", "days_saved"]
ARRIVAL_COLUMNS = ["day", "version", "published_uk", *[f"before_{name}" for name in AUCTIONS], "saved_as"]


def ask(action, **details):
    """Send one request to NESO and return the answer. Try three times, then stop."""
    url = API + action + "?" + urllib.parse.urlencode(details)
    request = urllib.request.Request(url, headers={"User-Agent": "gale-recorder (MSc research)"})
    for attempt in range(3):
        if attempt:
            time.sleep(PAUSE)
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                return json.load(reply)["result"]
        except urllib.error.HTTPError as error:
            problem = error
            if error.code in (401, 403, 404):  # A refusal. Asking again will not help.
                break
        except (OSError, ValueError, KeyError) as error:
            problem = error
    raise SystemExit(f"NESO did not send the data: {problem}")


def read_csv(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def write_csv(path, columns, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def coming_days(records, published):
    """Group the rows by day, keeping only the days after the plan was published."""
    days = {}
    for row in records:
        when = row["Date_ Time GMT_BST"]
        day = when[:10]
        if day > published.astimezone(UK).date().isoformat():
            days.setdefault(day, []).append(
                {"boundary": row["Constraint Group"], "uk_time": when, "limit_mw": row["Limit_MW"], "flow_mw": row["Flow_MW"]}
            )
    return dict(sorted(days.items()))


def in_time(day, published):
    """Was the plan out before each auction for this day?"""
    day_before = datetime.fromisoformat(day) - timedelta(days=1)
    answers = {}
    for name, (hour, minute) in AUCTIONS.items():
        auction = day_before.replace(hour=hour, minute=minute, tzinfo=UK)
        answers[f"before_{name}"] = "yes" if published < auction else "no"
    return answers


def main():
    now = datetime.now(timezone.utc)
    stamp = ask("resource_show", id=FILE_ID)["last_modified"]  # NESO's own time stamp, in UTC
    published = datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc)

    updates = read_csv(UPDATES)
    seen_before = bool(updates) and updates[-1]["published_utc"] == stamp
    if seen_before:
        waited = now - datetime.fromisoformat(updates[-1]["first_seen_utc"])
        if updates[-1]["days_saved"] != "0" or waited > timedelta(hours=RETRY_HOURS):
            print(f"No change. NESO last updated the file at {published.astimezone(UK):%H:%M on %d %B %Y}.")
            return

    total = ask("datastore_search", resource_id=FILE_ID, limit=1)["total"]
    time.sleep(PAUSE)
    records = ask("datastore_search", resource_id=FILE_ID, limit=ROWS, offset=max(0, total - ROWS))["records"]
    if ask("resource_show", id=FILE_ID)["last_modified"] != stamp:
        print("NESO changed the file while it was being read. The next check will pick it up.")
        return

    arrivals = read_csv(ARRIVALS)
    saved = 0
    for day, rows in coming_days(records, published).items():
        earlier = [line for line in arrivals if line["day"] == day]
        as_text = [{key: str(value) for key, value in row.items()} for row in rows]
        if earlier and read_csv(DATA / earlier[-1]["saved_as"]) == as_text:
            continue  # The same plan as last time.
        name = f"plans/{day}_published_{published:%Y-%m-%d_%H%M}_utc.csv"
        write_csv(DATA / name, list(rows[0]), rows)
        line = {"day": day, "version": len(earlier) + 1, "published_uk": f"{published.astimezone(UK):%Y-%m-%d %H:%M}"}
        line.update(in_time(day, published), saved_as=name)
        arrivals.append(line)
        saved += 1
        print(f"Saved the plan for {day}, published {line['published_uk']} UK time.")

    if saved:
        write_csv(ARRIVALS, ARRIVAL_COLUMNS, arrivals)
    if not seen_before:
        updates.append({"published_utc": stamp, "first_seen_utc": now.isoformat(timespec="seconds")})
    updates[-1]["days_saved"] = saved
    write_csv(UPDATES, UPDATE_COLUMNS, updates)
    if not saved:
        print("NESO changed the file, but it holds no new days yet.")


if __name__ == "__main__":
    main()
