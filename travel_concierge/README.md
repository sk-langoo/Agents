# Travel & Logistics Concierge

Combine booking emails into a chronological itinerary with transit holds and packing guidance. Surface overlapping transfers, cancellations and unresolved booking details.

**One timeline for the flight, hotel and dinner.** The example trip has a 35-minute departure delay and a rainy Boston forecast. The original airport departure buffer stays in place because a delay can shrink.

## Reproduce the trip

After [setup](../PRODUCTIVITY.md), run **python -m travel_concierge travel_concierge/example** from the repository root. Inspect example/generated/trip.md and preview transit.ics in your calendar.

| Local time | Reservation | Transit allowance |
|---|---|---|
| 08:00 | XX123 flight | 150 minutes |
| 15:00 | Harbor Lodge | 45 minutes |
| 19:00 | Juniper dinner | 20 minutes |

## Connect a trip

Use [the example mail](example/mail/) as the supported confirmation format. The subject or body must mention flight, hotel or restaurant. Include semicolon-separated labels in the plain-text body. Forward a normalized copy when the provider layout differs.

~~~text
Booking: F1; Name: XX123; City: Boston; Start: 2027-01-10T08:00:00-05:00; Transit: 150
~~~

Use a distinct booking reference for each leg. The latest dated message per reference wins. A cancellation subject removes that booking from the generated holds. Unreadable recognized bookings appear under manual checks. Start requires an explicit UTC offset.

Create private/trip/mail/ and [trip.json](example/trip.json) with your transit defaults. Remove the fictional flights and weather. Configure the shared IMAP settings if desired. Run **python -m travel_concierge private/trip --watch 900**.

- Set AVIATIONSTACK_KEY to request flight status by flight code and local date through Aviationstack. Your plan must support the endpoint. Missing or ambiguous matches show as unavailable.
- Set LIVE_WEATHER=1 and add a coordinates object such as **"coordinates": {"Boston": [42.36, -71.06]}** to trip.json. [Open-Meteo](https://open-meteo.com/) supplies daily lows and precipitation. Forecasts outside its window may be unavailable.
- Each cycle can contact both providers. Check quotas and keep API credentials private. Example mode uses fixed data.

Review and import transit.ics into a separate calendar. Replace it after schedule changes. Transit time is a configurable allowance. Check the carrier for authoritative updates.

[Implementation](__main__.py) · [Cancellation and outage tests](../test_fieldwork.py)

## Additional review controls

The itinerary flags overlapping transit holds for review.

## Decision support

The transit risk report identifies overlapping proposed holds and unresolved booking issues.

See [shared workflow documentation](../PRODUCTIVITY.md) for verification and output details.
