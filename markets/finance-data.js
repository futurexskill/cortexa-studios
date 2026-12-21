/* Cortexa Finance data shim, loaded first on every finance page.
   1) Brand text written by the shared data jobs ("Cortex Alpha") reads "Cortexa".
   2) Every ETF stays in the data, leveraged included; leveraged funds are just never highlighted in a card
      (user 2026-12-21), so the "Leveraged ETFs tracking <stock>" card on stock pages is hidden. */
(function(){
  var f = window.fetch;
  window.fetch = function(u){
    var url = String((u && u.url) || u), p = f.apply(this, arguments);
    if (!/\/(market-brief|etfs|stocks)\/[^?]*\.json/.test(url)) return p;
    return p.then(function(r){
      if (!r.ok) return r;
      return r.clone().text().then(function(txt){
        return new Response(txt.replace(/Cortex Alpha/g, "Cortexa"), {status: r.status, headers: {"Content-Type": "application/json"}});
      }).catch(function(){ return r; });
    });
  };
  var s = document.createElement("style");
  s.textContent = "#leveragedEtfHolder{display:none!important}";
  document.head.appendChild(s);
})();
