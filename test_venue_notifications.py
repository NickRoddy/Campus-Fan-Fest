"""Venue-change notification experiments N01-N06 (Add-on 2).

Prerequisites: PostgreSQL + Redis running, schema/seed applied, the API running
(python -m uvicorn app.api.main:app --port 8000), and NO other notification
worker running (this script starts and stops its own).

  python test_venue_notifications.py --yes                       (Redis in Docker)
  python test_venue_notifications.py --yes --redis-control local (Redis started by hand)

Writes docs/venue_change_experiment_results.md and docs/evidence/venue_change/*.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
import urllib.error
import uuid
from pathlib import Path

from app.database.db import get_connection
from app.messaging.redis_client import redis_client
from app.messaging.venue_notifications import NOTIFICATION_STREAM

ROOT = Path(__file__).parent
EVIDENCE = ROOT / "docs" / "evidence" / "venue_change"
RESULTS = ROOT / "docs" / "venue_change_experiment_results.md"
EVENT_NAME = "Miami Heat Fan Watch Party"
CONFIRMED = list(range(1, 11))          # fictional attendees 1-10: confirmed
EXCLUDED = {11: "cancelled", 12: "rejected", 13: "pending", 14: "unavailable"}

args = None
out = []                                 # markdown lines
checks_all = []


# ----------------------------------------------------------------- helpers
def say(line=""):
    out.append(line)
    print(line, flush=True)


def sql(query, params=None, fetch=True):
    with get_connection() as c:
        with c.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall() if fetch else None


def event_id():
    return sql("SELECT event_id FROM events WHERE event_name=%s", (EVENT_NAME,))[0][0]


def api(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(args.api + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read()), time.time() - start
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}"), time.time() - start


def notifier_start(tag, **env):
    log = open(EVIDENCE / f"{tag}_notifier.log", "a", encoding="utf-8")
    e = dict(os.environ, PYTHONUNBUFFERED="1", **{k: str(v) for k, v in env.items()})
    p = subprocess.Popen([sys.executable, "-m", "app.notifier.worker"],
                         cwd=ROOT, env=e, stdout=log, stderr=subprocess.STDOUT)
    p.log = log
    return p


def notifier_stop(p):
    if p.poll() is None:
        p.terminate()
        p.wait(timeout=15)
    p.log.close()


def redis_stop():
    if args.redis_control == "docker":
        subprocess.run(["docker", "stop", "campus_redis"], check=True, capture_output=True)
    else:
        subprocess.run(["redis-cli", "-p", "6380", "shutdown", "nosave"], capture_output=True)
    time.sleep(1)


def redis_start():
    if args.redis_control == "docker":
        subprocess.run(["docker", "start", "campus_redis"], check=True, capture_output=True)
    else:
        d = Path(os.environ.get("REDIS_LOCAL_DIR", "/tmp/redisdata"))
        d.mkdir(exist_ok=True)
        subprocess.Popen(["redis-server", "--port", "6380", "--appendonly", "yes",
                          "--dir", str(d)], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
    for _ in range(30):
        try:
            redis_client.ping()
            return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("Redis did not come back")


def wait_for(cond, timeout=40):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.5)
    return False


def status_cli(change_id):
    r = subprocess.run([sys.executable, "-m", "app.notifier.status", "--change", change_id],
                       cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip()


def reset():
    """Known starting state: event at original venue, 10 confirmed attendees."""
    eid = event_id()
    sql("DELETE FROM notification_deliveries", fetch=False)
    sql("DELETE FROM venue_change_recipients", fetch=False)
    sql("DELETE FROM venue_changes", fetch=False)
    # Existing demo data may reference these reservations; detach it first.
    sql("UPDATE reservation_requests SET reservation_id=NULL WHERE reservation_id IN "
        "(SELECT reservation_id FROM reservations WHERE event_id=%s)", (eid,), fetch=False)
    if sql("SELECT to_regclass('cancellation_requests')")[0][0]:
        sql("DELETE FROM cancellation_requests WHERE reservation_id IN "
            "(SELECT reservation_id FROM reservations WHERE event_id=%s)", (eid,), fetch=False)
    sql("DELETE FROM reservations WHERE event_id=%s", (eid,), fetch=False)
    sql("UPDATE events SET venue=campus||' - Original Room', venue_version=0 "
        "WHERE event_id=%s", (eid,), fetch=False)
    try:
        redis_client.delete(NOTIFICATION_STREAM)
    except Exception:
        pass
    for a in CONFIRMED:
        sql("INSERT INTO reservations (attendee_id,event_id,idempotency_key,status) "
            "VALUES (%s,%s,%s,'confirmed')", (a, eid, str(uuid.uuid4())), fetch=False)
    for a, st in EXCLUDED.items():
        sql("INSERT INTO reservations (attendee_id,event_id,idempotency_key,status) "
            "VALUES (%s,%s,%s,%s)", (a, eid, str(uuid.uuid4()), st), fetch=False)


def snapshot(label):
    eid = event_id()
    v = sql("SELECT venue, venue_version, capacity FROM events WHERE event_id=%s", (eid,))[0]
    conf = sql("SELECT COUNT(*) FROM reservations WHERE event_id=%s AND status='confirmed'", (eid,))[0][0]
    ch = sql("SELECT COUNT(*) FROM venue_changes WHERE event_id=%s", (eid,))[0][0]
    dl = sql("SELECT COUNT(*) FROM notification_deliveries WHERE event_id=%s", (eid,))[0][0]
    say(f"**{label}:** event {eid} venue = `{v[0]}` (version {v[1]}), capacity {v[2]}, "
        f"confirmed reservations = {conf}, venue changes recorded = {ch}, "
        f"successful delivery records = {dl}")
    say()


def recipients_table(change_id):
    rows = sql("SELECT attendee_id,status,enqueued_at IS NOT NULL,attempts,"
               "duplicate_tasks_suppressed FROM venue_change_recipients "
               "WHERE change_id=%s ORDER BY attendee_id", (change_id,))
    say("| attendee | task status | in Redis | attempts | duplicate tasks suppressed |")
    say("|---:|---|---|---:|---:|")
    for r in rows:
        say(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} |")


def deliveries_table(change_id=None):
    q = ("SELECT delivery_id,attendee_id,venue_version,LEFT(change_id::text,8),"
         "to_char(delivered_at,'HH24:MI:SS') FROM notification_deliveries ")
    rows = sql(q + ("WHERE change_id=%s " if change_id else "") +
               "ORDER BY venue_version, attendee_id", (change_id,) if change_id else None)
    say("| delivery_id | attendee | venue version | change (first 8) | delivered at |")
    say("|---:|---:|---:|---|---|")
    for r in rows:
        say(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} |")
    return rows


def check(desc, ok):
    checks_all.append(ok)
    say(f"- {'PASS' if ok else 'FAIL'}: {desc}")


def per_change_counts(change_id):
    return sql("SELECT COUNT(*), COUNT(DISTINCT attendee_id) FROM notification_deliveries "
               "WHERE change_id=%s", (change_id,))[0]


def save(tag, name, text):
    (EVIDENCE / f"{tag}_{name}.txt").write_text(text + "\n", encoding="utf-8")


def header(tid, title, prediction, procedure):
    say(); say(f"## {tid}. {title}"); say()
    say(f"**Prediction:** {prediction}"); say()
    say("**Procedure:**")
    for i, s in enumerate(procedure, 1):
        say(f"{i}. {s}")
    say()


# ------------------------------------------------------------- experiments
def n01():
    header("N01", "Change the venue while the notification process is running",
           "The API returns quickly with 202; event venue becomes 'South Campus - Room 204' (v1); "
           "10 recipients (attendees 1-10) each get exactly one successful delivery; attendees 11-14 "
           "(cancelled/rejected/pending/unavailable) get none.",
           ["Reset event to the original venue with attendees 1-10 confirmed and 11-14 in other states.",
            "Start the notification worker.",
            "`POST /events/{id}/venue` with `{\"new_venue\": \"South Campus - Room 204\"}`.",
            "Wait until all tasks are delivered; query recipients, deliveries and the status command."])
    reset(); snapshot("Starting state")
    w = notifier_start("N01")
    time.sleep(2)
    code, body, secs = api("POST", f"/events/{event_id()}/venue", {"new_venue": "South Campus - Room 204"})
    cid = body["change_id"]
    wait_for(lambda: per_change_counts(cid)[0] == 10)
    time.sleep(1); notifier_stop(w)
    say(f"**Request/change identifier:** change_id `{cid}`, version {body['version']}, "
        f"API status {code}, API response time {secs*1000:.0f} ms, recipient_count {body['recipient_count']}, "
        f"queued {body.get('queued_for_delivery')}")
    say(); snapshot("Ending state"); say()
    recipients_table(cid); say(); deliveries_table(cid); say()
    save("N01", "status_command", status_cli(cid))
    rows, distinct = per_change_counts(cid)
    excl = sql("SELECT COUNT(*) FROM notification_deliveries WHERE attendee_id = ANY(%s)", (list(EXCLUDED),))[0][0]
    ev = api("GET", "/events")[1]
    cur = [e for e in ev if e["event_name"] == EVENT_NAME][0]
    check(f"current venue shown by GET /events = `{cur['venue']}` (v{cur['venue_version']})", cur["venue"] == "South Campus - Room 204" and cur["venue_version"] == 1)
    check(f"{rows} delivery records for {distinct} distinct recipients (expected 10 / 10)", rows == 10 and distinct == 10)
    check("attendees 11-14 (not confirmed) have 0 delivery records and are not recipients", excl == 0 and sql("SELECT COUNT(*) FROM venue_change_recipients WHERE change_id=%s AND attendee_id = ANY(%s)", (cid, list(EXCLUDED)))[0][0] == 0)
    check(f"API returned 202 in {secs*1000:.0f} ms without waiting for delivery", code == 202)
    return cid


def n02():
    header("N02", "Stop the notification process, accept a venue change, restart",
           "With the worker stopped the venue still changes (v1) and the change is recorded; 10 tasks "
           "are visible as pending (0 delivered); after restart all 10 get one delivery.",
           ["Reset state; make sure no worker is running.",
            "`POST /events/{id}/venue` with `{\"new_venue\": \"South Campus - Room 204\"}`.",
            "Run the status command to identify pending work.",
            "Start the worker; wait; query recipients, deliveries and status again."])
    reset(); snapshot("Starting state")
    code, body, secs = api("POST", f"/events/{event_id()}/venue", {"new_venue": "South Campus - Room 204"})
    cid = body["change_id"]
    say(f"**Change identifier:** `{cid}` (v{body['version']}), API status {code}, queued {body.get('queued_for_delivery')}")
    say(); snapshot("State while worker is stopped")
    before = status_cli(cid); save("N02", "status_before_restart", before)
    say(); say("Status command output while the worker was stopped (`docs/evidence/venue_change/N02_status_before_restart.txt`):")
    say("```"); say(before); say("```")
    st = api("GET", f"/venue-changes/{cid}")[1]
    check(f"change recorded and visible; pending={st['pending']}, delivered={st['delivered']}, deliveries={st['successful_delivery_records']}", st["pending"] == 10 and st["delivered"] == 0)
    w = notifier_start("N02")
    wait_for(lambda: per_change_counts(cid)[0] == 10)
    time.sleep(1); notifier_stop(w)
    after = status_cli(cid); save("N02", "status_after_restart", after)
    say(); say("Status command output after the worker restarted:"); say("```"); say(after); say("```")
    recipients_table(cid); say(); deliveries_table(cid); say()
    rows, distinct = per_change_counts(cid)
    check(f"after restart: {rows} delivery records for {distinct} distinct recipients (expected 10 / 10)", rows == 10 and distinct == 10)


def n03():
    header("N03", "Deliver the same notification task more than once",
           "10 deliveries exist after the first pass. Re-injecting the same 10 tasks plus 2 extra copies "
           "for attendee 3 (12 duplicate tasks) leaves exactly 10 delivery records; 12 duplicates are counted as suppressed.",
           ["Reset; start worker; accept the change; wait for 10 deliveries.",
            "Publish duplicate copies of the same stream tasks directly to Redis (same change_id, same attendees).",
            "Wait for the worker to drain the stream; count delivery rows per attendee."])
    reset(); snapshot("Starting state")
    w = notifier_start("N03"); time.sleep(2)
    code, body, _ = api("POST", f"/events/{event_id()}/venue", {"new_venue": "South Campus - Room 204"})
    cid = body["change_id"]
    wait_for(lambda: per_change_counts(cid)[0] == 10)
    say(f"**Change identifier:** `{cid}` (v1). First pass complete: {per_change_counts(cid)[0]} delivery records.")
    inject = CONFIRMED + [3, 3]
    for a in inject:
        redis_client.xadd(NOTIFICATION_STREAM, {"payload": json.dumps({
            "change_id": cid, "event_id": body["event_id"], "version": 1,
            "previous_venue": body["previous_venue"], "new_venue": body["new_venue"],
            "attendee_id": a})})
    say(f"Injected {len(inject)} duplicate tasks (attendees 1-10 once, attendee 3 two extra times).")
    wait_for(lambda: sql("SELECT COALESCE(SUM(duplicate_tasks_suppressed),0) FROM venue_change_recipients WHERE change_id=%s", (cid,))[0][0] >= len(inject))
    time.sleep(1); notifier_stop(w)
    say(); recipients_table(cid); say(); deliveries_table(cid); say()
    rows, distinct = per_change_counts(cid)
    dup = sql("SELECT SUM(duplicate_tasks_suppressed) FROM venue_change_recipients WHERE change_id=%s", (cid,))[0][0]
    a3 = sql("SELECT COUNT(*) FROM notification_deliveries WHERE change_id=%s AND attendee_id=3", (cid,))[0][0]
    check(f"{rows} delivery records for {distinct} attendees after {len(inject)} duplicate tasks (expected 10 / 10)", rows == 10 and distinct == 10)
    check(f"attendee 3 (received 3 copies of the task) has {a3} delivery record", a3 == 1)
    check(f"{dup} duplicate tasks were detected and suppressed (expected {len(inject)})", int(dup) == len(inject))
    unacked = status_cli(cid); save("N03", "status_command", unacked)
    return cid


def n04():
    header("N04", "Change the venue a second time",
           "Second change gets a new change_id and version 2. Between the changes attendee 10 cancels and attendee 15 "
           "confirms, so v2 recipients are attendees 1-9 and 15. All 10 get a v2 delivery (total 20 rows: 10 for v1, 10 for v2); "
           "v1 is reported as OLDER and v2 as LATEST.",
           ["Reset; start worker; accept change 1 and wait for 10 deliveries.",
            "Cancel attendee 10's reservation and confirm attendee 15 (changes made *between* venue changes).",
            "`POST` a second venue change `South Campus - Room 310`; wait.",
            "Query both changes, deliveries, the status command and `/attendees/{id}/notifications`."])
    reset(); snapshot("Starting state")
    w = notifier_start("N04"); time.sleep(2)
    eid = event_id()
    _, b1, _ = api("POST", f"/events/{eid}/venue", {"new_venue": "South Campus - Room 204"})
    wait_for(lambda: per_change_counts(b1["change_id"])[0] == 10)
    sql("UPDATE reservations SET status='cancelled' WHERE event_id=%s AND attendee_id=10", (eid,), fetch=False)
    sql("INSERT INTO reservations (attendee_id,event_id,idempotency_key,status) VALUES (15,%s,%s,'confirmed')", (eid, str(uuid.uuid4())), fetch=False)
    _, b2, _ = api("POST", f"/events/{eid}/venue", {"new_venue": "South Campus - Room 310"})
    wait_for(lambda: per_change_counts(b2["change_id"])[0] == 10)
    time.sleep(1); notifier_stop(w)
    say(f"**Change 1:** `{b1['change_id']}` v{b1['version']} ({b1['previous_venue']} -> {b1['new_venue']})")
    say(f"**Change 2:** `{b2['change_id']}` v{b2['version']} ({b2['previous_venue']} -> {b2['new_venue']})")
    say(); snapshot("Ending state"); say()
    say("Recipients of change 2:"); say(); recipients_table(b2["change_id"]); say()
    say("All deliveries (both changes):"); say(); rows = deliveries_table(); say()
    s1 = api("GET", f"/venue-changes/{b1['change_id']}")[1]
    s2 = api("GET", f"/venue-changes/{b2['change_id']}")[1]
    save("N04", "status_command", status_cli(b1["change_id"]) + "\n\n" + status_cli(b2["change_id"]))
    n1 = api("GET", "/attendees/3/notifications")[1]
    say("`GET /attendees/3/notifications`:"); say("```"); say(json.dumps(n1, indent=2)); say("```")
    r2 = {r[0] for r in sql("SELECT attendee_id FROM venue_change_recipients WHERE change_id=%s", (b2["change_id"],))}
    check("second change has a different change_id and version 2", b1["change_id"] != b2["change_id"] and b2["version"] == 2)
    check(f"v2 recipient set = attendees 1-9 and 15 (got {sorted(r2)})", r2 == set(range(1, 10)) | {15})
    check(f"v1: {per_change_counts(b1['change_id'])}, v2: {per_change_counts(b2['change_id'])} (rows, distinct) = (10,10) each", per_change_counts(b1["change_id"]) == (10, 10) and per_change_counts(b2["change_id"]) == (10, 10))
    check("attendee 10 (cancelled between changes) has the v1 delivery only; attendee 15 has the v2 delivery only",
          sql("SELECT COUNT(*) FROM notification_deliveries WHERE attendee_id=10 AND venue_version=2")[0][0] == 0
          and sql("SELECT COUNT(*) FROM notification_deliveries WHERE attendee_id=15 AND venue_version=1")[0][0] == 0)
    check(f"v1 reported is_latest={s1['is_latest']} (OLDER), v2 is_latest={s2['is_latest']} (LATEST)", s1["is_latest"] is False and s2["is_latest"] is True)
    check("attendee 3's notifications list v1 as not latest and v2 as latest", [n["is_latest"] for n in n1] == [False, True])


def n05():
    header("N05", "Interrupt the worker after recording a delivery but before acknowledging",
           "The worker exits right after committing the first delivery record and before XACK. Afterwards: 1 delivery, "
           "9 tasks still pending, Redis shows unacknowledged tasks. After restart the first task is seen again and "
           "suppressed as a duplicate (not a second delivery); the other 9 are delivered. Final: 10 deliveries, 0 unacknowledged.",
           ["Reset; start the worker with `NOTIFIER_CRASH_AFTER_DELIVERY=1` (hook that calls `os._exit(1)` after the delivery commit, before `XACK`).",
            "Accept a venue change; the worker crashes after its first delivery record.",
            "Inspect PostgreSQL and Redis; restart the worker normally; wait; inspect again."])
    reset(); snapshot("Starting state")
    w = notifier_start("N05", NOTIFIER_CRASH_AFTER_DELIVERY=1); time.sleep(2)
    _, body, _ = api("POST", f"/events/{event_id()}/venue", {"new_venue": "South Campus - Room 204"})
    cid = body["change_id"]
    try:
        w.wait(timeout=20)
    except subprocess.TimeoutExpired:
        pass
    code = w.returncode; w.log.close()
    say(f"**Change identifier:** `{cid}` (v1). Worker exit code after the simulated crash: {code}")
    mid = status_cli(cid); save("N05", "status_after_crash", mid)
    say(); say("Status after the crash (`docs/evidence/venue_change/N05_status_after_crash.txt`):"); say("```"); say(mid); say("```")
    st = api("GET", f"/venue-changes/{cid}")[1]
    unacked = redis_client.xpending(NOTIFICATION_STREAM, "venue_notifiers")["pending"]
    check(f"after crash: delivered={st['delivered']}, pending={st['pending']}, unacknowledged Redis tasks={unacked}", st["delivered"] == 1 and st["pending"] == 9 and unacked >= 1)
    first = sql("SELECT attendee_id FROM notification_deliveries WHERE change_id=%s", (cid,))[0][0]
    say(f"The attendee delivered before the crash was attendee {first}.")
    w = notifier_start("N05")
    wait_for(lambda: per_change_counts(cid)[0] == 10 and redis_client.xpending(NOTIFICATION_STREAM, "venue_notifiers")["pending"] == 0)
    time.sleep(1); notifier_stop(w)
    after = status_cli(cid); save("N05", "status_after_restart", after)
    say(); say("Status after restart:"); say("```"); say(after); say("```")
    recipients_table(cid); say(); deliveries_table(cid); say()
    rows, distinct = per_change_counts(cid)
    dup = sql("SELECT duplicate_tasks_suppressed FROM venue_change_recipients WHERE change_id=%s AND attendee_id=%s", (cid, first))[0][0]
    unacked = redis_client.xpending(NOTIFICATION_STREAM, "venue_notifiers")["pending"]
    check(f"final: {rows} delivery records for {distinct} attendees (expected 10 / 10)", rows == 10 and distinct == 10)
    check(f"attendee {first} (delivered before crash) was retried and suppressed {dup} time(s), still 1 delivery row", dup == 1 and sql("SELECT COUNT(*) FROM notification_deliveries WHERE change_id=%s AND attendee_id=%s", (cid, first))[0][0] == 1)
    check(f"no unacknowledged tasks remain in Redis ({unacked})", unacked == 0)


def n06():
    header("N06 (supplemental)", "Venue saved but publishing to Redis fails",
           "With Redis stopped the API still returns 202 and records the change and 10 recipients, marked as not yet in "
           "Redis. After Redis and the worker restart, startup recovery republishes the 10 tasks and each recipient gets one delivery.",
           ["Reset; stop Redis; no worker running.",
            "`POST` a venue change; inspect PostgreSQL and the status command.",
            "Start Redis, then the worker (its startup recovery republishes unpublished work); wait; inspect."])
    reset(); snapshot("Starting state")
    redis_stop()
    code, body, _ = api("POST", f"/events/{event_id()}/venue", {"new_venue": "South Campus - Room 204"})
    cid = body["change_id"]
    say(f"**Change identifier:** `{cid}`; API status {code}; notification_work = `{body.get('notification_work')}`")
    mid = status_cli(cid); save("N06", "status_redis_down", mid)
    say(); say("Status while Redis was down:"); say("```"); say(mid); say("```")
    st = api("GET", f"/venue-changes/{cid}")[1]
    check(f"change recorded with {st['recipient_count']} recipients; {st['pending_not_yet_in_redis']} not yet in Redis", code == 202 and st["pending_not_yet_in_redis"] == 10)
    redis_start()
    w = notifier_start("N06")
    wait_for(lambda: per_change_counts(cid)[0] == 10)
    time.sleep(1); notifier_stop(w)
    after = status_cli(cid); save("N06", "status_after_recovery", after)
    say(); say("Status after recovery:"); say("```"); say(after); say("```")
    deliveries_table(cid); say()
    rows, distinct = per_change_counts(cid)
    check(f"recovery delivered {rows} records for {distinct} attendees (expected 10 / 10)", rows == 10 and distinct == 10)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--api", default="http://localhost:8000")
    p.add_argument("--redis-control", choices=["docker", "local"], default="docker")
    p.add_argument("--only", help="e.g. N03")
    p.add_argument("--yes", action="store_true",
                   help="confirm that reservations of the Miami Heat event and all venue-change "
                        "tables may be reset (use a demonstration database)")
    args = p.parse_args()
    if not args.yes:
        sys.exit("This script RESETS the reservations of '" + EVENT_NAME + "' and clears "
                 "venue_changes / venue_change_recipients / notification_deliveries.\n"
                 "Run it on a demonstration database and add --yes to continue.")
    # Fictional test attendees 1-15: create any that are missing (explicit ids).
    for a in range(1, 16):
        sql("INSERT INTO attendees (attendee_id, full_name, email) VALUES (%s, %s, %s) "
            "ON CONFLICT DO NOTHING",
            (a, f"Venue Test Attendee {a}", f"venue.test.{a}@example.com"), fetch=False)
    sql("SELECT setval(pg_get_serial_sequence('attendees','attendee_id'), "
        "(SELECT MAX(attendee_id) FROM attendees))")
    present = {r[0] for r in sql("SELECT attendee_id FROM attendees WHERE attendee_id BETWEEN 1 AND 15")}
    if present != set(range(1, 16)):
        sys.exit(f"Could not create test attendees; missing {sorted(set(range(1, 16)) - present)}")
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    for f in EVIDENCE.glob("*"):
        if not args.only or f.name.startswith(args.only):
            f.unlink()
    say("# Venue-change notification experiment results (N01-N06)"); say()
    say(f"Run at {time.strftime('%Y-%m-%d %H:%M:%S')} against event **{EVENT_NAME}**. "
        "All attendees are fictional (ids 1-20). Starting reservations are inserted directly "
        "into PostgreSQL (attendees 1-10 `confirmed`; 11 `cancelled`, 12 `rejected`, 13 `pending`, "
        "14 `unavailable`) so each experiment starts from a known state. Venue changes go through the real "
        "HTTP API and notifications through the real worker and Redis.")
    tests = {"N01": n01, "N02": n02, "N03": n03, "N04": n04, "N05": n05, "N06": n06}
    for k, fn in tests.items():
        if not args.only or args.only == k:
            fn()
    say(); say("## Summary"); say()
    say(f"{sum(checks_all)} of {len(checks_all)} checks passed.")
    RESULTS.write_text("\n".join(out) + "\n", encoding="utf-8")
    sys.exit(0 if all(checks_all) else 1)
