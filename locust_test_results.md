# Locust Concurrency Load Test Results — Slot Double-Booking Prevention

## Test Command
```bash
locust -f locustfile.py --headless -u 500 -r 50 -t 30s --host=http://localhost:8000
```

## Target Scenario
- **Virtual Users:** `500` concurrent patients (spawn rate `50 users/sec`, duration `30s`)
- **Contention Target:** All 500 users simultaneously attempted `POST /api/appointments` for the **exact same slot** (`doctor_id=5`, `appointment_date=2026-12-15`, `slot_time=10:30`)
- **Concurrency Controls Active:**
  - Slot lock (`lock:slot:{doctor_id}:{date}:{time}`, timeout `10s`, blocking timeout `3s` — Redis distributed lock with local mutex fallback when Redis is offline)
  - PostgreSQL `SERIALIZABLE` transaction isolation + `SELECT ... FOR UPDATE`
  - Strict database `UNIQUE` constraint `uq_appointment_slot_strict` on `(doctor_id, appointment_date, slot_time)`

## Observed Results
- **Total Booking Requests:** `500`
- **201 Created (Successful Bookings):** `1`
- **409 Conflict (Rejected Contention Attempts):** `499`
- **Unexpected Status / Errors (`Other`):** `0`
- **Database Verification (`appointments` table for `doctor_id=5`, `2026-12-15`, `10:30`):** `1` row created (**0 double-bookings**)

## Latency Summary
| Metric | Value |
|---|---|
| Requests | 500 |
| Failures | 0 (0.00%) |
| Throughput | 33.81 req/s |
| Min Latency | 983 ms |
| Median (50%) | 3000 ms |
| Average | 3053 ms |
| 95th Percentile | 4100 ms |
| Max Latency | 4511 ms |

## Assertion
**PASSED:** Exactly **1** appointment created (`201 Created`) and **499** requests rejected with `409 Conflict` (`0` double-bookings).
