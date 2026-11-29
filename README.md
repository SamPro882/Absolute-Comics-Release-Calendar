# Absolute Comics Calendar

A calendar feed you can subscribe to in Apple Calendar. It is built from the community
[Absolute Universe release-date sheet](https://docs.google.com/spreadsheets/d/1oFJ4HOkfexnPqw1TJqrC6SXpO3vPOwY4T6ntoC3TqHs).

**What's included**
- Single issues of **Absolute Superman** and **Absolute Green Arrow** (1st print date),
  for example "Absolute Superman #25".
- **Every TPB/HC** in the sheet, for example "Absolute Batman Vol. 3". If the TPB and HC
  come out on different days, each gets its own event marked "(TPB)" or "(HC)".

**How it works:** a GitHub Action runs `build_calendar.py` every 6 hours. The script reads
the sheet and rebuilds `comics.ics`, then commits the file only if something changed.
Changed dates move the existing events. Rows removed from the sheet disappear from the calendar.

## Subscribe (one time)

In Calendar on your Mac, choose **File → New Calendar Subscription…** and paste:

```
https://raw.githubusercontent.com/SamPro882/absolute-comics-release-calendar/main/comics.ics
```

Set **Location** to **iCloud** so the calendar shows up on your iPhone too, and set
**Auto-refresh** to **Every hour**.

On iPhone only: go to Settings → Apps → Calendar → Calendar Accounts → Add Account →
Other → Add Subscribed Calendar.

## Changing what's included

Edit `ISSUE_SERIES` at the top of `build_calendar.py` to add or remove series whose
single issues you want, for example `"Absolute Batman"`. Commit the change and the
calendar rebuilds automatically.

## Running it by hand

On GitHub, open **Actions → Update calendar → Run workflow**.
