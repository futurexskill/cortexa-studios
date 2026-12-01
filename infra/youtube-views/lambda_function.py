"""Refresh views.json for thecortexa.com.

Reads the live index.html from S3, finds every YouTube embed on it, asks the
YouTube Data API for their view counts, and writes views.json next to it.
Runs on an EventBridge schedule. Standard library + boto3 only.

Env vars:
  BUCKET           S3 bucket that serves the site
  YOUTUBE_API_KEY  YouTube Data API v3 key (videos.list costs 1 quota unit per call)
"""
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import boto3

s3 = boto3.client("s3")
EMBED_RE = re.compile(r"youtube(?:-nocookie)?\.com/embed/([A-Za-z0-9_-]{11})")


def lambda_handler(event, context):
    bucket = os.environ["BUCKET"]
    html = s3.get_object(Bucket=bucket, Key="index.html")["Body"].read().decode("utf-8")
    ids = sorted(set(EMBED_RE.findall(html)))
    if not ids:
        return {"videos": 0}

    query = urllib.parse.urlencode(
        {"part": "statistics", "id": ",".join(ids), "key": os.environ["YOUTUBE_API_KEY"]}
    )
    with urllib.request.urlopen(
        "https://www.googleapis.com/youtube/v3/videos?" + query, timeout=15
    ) as resp:
        data = json.load(resp)

    views = {
        item["id"]: int(item["statistics"]["viewCount"])
        for item in data.get("items", [])
        if "viewCount" in item.get("statistics", {})
    }
    body = {"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "views": views}
    s3.put_object(
        Bucket=bucket,
        Key="views.json",
        Body=json.dumps(body).encode("utf-8"),
        ContentType="application/json",
        CacheControl="public, max-age=600",
    )
    return {"videos": len(views)}
