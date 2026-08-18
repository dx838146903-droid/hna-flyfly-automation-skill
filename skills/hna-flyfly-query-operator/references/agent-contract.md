# Cross-Agent contract

Any Agent may prepare the queue, run a single query, or resume a batch. The
handoff is the JSON file, not a hidden browser session or private memory.

## Result fields

Each checked leg should contain:

- `leg`: requested route, date, direction, and candidate priority.
- `requested`: the values the Agent intended to search.
- `selected`: the city, airport, and date actually selected, when known.
- `query_at`: local timestamp for the live query.
- `live_status`: one of the statuses below.
- `plus_666_visible`: boolean or `null`.
- `happy_fly_199_visible`: boolean or `null`.
- `availability_markers`: sanitized visible markers or an empty list.
- `failure_reason`: explicit reason when the result page was not reached.

## Status semantics

- `LIVE_RESULT_PAGE_CHECKED`: the requested query reached a result page.
- `APP_PAGE_CONTENT_NOT_LOADED`: the configured app did not expose the expected
  search page after bounded recovery.
- `CITY_DATE_AUTOMATION_BLOCKED`: city or date selection could not be completed.
- `APP_QUERY_TIMEOUT`: the leg exceeded its execution timeout.
- `BOOKING_STOP_REACHED`: reserved safety marker; the runner must stop before
  booking controls and should not normally emit this during a query.
- `NOT_QUERIED`: planning only; no live result was checked.

`false` means the result page was checked and the marker was absent. `null`
means the result page was not reached or the marker could not be determined.
Never turn `null` into `false` and never turn an automation failure into “no
ticket”.

## Safe resume

Use the latest report’s `leg` key `(date, origin, destination, flight_no)` to
deduplicate work. Preserve failed legs for later retry, but label the retry as
a new query timestamp. A different Agent may change the order or limit, but it
must retain the original requested values and safety boundary.
