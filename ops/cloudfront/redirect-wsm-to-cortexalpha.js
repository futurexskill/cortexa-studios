// CloudFront Function (viewer-request) on distribution E136RWMV6JPH92 (cortexalpha.ai + wallstreetmindset.com).
// 2027-01-01 (user): Wall Street Mindset is closed and these domains no longer redirect to cortexa.media.
// Every request gets a plain 404 (user), so the old market site behind this distribution does not come back.
// Previous redirect version: git history of this file.
function handler(event) {
    return {
        statusCode: 404,
        statusDescription: 'Not Found',
        headers: { 'content-type': { value: 'text/html; charset=utf-8' }, 'cache-control': { value: 'max-age=3600' }, 'x-robots-tag': { value: 'noindex' } },
        body: '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>404 Not Found</title></head><body><h1>404 Not Found</h1></body></html>'
    };
}
