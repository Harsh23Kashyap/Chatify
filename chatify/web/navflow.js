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
  // The same rule for the builder (19 Dec review, item 17). The stopped-workspace page
  // offers "Rebuild from your saved draft"; where /build.html is not served that link is
  // the second dead end on the one page that exists to recover.
  try {
    if (window.fetch) fetch("/api/settings", { method: "GET", redirect: "manual", cache: "no-store" }).then(function (r) {
      if (!r.status || r.status < 400) return;
      window.CC_BUILD_LOCKED = true;
      var dropRebuild = function () {
        document.querySelectorAll('a[href="/build.html"], a[href^="/build.html#"]').forEach(function (a) {
          var p = a.closest && a.closest(".start-fail-rebuild");
          if (p) p.remove(); else a.remove();
        });
        // The wording promised a saved draft in a builder this deployment cannot open.
        var msg = document.querySelector(".start-fail-msg");
        if (msg && /saved draft|builder/.test(msg.textContent)) {
          msg.textContent = "It was stopped, restarted, or never started on this address. Nothing was lost.";
        }
      };
      dropRebuild();
      // The stopped-workspace page is built after this probe answers, so check again a
      // few times as it renders. Deliberate one-shot timers rather than a
      // MutationObserver: a document-wide observer fires on every render of every page
      // and cost the source-scope cases their focus timing in CI (30 Dec).
      [0, 120, 400, 900].forEach(function (ms) { setTimeout(dropRebuild, ms); });
      var pre = document.querySelector('link[rel="prefetch"][href="/build.html"]');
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
