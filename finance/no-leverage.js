/* Cortexa Finance: brand text in the shared data feeds reads "Cortexa"; leveraged, inverse and volatility ETFs are not shown on cortexa.media (user 2026-12-21).
   Loaded first on every /finance/ page: removes those funds from the ETF data before any page script sees it. */
(function(){
  var LEVCAT = {leveraged:1, inverse:1, volatility:1};
  var NAME = new RegExp("\\b(ultra|ultrapro|ultrashort|leverage[ds]?|inverse|bear|daily target|vix|microsectors|direxion daily|tradr|stkd)\\b"
    + "|[-+]?\\d(\\.\\d+)?\\s?[x\u00d7](?=[\\s)]|$)|(^|\\s)-\\d(\\.\\d+)?\\S?\\s"
    + "|(?<!long[/-])\\bshort\\s(?!(-|\\s)?term|duration|maturity|dated|treasury|bond|municipal|muni|income|vol)|\\b\\d{3}% [^&]+(&|and) \\d{3}%", "i");
  var bad = function(e){ return !!e && (!!e.leverage || e.direction === "bear" || !!LEVCAT[e.category] || NAME.test(e.name || "")); };
  var keep = function(a){ return (a || []).filter(function(e){ return !bad(e); }); };
  var f = window.fetch;
  window.fetch = function(u){
    var url = String((u && u.url) || u), p = f.apply(this, arguments);
    if (!/\/(market-brief|etfs|stocks)\/[^?]*\.json/.test(url)) return p;
    var etf = /\/etfs\/etfReturns(LongTail)?(\.dashboard)?\.json/.test(url);
    return p.then(function(r){
      if (!r.ok) return r;
      return r.clone().text().then(function(txt){
        txt = txt.replace(/Cortex Alpha/g, "Cortexa");          // feed text written by the shared data jobs
        if (etf) {
          var d = JSON.parse(txt);
          if (d && d.categories) for (var k in d.categories) { if (LEVCAT[k]) delete d.categories[k]; else d.categories[k] = keep(d.categories[k]); }
          if (d && Array.isArray(d.etfs)) d.etfs = keep(d.etfs);
          txt = JSON.stringify(d);
        }
        return new Response(txt, {status: r.status, headers: {"Content-Type": "application/json"}});
      }).catch(function(){ return r; });
    });
  };
  var s = document.createElement("style");
  s.textContent = "#leveragedEtfHolder{display:none!important}";
  document.head.appendChild(s);
})();
