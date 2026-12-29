# BenchBay

Coordinate a shared fabrication lab without double-booking machines. A transactional waitlist fills newly available time when a team cancels.

![BenchBay showing 22 of 40 equipment hours booked, two waiting teams and a suggested 11 am opening for the laser cutter](./preview.png)

**[Download ZIP](https://github.com/bini804/BenchBay/archive/refs/heads/main.zip)** · [Full screenshot](./preview.png) · [Tests](./test_service.py)

Extract the ZIP. In its folder, run `python server.py` with Python 3.10+ and open http://127.0.0.1:8031/ in a modern browser. No packages are required. Stop with Ctrl+C.

## Try it

1. On an unused date select **Load sample on empty day**. Five machines share a 40-hour day. Eight bookings occupy 22 hours and two requests are waiting.
2. The default one-hour Pulse request overlaps Atlas. Choose **Move to 11:00**, then **Reserve equipment**. Usage becomes 23 hours. Refresh and check that the reservation persists.
3. Select Atlas on the laser cutter and cancel it. Confirm the action. Ember moves from waiting to booked at 09:00. Check **Activity history** and export the day as JSON.
4. Alternatively, submit a conflicting request to join the queue. An identical active request receives HTTP 409. The example loader never replaces an existing day's history.

## Architecture and integrity

The browser renders a half-hour timetable, finds the next same-day opening and sends JSON to POST /api. The server rechecks availability even if another browser has changed the schedule. Each write starts a SQLite immediate transaction. It checks the half-open interval, updates reservations and records history before committing. On cancellation it visits waiting requests in insertion order, promoting each one that fits. A long request can be bypassed by shorter ones.

For an API example, send this body with Content-Type application/json. Indices 6 to 8 denote 11:00 to 12:00 in lab time. Gear 0 is the laser cutter.

```json
{"op":"book","day":"2026-12-29","gear":0,"team":"Pulse","start":6,"end":8}
```

Use view with a day, or cancel with a day and numeric job id. Responses contain active jobs, equipment and a history of transitions. The server serves only the interface files. The local database lives in bookings.sqlite3. Back it up with the server stopped. Review exports before sharing.

## Verification and limits

Run `python -B -m unittest -v`. Eight tests use temporary databases, including a real HTTP round trip, six concurrent writers, rollback and multi-team promotion.

This is a local operator tool with a fixed machine list and 08:00–16:00 hours. It has no user authentication or per-team permissions. Keep it bound to loopback. Use team codes and refresh to see changes made in another tab. History timestamps use UTC.
