# Queue schema

The queue is a portable handoff artifact. It contains route-table candidates,
not credentials and not live inventory.

```json
{
  "generated_at": "YYYY-MM-DD",
  "range": {"start": "YYYY-MM-DD", "end": "YYYY-MM-DD"},
  "source": "local_route_matcher",
  "live_status": "NOT_QUERIED",
  "bases": ["<departure-city>"],
  "groups": {
    "full_round_trips": [
      {
        "priority": "P1_UNVISITED_CANDIDATE",
        "rank": 1,
        "base": "<departure-city>",
        "destination": "<destination>",
        "outbound_date": "YYYY-MM-DD",
        "return_date": "YYYY-MM-DD",
        "outbound": {
          "flight_no": "<flight-number>",
          "origin": "<origin-airport>",
          "destination": "<destination-airport>",
          "departure_time": "HH:MM",
          "arrival_time": "HH:MM",
          "product": "666"
        },
        "return": {},
        "return_mode": "FLYFLY_666"
      }
    ],
    "outbound_666_self_paid_return": [],
    "self_paid_outbound_666_return": []
  }
}
```

Queue groups mean:

- `full_round_trips`: both legs are route-table candidates.
- `outbound_666_self_paid_return`: only the outbound leg is a 666 candidate.
- `self_paid_outbound_666_return`: only the return leg is a 666 candidate.

The matcher may add workbook names and blackout rules. Agents must preserve
unknown fields and must not treat a queue as proof of live stock.
