# GALE: powering AI with Scotland's wasted wind

GALE is short for Grid-Aware Load Engine. It is an MSc dissertation project that forecasts when Scottish wind power will be wasted, so AI data centres can use it.

This is the first part: a recorder. NESO runs Britain's electricity grid and publishes a plan for the next day: how much power it expects to cross each grid boundary, and the most each boundary can carry. The recorder checks for that plan every half hour, saves a copy and notes exactly when it came out.

**Why the time matters:** the power auctions for a day are held the day before, at 09:20, 09:50 and 15:30 UK time. If the plan comes out after them, a data centre can't use it to choose when to run.

## What it saves

| File | What it holds |
| --- | --- |
| `data/arrivals.csv` | One line for each day's plan: when it came out, and whether that was before each auction |
| `data/plans/` | A copy of every plan |
| `data/updates.csv` | A line for each time NESO changed its file |

## How it runs

GitHub runs `record_neso.py` at 13 and 43 minutes past every hour. The timing is set in `.github/workflows/record.yml`. To run it by hand, open the **Actions** tab, choose **Record NESO plan**, then **Run workflow**.

To try it on your own computer, run `python record_neso.py`. On Windows, run `pip install tzdata` once first.

## Things to know about the data

- NESO publishes on weekdays, so one update can cover several days. A plan for a Sunday may come out on the Friday, which is in time for its auctions. That is why every day has its own line.
- GitHub's timer can run late. That doesn't affect the results, because the time saved is NESO's own time stamp.
- A limit of 10,000 MW at `SCOTEX` (the Scotland–England boundary) looks like a stand-in for "no limit set". It appears in about 3% of half-hours in 2026.
- `SSEN_S` has no 02:00 row on some days.

## Credits

Supported by National Energy SO Open Data, used under the [NESO Open Licence](https://www.neso.energy/data-portal/ngeso-open-licence).

Written with help from Claude, an AI assistant.
