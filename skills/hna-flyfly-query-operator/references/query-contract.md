# HNA query-control contract

The operator accepts a route leg or queue and emits one JSON result per leg.
Planning data and live evidence remain separate.

Required result fields:

- requested: origin, destination, and date supplied by the Agent;
- selected: visible origin, destination, and selected date when confirmed;
- query_at: local query timestamp;
- live_status: explicit execution status;
- plus_666_visible: true, false, or null;
- happy_fly_199_visible: true, false, or null;
- availability_markers: sanitized visible labels;
- failure_reason: explicit reason when the result page was not reached.

Status meanings:

- LIVE_RESULT_PAGE_CHECKED: the HNA result page was reached;
- APP_PAGE_CONTENT_NOT_LOADED: the expected HNA query page did not load;
- CITY_DATE_AUTOMATION_BLOCKED: city or date selection failed;
- APP_QUERY_TIMEOUT: the query exceeded its limit;
- BOOKING_STOP_REACHED: a booking or payment control was detected and the
  operator stopped.

Null means unknown because the result page was not reached. It never means no
ticket. Preserve the leg key (date, origin, destination, flight_no) when
resuming a batch.
