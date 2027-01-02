// CloudFront Function (viewer-request) on distribution E3DH9XXDF3ABWC (Cortexa site).
// cortexa.media is the main domain since 2026-12-16. Requests for thecortexa.com, www.thecortexa.com
// or www.cortexa.media get a permanent redirect to the same path + query on cortexa.media.
// 2027-01-01: market content removed and AI content removed (user: movies only); old /markets*, /finance*, /ai*, /register, /verify and market-data paths go to the home page.
var CANONICAL = 'cortexa.media';
var REDIRECT_HOSTS = { 'thecortexa.com': true, 'www.thecortexa.com': true, 'www.cortexa.media': true };

function handler(event) {
    var req = event.request;
    var host = (req.headers.host && req.headers.host.value || '').toLowerCase();
    var uri = /^\/(markets|finance|ai|register|verify)(\.html|\/|$)|^\/(etfs|stocks|market-brief)\//.test(req.uri) ? '/' : req.uri;
    if (!REDIRECT_HOSTS[host] && uri === req.uri) {
        return req;
    }
    var parts = [];
    for (var key in req.querystring) {
        var q = req.querystring[key];
        var values = q.multiValue ? q.multiValue.map(function (m) { return m.value; }) : [q.value];
        values.forEach(function (v) {
            parts.push(encodeURIComponent(key) + (v === '' ? '' : '=' + encodeURIComponent(v)));
        });
    }
    var qs = parts.length ? '?' + parts.join('&') : '';
    return {
        statusCode: 301,
        statusDescription: 'Moved Permanently',
        headers: {
            location: { value: 'https://' + CANONICAL + uri + qs },
            'cache-control': { value: 'max-age=3600' }
        }
    };
}
