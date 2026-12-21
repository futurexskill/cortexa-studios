/* Cortexa Finance header (ported from the retired Cortex Alpha site) + mobile tab bar: ONE header for every page (styles in /cortex-header.css).
   Brand always links home; the current section is highlighted; on phones the header shows the brand and
   a menu button (all sections), plus the bottom tab bar. Pages' old headers are hidden by the stylesheet. */
(function(){
  var LINKS = [
    ["/finance.html", "Market Read"],
    ["/finance/etf-returns.html", "ETF Returns", ["/finance/etf.html"]],
    ["/finance/stocks.html", "Stock Screener", ["/finance/stock.html"]],
    ["/finance/popular-stocks.html", "Popular Stocks"],
    ["/", "Cortexa"]
  ];
  var TABS = [["/","Cortexa","home"],["/finance.html","Market","dash"],
              ["/finance/etf-returns.html","ETFs","etf",["/finance/etf.html"]],["/finance/stocks.html","Stocks","stk",["/finance/stock.html"]],
              ["/finance/popular-stocks.html","Popular","ins"]];
  var ICON = {
    home:'<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/>',
    dash:'<rect x="3" y="3" width="7" height="9" rx="2"/><rect x="14" y="3" width="7" height="5" rx="2"/><rect x="14" y="12" width="7" height="9" rx="2"/><rect x="3" y="16" width="7" height="5" rx="2"/>',
    ins:'<path d="M12 3v3M5 6l2 2M19 6l-2 2"/><path d="M8 14a4 4 0 1 1 8 0c0 2-2 3-2 5h-4c0-2-2-3-2-5Z"/>',
    etf:'<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    stk:'<path d="M4 20V10M10 20V4M16 20v-8M22 20H2"/>'
  };
  var p = location.pathname === "/index.html" ? "/" : location.pathname;
  var on = function(main, also){ return p === main || (also || []).indexOf(p) >= 0; };
  var svg = function(k){ return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">' + ICON[k] + '</svg>'; };

  var h = document.createElement("header");
  h.className = "cx-header";
  h.innerHTML =
    '<div class="cx-bar">' +
      '<a class="cx-brand" href="/finance.html" aria-label="Cortexa Finance"><img src="/branding/cortexa-mark.webp" alt="" width="30" height="30" style="width:30px;height:30px">CORTEXA <span style="color:#e9b872;font-size:12px;letter-spacing:.12em">FINANCE</span></a>' +
      '<nav class="cx-links" aria-label="Main">' + LINKS.map(function(l){
        return '<a href="' + l[0] + '"' + (on(l[0], l[2]) ? ' class="on" aria-current="page"' : '') + '>' + l[1] + '</a>';
      }).join("") + '</nav>' +
      '<button class="cx-menu-btn" type="button" aria-label="Menu" aria-expanded="false" aria-controls="cx-menu"><span></span><span></span><span></span></button>' +
    '</div>' +
    '<nav class="cx-menu" id="cx-menu" aria-label="All sections" hidden>' +
      LINKS.map(function(l){ return '<a href="' + l[0] + '"' + (on(l[0], l[2]) ? ' class="on" aria-current="page"' : '') + '>' + l[1] + '</a>'; }).join("") +
    '</nav>';
  document.body.insertBefore(h, document.body.firstChild);
  document.body.classList.add("cx-has-header");

  var btn = h.querySelector(".cx-menu-btn"), menu = h.querySelector(".cx-menu");
  var setOpen = function(open){ menu.hidden = !open; btn.setAttribute("aria-expanded", open ? "true" : "false"); h.classList.toggle("open", open); };
  btn.addEventListener("click", function(){ setOpen(menu.hidden); });
  document.addEventListener("keydown", function(e){ if (e.key === "Escape") setOpen(false); });
  document.addEventListener("click", function(e){ if (!h.contains(e.target)) setOpen(false); });

  var t = document.createElement("nav");
  t.className = "cx-tabbar";
  t.setAttribute("aria-label", "Sections");
  t.innerHTML = TABS.map(function(x){
    return '<a href="' + x[0] + '"' + (on(x[0], x[3]) ? ' class="on" aria-current="page"' : '') + '>' + svg(x[2]) + x[1] + '</a>';
  }).join("");
  document.body.appendChild(t);
})();
