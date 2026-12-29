/* Smooth page transitions between Chatify pages. Decoration only: if anything here fails,
   links keep working as plain links. */
(function () {
  // A link to a page this deployment disables is a dead end on every screen, not just
  // the error page that started this (19 Dec review, item 17). The hosted demo runs
  // locked, where /settings.html answers 404, so the Configuration entry and the model
  // badge are removed once the route says it is not there. Unlocked installs are
  // untouched: a 200 or a redirect keeps both.
  try {
    if (window.fetch) fetch("/settings.html", { method: "GET", redirect: "manual", cache: "no-store" }).then(function (r) {
      if (!r.status || r.status < 400) return;
      document.querySelectorAll('a[href="/settings.html"], a[href^="/settings.html#"]').forEach(function (a) { a.remove(); });
      var pre = document.querySelector('link[rel="prefetch"][href="/settings.html"]');
      if (pre) pre.remove();
    }).catch(function () {});
  } catch (_) {}
  try {
    var motionMedia = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)");
    var root = document.documentElement;
    if (root.classList.contains("nav-in")) setTimeout(function () { root.classList.remove("nav-in"); }, 450);
    window.addEventListener("pageshow", function (e) {
      if (e.persisted) { root.classList.remove("nav-out"); root.classList.remove("nav-in"); }
    });
    document.addEventListener("click", function (e) {
      try {
        if ((motionMedia && motionMedia.matches) || /^(none|calm)$/.test(root.dataset.motion || "")) return;
        if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
        var a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
        if (!a || a.target || a.hasAttribute("download")) return;
        var href = a.getAttribute("href") || "";
        if (!href || href.charAt(0) === "#") return;
        var url = new URL(href, location.href);
        if (url.protocol !== "http:" && url.protocol !== "https:") return;
        if (url.origin !== location.origin) return;
        if (url.pathname === location.pathname && url.search === location.search) return;
        e.preventDefault();
        try { sessionStorage.setItem("cc_nav", "1"); } catch (e2) { }
        root.classList.add("nav-out");
        setTimeout(function () { if (window.CCLoading) window.CCLoading.leave(a); location.href = url.href; }, 150);
      } catch (e2) { /* fall through to a normal navigation */ }
    });
  } catch (e) { /* decoration only */ }
})();
