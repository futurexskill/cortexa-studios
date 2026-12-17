"""Forward mail sent to any @cortexa.media address to the owner's inbox (SES receiving -> S3 -> this Lambda -> SES send).

The message is re-sent From "<Sender name> via Cortexa <hello@cortexa.media>" (our verified domain, so it passes
SPF/DKIM/DMARC) with Reply-To set to the original sender, so pressing Reply in Gmail answers the parent directly.
Spam or virus verdicts that FAIL are dropped. FORWARD_TO is an environment variable (never in the repo).
No message content is logged."""
import email
import email.policy
import os
from email.utils import formataddr, parseaddr

import boto3

BUCKET = os.environ["BUCKET"]
FORWARD_TO = os.environ["FORWARD_TO"]
FROM = os.environ.get("FROM_ADDR", "hello@cortexa.media")
s3 = boto3.client("s3")
ses = boto3.client("sesv2")
DROP = {"DKIM-Signature", "Return-Path", "Sender", "Message-ID", "Reply-To", "From", "To", "Cc", "Bcc",
        "X-SES-RECEIPT", "X-SES-DKIM-SIGNATURE", "Received-SPF", "Authentication-Results", "ARC-Seal",
        "ARC-Message-Signature", "ARC-Authentication-Results"}


def handler(event, _ctx):
    rec = event["Records"][0]["ses"]
    r, mail = rec["receipt"], rec["mail"]
    if any(r.get(k, {}).get("status") == "FAIL" for k in ("spamVerdict", "virusVerdict")):
        print("dropped: spam/virus verdict")
        return {"disposition": "STOP_RULE"}
    raw = s3.get_object(Bucket=BUCKET, Key=f"inbound/{mail['messageId']}")["Body"].read()
    msg = email.message_from_bytes(raw, policy=email.policy.SMTP)
    name, addr = parseaddr(msg.get("From", ""))
    to_orig = msg.get("To", "")
    for h in list(msg.keys()):
        if h in DROP or h.upper() in {d.upper() for d in DROP}:
            del msg[h]
    msg["From"] = formataddr((f"{name or addr} via Cortexa", FROM))
    msg["Reply-To"] = formataddr((name, addr)) if addr else FROM
    msg["To"] = FORWARD_TO
    msg["X-Original-To"] = to_orig[:200]
    ses.send_email(FromEmailAddress=FROM, Destination={"ToAddresses": [FORWARD_TO]},
                   Content={"Raw": {"Data": msg.as_bytes()}})
    print("forwarded", mail["messageId"])
    return {"disposition": "CONTINUE"}
