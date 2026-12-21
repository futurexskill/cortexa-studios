// CloudFront Function (viewer-request) on distribution E136RWMV6JPH92 (cortexalpha.ai + wallstreetmindset.com).
// Since 2026-12-21 the finance site lives on cortexa.media (user: "cortexalpha.ai pages should redirect to corresponding
// pages in cortexa.media and home page redirects to market page"; extra pages -> market page).
// Pages get a 301 to the matching cortexa.media page (query kept). Market-data paths (/etfs/*, /stocks/*, /market-brief/*)
// and static assets (css, js, json, icons) are served as before, so nothing that reads the data breaks.
var DEST = 'https://cortexa.media';
var MAP = {
    '/': '/markets.html', '/index.html': '/markets.html',
    '/etf-returns.html': '/markets/etf-returns.html', '/etf.html': '/markets/etf.html',
    '/stocks.html': '/markets/stocks.html', '/stock.html': '/markets/stock.html',
    '/popular-stocks.html': '/markets/popular-stocks.html', '/terms-of-use.html': '/markets/terms-of-use.html',
    '/privacy.html': '/privacy.html', '/sitemap.xml': '/sitemap.xml', '/robots.txt': '/robots.txt'
};

function qs(q) {
    var parts = [];
    for (var key in q) {
        var v = q[key];
        var values = v.multiValue ? v.multiValue.map(function (m) { return m.value; }) : [v.value];
        values.forEach(function (x) { parts.push(encodeURIComponent(key) + (x === '' ? '' : '=' + encodeURIComponent(x))); });
    }
    return parts.length ? '?' + parts.join('&') : '';
}

function handler(event) {
    var req = event.request;
    var uri = req.uri;
    if (/^\/(etfs|stocks|market-brief)\//.test(uri)) { return req; }        // market data
    var target = MAP[uri] || MAP[uri.replace(/\/$/, '') + '.html'];          // /etf-returns = /etf-returns.html
    if (!target) {
        var last = uri.split('/').pop();
        var isPage = uri.slice(-1) === '/' || /\.html?$/i.test(last) || last.indexOf('.') < 0;
        if (!isPage) { return req; }                                           // css, js, json, icons ...
        target = '/markets.html';                                              // every other page
    }
    return {
        statusCode: 301,
        statusDescription: 'Moved Permanently',
        headers: { location: { value: DEST + target + qs(req.querystring) }, 'cache-control': { value: 'max-age=3600' } }
    };
}
