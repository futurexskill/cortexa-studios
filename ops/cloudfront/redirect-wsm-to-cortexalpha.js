// CloudFront Function (viewer-request) on distribution E136RWMV6JPH92 (cortexalpha.ai + wallstreetmindset.com).
// 2027-01-01 (user): Wall Street Mindset is closed and these domains no longer redirect to cortexa.media.
// Every request gets a 404 page saying the site is closed (user), so the old market site behind this distribution does not come back.
// Previous redirect version: git history of this file.
function handler(event) {
    return {
        statusCode: 404,
        statusDescription: 'Not Found',
        headers: { 'content-type': { value: 'text/html; charset=utf-8' }, 'cache-control': { value: 'max-age=3600' }, 'x-robots-tag': { value: 'noindex' } },
        body: '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Site closed</title></head><body style="font-family:system-ui,sans-serif;background:#07080b;color:#b4b3ba;display:grid;place-items:center;min-height:90vh;text-align:center"><div><h1 style="color:#f3f1ec;font-size:28px">This site is closed.</h1><p>Thank you for visiting.</p></div></body></html>'
    };
}
