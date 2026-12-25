"""Cortexa Discovery Hour bookings: AWS Lambda behind a Function URL (cortexa.media/register).

Routes
  GET  /availability   free one-hour slots, built from the CONFIG item (dates, hours, blocks): no code change to extend
  POST /book           validate -> hold the slot + store the booking in ONE DynamoDB transaction (no double booking)
                        -> SES acknowledgement to the booker + a notice to the organiser

DynamoDB table `cortexa-discovery` (pk, sk), encrypted at rest, private, TTL on `ttl`:
  CONFIG/main         settings, edited with admin.py
  SLOT/<YYYY-MM-DDTHH:MM>#<id>   one marker per request (several parents may request the same time; the organiser
                            decides). A slot only closes when blocked, or when max_per_slot > 0 and that many requests exist.
  BOOKING/<id>        the request; personal data deleted by TTL 90 days after the session
  MARKETING/<emailhash>     only if they ticked the (unticked-by-default) workshop-email box: name, email, dated consent
                            record (CASL); kept until they unsubscribe, which deletes it
  RATE/<iphash>#<hour>, EMAIL/<emailhash>   spam limits (hashes only, short TTL)
Never logs personal data."""
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from datetime import date, datetime, timedelta, timezone

import boto3
from botocore.exceptions import ClientError

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    ZoneInfo = None

TABLE = os.environ.get("TABLE", "cortexa-discovery")
REGION = os.environ.get("AWS_REGION", "us-east-1")
ddb = boto3.client("dynamodb", region_name=REGION)
ses = boto3.client("sesv2", region_name=REGION)
RETAIN_DAYS = 90
SECRET = os.environ.get("UNSUB_SECRET", "")
METRO = ["Anmore", "Belcarra", "Bowen Island", "Burnaby", "Coquitlam", "Delta", "Electoral Area A", "Langley City",
         "Langley Township", "Lions Bay", "Maple Ridge", "New Westminster", "North Vancouver City",
         "North Vancouver District", "Pitt Meadows", "Port Coquitlam", "Port Moody", "Richmond", "Surrey",
         "Tsawwassen First Nation", "Vancouver", "West Vancouver", "White Rock"]
MARKETING_TEXT = ("Yes, email me about future Cortexa AI workshops and events. "
                  "I can unsubscribe at any time with one click.")

DEFAULT_CONFIG = {
    "open": True,
    "tz": "America/Vancouver",
    "ranges": [{"from": "2026-12-19", "to": "2026-12-26", "open": "10:00", "close": "20:00"}],
    "slot_minutes": 60,
    "blocked": [],                    # "YYYY-MM-DD" (whole day) or "YYYY-MM-DDTHH:MM" (one slot)
    "min_lead_hours": 12,
    "max_adults": 4, "max_young": 4,
    "area": "Waves Coffee House, 4250 Kingsway, Burnaby (Metrotown)",
    "maps_url": "https://www.google.com/maps/search/?api=1&query=Waves+Coffee+House+4250+Kingsway+Burnaby+BC",
    "from_email": "Cortexa <hello@cortexa.media>",
    "reply_to": "",
    "notify": "",
    "default_location": "Waves Coffee House, 4250 Kingsway, Burnaby (Metrotown)",
    "max_per_slot": 0,                # 0 = no limit: many parents may request the same time (user 2026-12-16)
    "weekly": None,                   # {"weeks": 4, "weekday": ["18:00"], "weekend": ["11:00"]}: rolling slots from today, replaces ranges
    "verify_email": False,            # True = parent must click a link first (2 h hold); False = no verification click; request is live at once (you approve anyway)
}


# ------------------------------------------------------------------ dynamo helpers (plain JSON in a "doc" attribute)
def get_item(pk, sk):
    r = ddb.get_item(TableName=TABLE, Key={"pk": {"S": pk}, "sk": {"S": sk}}, ConsistentRead=True)
    return json.loads(r["Item"]["doc"]["S"]) if "Item" in r else None


def put_doc(pk, sk, doc, ttl=None):
    it = {"pk": {"S": pk}, "sk": {"S": sk}, "doc": {"S": json.dumps(doc)}}
    if ttl: it["ttl"] = {"N": str(int(ttl))}
    return it


def query(pk):
    out, kw = [], dict(TableName=TABLE, KeyConditionExpression="pk = :p", ExpressionAttributeValues={":p": {"S": pk}})
    while True:
        r = ddb.query(**kw)
        out += [(i["sk"]["S"], json.loads(i["doc"]["S"]) if "doc" in i else {}) for i in r["Items"]]
        if "LastEvaluatedKey" not in r: return out
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]


def config():
    c = dict(DEFAULT_CONFIG)
    c.update(get_item("CONFIG", "main") or {})
    return c


# ------------------------------------------------------------------ time + slots
def tzinfo(c):
    if ZoneInfo:
        try: return ZoneInfo(c["tz"])
        except Exception: pass
    return timezone(timedelta(hours=-8))      # PST fallback


def hm(s):
    h, m = s.split(":"); return int(h) * 60 + int(m)


def all_slots(c):
    """every configured slot key in order, blocked ones excluded"""
    blocked, step, keys = set(c["blocked"]), int(c["slot_minutes"]), []
    wk = c.get("weekly")
    if wk:
        d = datetime.now(tzinfo(c)).date()
        for _ in range(int(wk.get("weeks", 4)) * 7):
            for t in (wk.get("weekend") if d.weekday() >= 5 else wk.get("weekday")) or []:
                k = f"{d.isoformat()}T{t}"
                if d.isoformat() not in blocked and k not in blocked: keys.append(k)
            d += timedelta(days=1)
        return sorted(set(keys))
    for r in c["ranges"]:
        d, end = date.fromisoformat(r["from"]), date.fromisoformat(r["to"])
        while d <= end:
            if d.isoformat() not in blocked:
                m = hm(r["open"])
                while m + step <= hm(r["close"]):
                    k = f"{d.isoformat()}T{m // 60:02d}:{m % 60:02d}"
                    if k not in blocked: keys.append(k)
                    m += step
            d += timedelta(days=1)
    return sorted(set(keys))


def slot_start(c, k):
    return datetime.fromisoformat(k).replace(tzinfo=tzinfo(c))


def hlabel(m):
    h = (m // 60) % 24; mm = m % 60
    return f"{(h % 12) or 12}{':%02d' % mm if mm else ''}", ("AM" if h < 12 else "PM")


def slot_label(c, k):
    m0 = hm(k[11:]); a, pa = hlabel(m0); b, pb = hlabel(m0 + int(c["slot_minutes"]))
    return f"{a}–{b} {pb}" if pa == pb else f"{a} {pa}–{b} {pb}"


def day_label(d):
    return datetime.fromisoformat(d).strftime("%a, %b %-d")


def long_label(c, k):
    return f"{datetime.fromisoformat(k[:10]).strftime('%A, %B %-d, %Y')}, {slot_label(c, k)} (Pacific Time)"


HOLD_MIN = 120          # an unverified request holds its slot this long


def slot_counts():
    """live requests per slot (unverified holds that expired don't count)"""
    now, n = time.time(), {}
    for sk, d in query("SLOT"):
        if d.get("hold_until") and d["hold_until"] <= now: continue
        k = sk.split("#")[0]; n[k] = n.get(k, 0) + 1
    return n


def taken(c=None):
    c = c or config(); cap = int(c.get("max_per_slot", 0) or 0)
    return {k for k, v in slot_counts().items() if cap and v >= cap}


def bookable(c, k, now=None):
    now = now or datetime.now(timezone.utc)
    return slot_start(c, k) - now >= timedelta(hours=float(c["min_lead_hours"]))


def availability(c):
    t, days = taken(c), {}
    for k in all_slots(c):
        if not bookable(c, k): continue
        days.setdefault(k[:10], []).append({"t": k[11:], "key": k, "label": slot_label(c, k), "free": k not in t})
    return {"open": bool(c["open"]), "tz": c["tz"], "area": c["area"], "cities": METRO, "marketing_text": MARKETING_TEXT,
            "days": [{"date": d, "label": day_label(d), "slots": s} for d, s in sorted(days.items())]}


def expire_at(c, k):
    return (slot_start(c, k) + timedelta(days=RETAIN_DAYS)).timestamp()


# ------------------------------------------------------------------ validation
NAME = re.compile(r"^[A-Za-zÀ-ÖØ-öø-ÿ' .\-]{2,80}$")
EMAIL = re.compile(r"^[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{1,190}\.[A-Za-z]{2,24}$")
PHONE = re.compile(r"^(?=(?:\D*\d){10,15}\D*$)[0-9+()\-. ]{10,20}$")


class Bad(Exception):
    pass


def clean(s, n):
    return re.sub(r"[\x00-\x1f\x7f<>]", "", str(s or "")).strip()[:n]


def validate(c, b):
    if clean(b.get("company"), 50): raise Bad("spam")                       # honeypot
    if not isinstance(b.get("elapsed"), (int, float)) or b["elapsed"] < 3000: raise Bad("spam")
    if not check_challenge(b.get("captcha"), b.get("captcha_token")): raise Bad("captcha")
    parents = [clean(x, 80) for x in (b.get("parents") or []) if clean(x, 80)]
    if not 1 <= len(parents) <= 2 or not all(NAME.match(x) for x in parents): raise Bad("Please enter the parent or guardian's name.")
    email, phone = clean(b.get("email"), 120).lower(), clean(b.get("phone"), 20)
    if not EMAIL.match(email): raise Bad("Please enter a valid email address.")
    if phone and not PHONE.match(phone): raise Bad("Please check the mobile number, or leave it empty.")
    kids = b.get("kids") or []
    if not isinstance(kids, list) or len(kids) > int(c["max_young"]): raise Bad("Please check the children's details.")
    clean_kids = []
    for k in kids:
        if not isinstance(k, dict): raise Bad("Please check the children's details.")
        kn = clean(k.get("name"), 40)
        if not NAME.match(kn): raise Bad("Please enter each child's first name.")
        try: ka = int(k.get("age"))
        except Exception: raise Bad("Please enter each child's age.")
        if not 11 <= ka <= 18: raise Bad("Children need to be 11 to 18. Adults can come on their own.")
        clean_kids.append({"name": kn.split()[0], "age": ka})
    ages = [k["age"] for k in clean_kids]
    if ages and b.get("guardian") is not True: raise Bad("Please confirm a parent or guardian will attend.")
    if b.get("consent") is not True: raise Bad("Please agree to the privacy note.")
    notes = re.sub(r"[\x00-\x09\x0b-\x1f\x7f<>]", "", str(b.get("notes") or "")).strip()[:500]
    city = clean(b.get("city"), 40)
    if city not in METRO: raise Bad("This free session is for people who live in Metro Vancouver.")
    slot, alt = clean(b.get("slot"), 16), clean(b.get("alt"), 16)
    if slot not in set(all_slots(c)) or not bookable(c, slot): raise Bad("That time isn't available. Please pick another.")
    if alt and alt != "any" and (alt not in set(all_slots(c)) or alt == slot): alt = ""
    alt = "Any time" if alt == "any" else (long_label(c, alt) if alt else "")
    return dict(name=parents[0], parents=parents, kids=clean_kids, email=email, phone=phone, city=city,
                adults=len(parents), ages=ages, slot=slot, alt=alt,
                marketing=b.get("marketing") is True, source=clean(b.get("source"), 30), notes=notes)


def limit(pk, sk, cap, ttl_s):
    try:
        ddb.update_item(TableName=TABLE, Key={"pk": {"S": pk}, "sk": {"S": sk}},
                        UpdateExpression="ADD n :one SET #t = if_not_exists(#t, :ttl)",
                        ConditionExpression="attribute_not_exists(n) OR n < :cap",
                        ExpressionAttributeNames={"#t": "ttl"},
                        ExpressionAttributeValues={":one": {"N": "1"}, ":cap": {"N": str(cap)}, ":ttl": {"N": str(int(time.time() + ttl_s))}})
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException": return False
        raise


def h(s):
    return hashlib.sha256(("cortexa-discovery:" + s).encode()).hexdigest()[:24]


# ------------------------------------------------------------------ email
def send(c, to, subject, text):
    if not to: return
    kw = dict(FromEmailAddress=c["from_email"], Destination={"ToAddresses": [to]},
              Content={"Simple": {"Subject": {"Data": subject}, "Body": {"Text": {"Data": text}}}})
    if c.get("reply_to"): kw["ReplyToAddresses"] = [c["reply_to"]]
    ses.send_email(**kw)


PLAYLIST = "https://www.youtube.com/playlist?list=PLCfG9hQeJJHA"
FOOT = ("\n\nWant a head start? Watch our free beginner playlist, Start Here: AI for Everyone:\n" + PLAYLIST +
        "\n\nThe Discovery Hour is free: no cost, no commitment. It's a relaxed, friendly introduction to AI and "
        "AI filmmaking, not a class or a paid course.\n\nCortexa · https://cortexa.media\n"
        "We use your details only to arrange this session and delete them 90 days after it. "
        "Privacy: https://cortexa.media/privacy.html")


def people(bk):
    s = ", ".join(bk.get("parents") or [bk["name"]])
    if bk.get("kids"): s += " with " + ", ".join(f"{k['name']} ({k['age']})" for k in bk["kids"])
    return s


def ack_text(c, bk):
    return (f"Hi {bk['name'].split()[0]},\n\nThank you for requesting a free AI Discovery Hour with Cortexa.\n\n"
            f"We have received your appointment request. Nothing is confirmed automatically: we will email you "
            f"to check your availability and confirm the time.\n\n  Requested time: {long_label(c, bk['slot'])}\n  Who: {people(bk)}\n"
            f"  Where: {c['area']}\n  Map: {c.get('maps_url', '')}\n  Request ID: {bk['id']}\n"
            + ("  Workshop emails: yes, you asked to hear about future workshops. Unsubscribe any time: "
               + unsub_link(bk["email"]) + "\n" if bk["marketing"] else "")
            + (f"  Second choice: {bk['alt']}\n" if bk["alt"] else "")
            + (f"  Your note: {bk['notes']}\n" if bk.get("notes") else "") +
            "\nYour session is only booked once you receive our confirmation email."
            + ("\n\nAnyone 18 or under attends with their parent or guardian for the whole hour." if bk["ages"] else "")
            + FOOT)


def challenge():
    """simple human check: a small sum, answer signed with our secret (nothing stored, no cookies, no third party)"""
    a, b = secrets.randbelow(8) + 2, secrets.randbelow(8) + 2
    exp = int(time.time()) + 1800
    sig = hmac.new(SECRET.encode(), f"cap|{a + b}|{exp}".encode(), hashlib.sha256).hexdigest()[:24]
    return {"q": f"What is {a} + {b}?", "token": f"{exp}.{sig}"}


def check_challenge(answer, token):
    try:
        exp, sig = str(token).split("."); exp = int(exp); ans = int(str(answer).strip())
    except Exception:
        return False
    good = hmac.new(SECRET.encode(), f"cap|{ans}|{exp}".encode(), hashlib.sha256).hexdigest()[:24]
    return exp > time.time() and hmac.compare_digest(good, sig)


def unsub_token(email):
    return hmac.new(SECRET.encode(), email.encode(), hashlib.sha256).hexdigest()[:32]


def unsub_link(email):
    from urllib.parse import quote
    return f"https://cortexa.media/unsubscribe.html?e={quote(email)}&t={unsub_token(email)}"


def unsubscribe(email, token):
    email = clean(email, 120).lower()
    if not SECRET or not hmac.compare_digest(unsub_token(email), clean(token, 64)): raise Bad("This unsubscribe link is not valid.")
    ddb.delete_item(TableName=TABLE, Key={"pk": {"S": "MARKETING"}, "sk": {"S": h(email)}})
    print("unsubscribed")
    return {"ok": True}


# ------------------------------------------------------------------ handlers
def book(c, body, ip):
    if not c["open"]: raise Bad("Bookings are closed right now.")
    bk = validate(c, body)
    if not limit("RATE", f"{h(ip)}#{int(time.time() // 3600)}", 6, 7200): raise Bad("Too many tries. Please wait a while and try again.")
    if not limit("EMAIL", h(bk["email"]), 3, RETAIN_DAYS * 86400): raise Bad("This email already has bookings. We'll be in touch.")
    bk.update(id="CX-" + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6)),
              status="unverified", created=datetime.now(timezone.utc).isoformat(timespec="seconds"), history=[])
    ttl, now = expire_at(c, bk["slot"]), time.time()
    verify_on = bool(c.get("verify_email", False))
    hold = HOLD_MIN * 60 if verify_on else 0
    if bk["slot"] in taken(c): raise Bad("Sorry, that time is now full. Please pick another.")
    ddb.transact_write_items(TransactItems=[
        {"Put": {"TableName": TABLE, "Item": put_doc("SLOT", f"{bk['slot']}#{bk['id']}", {"id": bk["id"], **({"hold_until": now + hold} if hold else {})}, ttl)}},
        {"Put": {"TableName": TABLE, "Item": put_doc("BOOKING", bk["id"], bk, ttl), "ConditionExpression": "attribute_not_exists(pk)"}},
    ])
    try:
        if verify_on:
            send(c, bk["email"], "Please verify your email for your Discovery Hour request", verify_text(c, bk))
        else:
            activate(c, bk)
            send(c, bk["email"], "Appointment request received: we will email you to confirm the time", ack_text(c, bk))
        mailed = True
    except ClientError as e:
        print("ses error", e.response["Error"]["Code"])         # no personal data in logs
        mailed = False
    print("booked", bk["id"], bk["slot"])
    return {"ok": True, "id": bk["id"], "when": long_label(c, bk["slot"]), "mailed": mailed, "verify": verify_on, "hold_minutes": HOLD_MIN}


def verify_token(bid):
    return hmac.new(SECRET.encode(), f"verify|{bid}".encode(), hashlib.sha256).hexdigest()[:32]


def verify_text(c, bk):
    link = f"https://cortexa.media/verify.html?id={bk['id']}&t={verify_token(bk['id'])}"
    return (f"Hi {bk['name'].split()[0]},\n\nThank you for requesting a free AI Discovery Hour with Cortexa. "
            f"We have received your request and will confirm it by email shortly.\n\n"
            f"First, please verify your email address by opening this link within {HOLD_MIN // 60} hours:\n{link}\n\n"
            f"  When: {long_label(c, bk['slot'])}\n  Who: {people(bk)}\n"
            f"  Where: {c['area']}\n  Map: {c.get('maps_url', '')}\n  Request ID: {bk['id']}\n"
            + (f"  Second choice: {bk['alt']}\n" if bk["alt"] else "") +
            f"\nWe hold your time for {HOLD_MIN // 60} hours while you verify.\n\nDidn't request this? Just ignore this email and the request is cancelled."
            + FOOT)


def verify(c, bid, token):
    bid = clean(bid, 12).upper()
    if not SECRET or not hmac.compare_digest(verify_token(bid), clean(token, 64)): raise Bad("This link is not valid.")
    bk = get_item("BOOKING", bid)
    if not bk: raise Bad("We couldn't find this request. It may have expired. Please book again.")
    if bk["status"] != "unverified":
        return {"ok": True, "already": True, "when": long_label(c, bk["slot"]), "id": bid}
    ddb.put_item(TableName=TABLE, Item=put_doc("SLOT", f"{bk['slot']}#{bid}", {"id": bid}, expire_at(c, bk["slot"])))   # hold -> live
    bk["verified"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    activate(c, bk)
    return {"ok": True, "when": long_label(c, bk["slot"]), "id": bid}


def activate(c, bk):
    """request becomes live: status pending, consent record (if ticked), notice to the organiser"""
    bid = bk["id"]; bk["status"] = "pending"
    items = [{"Put": {"TableName": TABLE, "Item": put_doc("BOOKING", bid, bk, expire_at(c, bk["slot"])) }}]
    if bk.get("marketing"):     # double opt-in: dated, worded consent record (CASL); no TTL, deleted on unsubscribe
        items.append({"Put": {"TableName": TABLE, "Item": put_doc("MARKETING", h(bk["email"]), {
            "email": bk["email"], "name": bk["name"], "city": bk["city"], "consented_at": bk["created"], "verified_at": bk.get("verified", ""),
            "consent_text": MARKETING_TEXT, "source": "cortexa.media/register", "booking": bid})}})
    ddb.transact_write_items(TransactItems=items)
    try:
        send(c, c["notify"], f"New Discovery Hour request {bid}: {bk['slot']}",
             f"{bid}  {long_label(c, bk['slot'])}  ({'email verified' if bk.get('verified') else 'email not verified'})\n{' & '.join(bk['parents'])} · {people(bk)}\n"
             f"Mobile: {bk['phone'] or '-'} · {bk['city']}\nSecond choice: {bk['alt'] or '-'}\n"
             f"Workshop emails: {'yes' if bk.get('marketing') else 'no'}\n"
             f"Notes: {bk.get('notes') or '-'}\n"
             f"Requests for this time so far: {slot_counts().get(bk['slot'], 0)}\n\n"
             f"Approve:  python register/admin.py approve {bid} --location \"...\"")
    except ClientError as e:
        print("ses error", e.response["Error"]["Code"])
    print("active", bid)


def resp(code, obj):
    return {"statusCode": code, "headers": {"content-type": "application/json", "cache-control": "no-store"}, "body": json.dumps(obj)}


def handler(event, _ctx):
    http = event.get("requestContext", {}).get("http", {})
    method, path = http.get("method", "GET"), event.get("rawPath", "/")
    try:
        c = config()
        if method == "GET" and path.endswith("/availability"):
            src = re.sub(r"[^a-z0-9-]", "", str((event.get("queryStringParameters") or {}).get("from", "")).lower())[:20] or "direct"
            if not (event.get("queryStringParameters") or {}).get("reload"):
                print("view", src)                      # page-view counter: source only, no IP, no cookie
            return resp(200, {**availability(c), "captcha": challenge()})
        if method == "POST" and path.endswith("/book"):
            raw = event.get("body") or ""
            if event.get("isBase64Encoded"):
                import base64; raw = base64.b64decode(raw).decode()
            if len(raw) > 4000: raise Bad("Request too large.")
            try: body = json.loads(raw)
            except Exception: raise Bad("Bad request.")
            return resp(200, book(c, body, http.get("sourceIp", "?")))
        if method == "POST" and path.endswith("/verify"):
            try: body = json.loads(event.get("body") or "{}")
            except Exception: raise Bad("Bad request.")
            return resp(200, verify(c, body.get("id", ""), body.get("t", "")))
        if method == "POST" and path.endswith("/unsubscribe"):
            try: body = json.loads(event.get("body") or "{}")
            except Exception: raise Bad("Bad request.")
            return resp(200, unsubscribe(body.get("e", ""), body.get("t", "")))
        return resp(404, {"error": "Not found"})
    except Bad as e:
        if str(e) == "captcha": return resp(400, {"error": "The answer to the quick sum isn't right. Please try the new one.", "captcha": challenge()})
        if str(e) == "spam": return resp(200, {"ok": True, "id": "CX-000000", "when": "", "mailed": True})   # silent for bots
        return resp(400, {"error": str(e)})
    except Exception as e:  # noqa: BLE001
        print("error", type(e).__name__)
        return resp(500, {"error": "Something went wrong. Please try again in a minute."})
