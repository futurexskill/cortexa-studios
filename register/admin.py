"""Discovery Hour admin (runs on our Mac with the normal AWS login; no web admin page to attack).

  python register/admin.py list [--status pending|approved|declined|all]
  python register/admin.py slots [YYYY-MM-DD]                 grid of free / held / blocked slots
  python register/admin.py approve CX-ABC123 [--location "..."] [--note "..."]   (default: config default_location)
  python register/admin.py decline CX-ABC123 [--reason "..."]
  python register/admin.py reschedule CX-ABC123 2026-12-20T14:00 [--location "..."]
  python register/admin.py block 2026-12-25 | 2026-12-24T19:00        (whole day or one slot)
  python register/admin.py unblock 2026-12-25
  python register/admin.py config show
  python register/admin.py config set KEY JSON_VALUE      e.g. config set open false / config set min_lead_hours 6
  python register/admin.py config add-range 2027-01-02 2027-01-10 10:00 20:00
  python register/admin.py export [file.csv]              bookings (default ~/Downloads/discovery-bookings-<stamp>.csv)
  python register/admin.py export-marketing [file.csv]    opted-in workshop email list with consent dates
  python register/admin.py unsubscribe EMAIL              remove someone from the workshop email list
  python register/admin.py stats [--days 30]              page views + requests per day, flyer vs direct
  python register/admin.py draft CX-ABC123 [received|confirm|decline]   print a ready-to-paste email (send from Gmail by hand)

Emails go out with SES from the address in config (from_email)."""
import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lambda"))
import app as A  # noqa: E402
from botocore.exceptions import ClientError  # noqa: E402

A.SECRET = A.SECRET or A.boto3.client("ssm", region_name=A.REGION).get_parameter(
    Name="/cortexa/discovery/unsub-secret", WithDecryption=True)["Parameter"]["Value"]


def bookings():
    return sorted((d for _, d in A.query("BOOKING")), key=lambda d: d["slot"])


def save_booking(c, bk):
    A.ddb.put_item(TableName=A.TABLE, Item=A.put_doc("BOOKING", bk["id"], bk, A.expire_at(c, bk["slot"])))


def get(bid):
    bk = A.get_item("BOOKING", bid.upper())
    if not bk: sys.exit(f"no booking {bid}")
    return bk


def log(bk, what):
    bk.setdefault("history", []).append(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {what}")


def mail(c, bk, subject, body):
    try:
        A.send(c, bk["email"], subject, f"Hi {bk['name'].split()[0]},\n\n{body}{A.FOOT}")
        print("  emailed", bk["email"])
    except ClientError as e:
        print("  EMAIL FAILED:", e.response["Error"]["Message"])


def guardian(bk):
    return "\n\nPlease remember: anyone 18 or under attends with their parent or guardian for the whole hour." if bk["ages"] else ""


def cmd_list(a):
    c = A.config()
    for bk in bookings():
        if a.status != "all" and bk["status"] != a.status: continue
        print(f"{bk['id']}  {bk['status']:9} {bk['slot']}  {A.people(bk):<50} {bk.get('city', ''):<16}"
              f"{' promo' if bk.get('marketing') else ''}{'  alt: ' + bk['alt'] if bk['alt'] else ''}"
              f"{'  note: ' + bk['notes'].replace(chr(10), ' ') if bk.get('notes') else ''}")
    print(f"({len(bookings())} total)  tz {c['tz']}")


def cmd_slots(a):
    c = A.config(); held = {}
    for sk, d in A.query("SLOT"): held.setdefault(sk.split("#")[0], []).append(d["id"])
    blocked = set(c["blocked"])
    for k in sorted(set(A.all_slots(c)) | {x for x in blocked if "T" in x} | set(held)):
        if a.day and not k.startswith(a.day): continue
        st = f"{len(held[k])} request(s): " + ", ".join(held[k]) if k in held else ("blocked" if k in blocked or k[:10] in blocked else "free")
        print(f"{k}  {A.slot_label(c, k):<12} {st}")
    for d in sorted(x for x in blocked if "T" not in x): print(f"{d}  whole day blocked")


def cmd_approve(a):
    c = A.config(); bk = get(a.id)
    a.location = a.location or c.get("default_location") or sys.exit("give --location")
    if bk["status"] == "declined": sys.exit("declined: rebook with reschedule first")
    bk["status"], bk["location"] = "approved", a.location; log(bk, "approved"); save_booking(c, bk)
    mail(c, bk, f"Confirmed: your free AI Discovery Hour, {A.long_label(c, bk['slot'])}",
         f"You're confirmed for a free AI Discovery Hour with Cortexa.\n\n  When: {A.long_label(c, bk['slot'])}\n"
         f"  Where: {a.location}\n"
         + (f"  Map: {c['maps_url']}\n" if c.get("maps_url") and a.location == c.get("default_location") else "") +
         f"  Who: {A.people(bk)}\n  Booking: {bk['id']}\n"
         + (f"\n{a.note}\n" if a.note else "") +
         "\nNothing to bring except your curiosity, and a phone or laptop if you'd like to try things yourself." + guardian(bk))
    print("approved", bk["id"])


def cmd_decline(a):
    c = A.config(); bk = get(a.id)
    A.ddb.delete_item(TableName=A.TABLE, Key={"pk": {"S": "SLOT"}, "sk": {"S": f"{bk['slot']}#{bk['id']}"}})
    bk["status"] = "declined"; log(bk, "declined"); save_booking(c, bk)
    mail(c, bk, "About your AI Discovery Hour request",
         "Thank you for your interest in a free AI Discovery Hour. Unfortunately we can't host your request for "
         f"{A.long_label(c, bk['slot'])}." + (f"\n\n{a.reason}" if a.reason else "") +
         "\n\nYou're welcome to pick another time at https://cortexa.media/register")
    print("declined", bk["id"], "and freed", bk["slot"])


def cmd_reschedule(a):
    c = A.config(); bk = get(a.id); new = a.slot
    if new not in set(A.all_slots(c)): sys.exit(f"{new} is not a configured, unblocked slot")
    ttl = A.expire_at(c, new); old = bk["slot"]
    tx = [{"Put": {"TableName": A.TABLE, "Item": A.put_doc("SLOT", f"{new}#{bk['id']}", {"id": bk["id"]}, ttl)}}]
    if bk["status"] != "declined":
        tx.append({"Delete": {"TableName": A.TABLE, "Key": {"pk": {"S": "SLOT"}, "sk": {"S": f"{old}#{bk['id']}"}}}})
    bk["slot"] = new
    if a.location: bk["location"] = a.location
    if bk["status"] == "declined": bk["status"] = "pending"
    log(bk, f"rescheduled {old} -> {new}")
    tx.append({"Put": {"TableName": A.TABLE, "Item": A.put_doc("BOOKING", bk["id"], bk, ttl)}})
    try: A.ddb.transact_write_items(TransactItems=tx)
    except ClientError as e: sys.exit(f"could not move it ({e.response['Error']['Code']})")
    where = bk.get("location") or c["area"]
    mail(c, bk, f"New time for your AI Discovery Hour: {A.long_label(c, new)}",
         f"Your Discovery Hour has moved to a new time.\n\n  When: {A.long_label(c, new)}\n  Where: {where}\n"
         f"  Booking: {bk['id']}\n\nIf this time doesn't work, just reply and we'll find another." + guardian(bk))
    print("rescheduled", bk["id"], old, "->", new)


def set_cfg(c, **kw):
    cur = A.get_item("CONFIG", "main") or {}
    cur.update(kw)
    A.ddb.put_item(TableName=A.TABLE, Item=A.put_doc("CONFIG", "main", cur))


def cmd_block(a):
    c = A.config(); b = sorted(set(c["blocked"]) | {a.when}); set_cfg(c, blocked=b); print("blocked", a.when)
    held = [sk for sk, _ in A.query("SLOT") if sk.startswith(a.when)]
    if held: print("  note: already booked inside it:", ", ".join(held), "(decline or reschedule them)")


def cmd_unblock(a):
    c = A.config(); set_cfg(c, blocked=[x for x in c["blocked"] if x != a.when]); print("unblocked", a.when)


def cmd_config(a):
    c = A.config()
    if a.op == "show": print(json.dumps(c, indent=2)); return
    if a.op == "set":
        k, v = a.args[0], json.loads(a.args[1]) if a.args[1][:1] in '[{"tf0123456789-n' else a.args[1]
        if k not in A.DEFAULT_CONFIG: sys.exit(f"unknown key {k}")
        set_cfg(c, **{k: v}); print("set", k, "=", json.dumps(v)); return
    if a.op == "add-range":
        f, t, o, cl = a.args; set_cfg(c, ranges=c["ranges"] + [{"from": f, "to": t, "open": o, "close": cl}]); print("added", f, t, o, cl)


def out_path(p, name):
    return Path(p).expanduser() if p else Path.home() / "Downloads" / f"{name}-{datetime.now():%Y%m%d-%H%M}.csv"


def cmd_export(a):
    c, p = A.config(), out_path(a.file, "discovery-bookings")
    with open(p, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "status", "date", "time", "parents", "email", "mobile", "city", "children", "second_choice",
                    "workshop_emails", "notes", "location", "created", "source"])
        for bk in bookings():
            w.writerow([bk["id"], bk["status"], bk["slot"][:10], A.slot_label(c, bk["slot"]), " & ".join(bk.get("parents", [bk["name"]])),
                        bk["email"], bk["phone"], bk.get("city", ""), ", ".join(f"{k['name']} ({k['age']})" for k in bk.get("kids", [])),
                        bk["alt"], "yes" if bk.get("marketing") else "no", bk.get("notes", ""),
                        bk.get("location", ""), bk["created"], bk.get("source", "")])
    print("wrote", p)


def cmd_export_marketing(a):
    p = out_path(a.file, "cortexa-workshop-list")
    with open(p, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["email", "name", "city", "consented_at", "consent_text", "unsubscribe_link"])
        for _, d in A.query("MARKETING"):
            w.writerow([d["email"], d["name"], d.get("city", ""), d["consented_at"], d["consent_text"], A.unsub_link(d["email"])])
    print("wrote", p)


def cmd_draft(a):
    """print a ready-to-paste email (for sending by hand from Gmail while SES can't email the public)"""
    c = A.config(); bk = get(a.id); first = bk["name"].split()[0]
    if a.kind == "received":
        subj, body = "Appointment request received: we will email you to confirm the time", A.ack_text(c, bk)
    elif a.kind == "confirm":
        loc = a.location or c.get("default_location")
        subj = f"Confirmed: your free AI Discovery Hour, {A.long_label(c, bk['slot'])}"
        body = (f"Hi {first},\n\nYou're confirmed for a free AI Discovery Hour with Cortexa.\n\n  When: {A.long_label(c, bk['slot'])}\n"
                f"  Where: {loc}\n" + (f"  Map: {c['maps_url']}\n" if c.get("maps_url") and loc == c.get("default_location") else "") +
                f"  Who: {A.people(bk)}\n  Booking: {bk['id']}\n\nNothing to bring except your curiosity, and a phone or laptop "
                "if you'd like to try things yourself." + guardian(bk) + A.FOOT)
    else:
        subj = "About your AI Discovery Hour request"
        body = (f"Hi {first},\n\nThank you for your interest in a free AI Discovery Hour. Unfortunately we can't host your request for "
                f"{A.long_label(c, bk['slot'])}.\n\nYou're welcome to pick another time at https://cortexa.media/register" + A.FOOT)
    print(f"To: {bk['email']}\nSubject: {subj}\n\n{body}")


def cmd_stats(a):
    """register-page views (from the page's availability call; source only, no IPs) and requests, per day, flyer vs direct"""
    import time as _t
    from collections import defaultdict
    c = A.config(); tz = A.tzinfo(c)
    logs = A.boto3.client("logs", region_name=A.REGION)
    start = int((_t.time() - a.days * 86400) * 1000)
    views = defaultdict(lambda: defaultdict(int)); kw = dict(logGroupName="/aws/lambda/cortexa-discovery", startTime=start, filterPattern='"view"')
    while True:
        r = logs.filter_log_events(**kw)
        for e in r["events"]:
            m = e["message"].split()
            if len(m) >= 2 and m[0] == "view":
                d = datetime.fromtimestamp(e["timestamp"] / 1000, tz).date().isoformat(); views[d][m[1]] += 1
        if not r.get("nextToken"): break
        kw["nextToken"] = r["nextToken"]
    reqs = defaultdict(lambda: defaultdict(int))
    for bk in bookings():
        d = datetime.fromisoformat(bk["created"]).astimezone(tz).date().isoformat()
        if d < datetime.fromtimestamp(start / 1000, tz).date().isoformat(): continue
        reqs[d][bk.get("source") or "direct"] += 1
    days = sorted(set(views) | set(reqs))
    print(f"{'day':<12}{'views':>7}{'flyer':>7}{'direct':>8} | {'requests':>9}{'flyer':>7}{'direct':>8}")
    T = [0] * 6
    for d in days:
        v, q = views[d], reqs[d]
        row = [sum(v.values()), v.get("flyer", 0), sum(n for k, n in v.items() if k != "flyer"),
               sum(q.values()), q.get("flyer", 0), sum(n for k, n in q.items() if k != "flyer")]
        T = [x + y for x, y in zip(T, row)]
        print(f"{d:<12}{row[0]:>7}{row[1]:>7}{row[2]:>8} | {row[3]:>9}{row[4]:>7}{row[5]:>8}")
    print(f"{'total':<12}{T[0]:>7}{T[1]:>7}{T[2]:>8} | {T[3]:>9}{T[4]:>7}{T[5]:>8}")
    if T[0]: print(f"conversion: {100 * T[3] / T[0]:.0f}% of page views sent a request (views kept 30 days)")


def cmd_unsubscribe(a):
    A.ddb.delete_item(TableName=A.TABLE, Key={"pk": {"S": "MARKETING"}, "sk": {"S": A.h(a.email.lower())}}); print("removed", a.email)


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    x = sp.add_parser("list"); x.add_argument("--status", default="all")
    x = sp.add_parser("slots"); x.add_argument("day", nargs="?")
    x = sp.add_parser("approve"); x.add_argument("id"); x.add_argument("--location"); x.add_argument("--note")
    x = sp.add_parser("decline"); x.add_argument("id"); x.add_argument("--reason")
    x = sp.add_parser("reschedule"); x.add_argument("id"); x.add_argument("slot"); x.add_argument("--location")
    x = sp.add_parser("block"); x.add_argument("when")
    x = sp.add_parser("unblock"); x.add_argument("when")
    x = sp.add_parser("config"); x.add_argument("op", choices=["show", "set", "add-range"]); x.add_argument("args", nargs="*")
    x = sp.add_parser("export"); x.add_argument("file", nargs="?")
    x = sp.add_parser("export-marketing"); x.add_argument("file", nargs="?")
    x = sp.add_parser("unsubscribe"); x.add_argument("email")
    x = sp.add_parser("stats"); x.add_argument("--days", type=int, default=30)
    x = sp.add_parser("draft"); x.add_argument("id"); x.add_argument("kind", choices=["received", "confirm", "decline"], nargs="?", default="confirm"); x.add_argument("--location")
    a = ap.parse_args()
    {"list": cmd_list, "slots": cmd_slots, "approve": cmd_approve, "decline": cmd_decline, "reschedule": cmd_reschedule,
     "block": cmd_block, "unblock": cmd_unblock, "config": cmd_config, "export": cmd_export,
     "export-marketing": cmd_export_marketing, "unsubscribe": cmd_unsubscribe, "draft": cmd_draft, "stats": cmd_stats}[a.cmd](a)


if __name__ == "__main__":
    main()
