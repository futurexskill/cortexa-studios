"""One-time (run only after the CEO OKs the Finance launch): serve the market-data JSON on cortexa.media.
Adds the cortexalpha-market-data bucket as a second origin of the cortexa.media distribution with routes
/market-brief/*, /etfs/*, /stocks/* (same cache policy as cortexalpha.ai), and lets that distribution read the
three prefixes in the bucket policy (the existing cortexalpha.ai grants stay). Idempotent. Run: python3 ops/finance_data_route.py [--apply]"""
import json, sys, subprocess, copy
DIST, OLD, BUCKET, ACCT = "E3DH9XXDF3ABWC", "E136RWMV6JPH92", "cortexalpha-market-data", "295470186437"
APPLY = "--apply" in sys.argv
aws = lambda *a: json.loads(subprocess.check_output(["aws", *a, "--output", "json"]) or b"null")

# 1) bucket policy: allow both distributions on the three prefixes
pol = json.loads(aws("s3api", "get-bucket-policy", "--bucket", BUCKET)["Policy"])
for st in pol["Statement"]:
    arns = st.get("Condition", {}).get("StringEquals", {}).get("AWS:SourceArn")
    if arns is None: continue
    arns = arns if isinstance(arns, list) else [arns]
    want = f"arn:aws:cloudfront::{ACCT}:distribution/{DIST}"
    if want not in arns: arns.append(want)
    st["Condition"]["StringEquals"]["AWS:SourceArn"] = arns
print("bucket policy ->", json.dumps(pol)[:300], "...")

# 2) distribution: origin + behaviours copied from the cortexalpha.ai distribution
old = aws("cloudfront", "get-distribution-config", "--id", OLD)["DistributionConfig"]
cur = aws("cloudfront", "get-distribution-config", "--id", DIST); etag, cfg = cur["ETag"], cur["DistributionConfig"]
src_origin = next(o for o in old["Origins"]["Items"] if o["Id"] == "market-data-origin")
if not any(o["Id"] == "market-data-origin" for o in cfg["Origins"]["Items"]):
    o = copy.deepcopy(src_origin); o["OriginAccessControlId"] = next(x["OriginAccessControlId"] for x in cfg["Origins"]["Items"])
    cfg["Origins"]["Items"].append(o); cfg["Origins"]["Quantity"] += 1
cb = cfg.setdefault("CacheBehaviors", {"Quantity": 0, "Items": []}); cb.setdefault("Items", [])
have = {b["PathPattern"] for b in cb["Items"]}
for b in old["CacheBehaviors"]["Items"]:
    if b["PathPattern"] in ("/market-brief/*", "/etfs/*", "/stocks/*") and b["PathPattern"] not in have:
        nb = copy.deepcopy(b); nb["FunctionAssociations"] = {"Quantity": 0}
        cb["Items"].append(nb)
cb["Quantity"] = len(cb["Items"])
print("behaviours ->", [b["PathPattern"] for b in cb["Items"]])
if not APPLY: sys.exit("dry run; pass --apply to change AWS")
subprocess.check_call(["aws", "s3api", "put-bucket-policy", "--bucket", BUCKET, "--policy", json.dumps(pol)])
open("/tmp/cx-dist.json", "w").write(json.dumps(cfg))
subprocess.check_call(["aws", "cloudfront", "update-distribution", "--id", DIST, "--if-match", etag, "--distribution-config", "file:///tmp/cx-dist.json", "--query", "Distribution.Status"])
