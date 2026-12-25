/* Branded navigation + startup states. When a page transition waits on the network
   (the demo host can sleep), a branded veil covers the wait so it never reads as a
   blank screen. Decoration only: links keep working as plain links if anything fails. */
(() => {
  const root = document.documentElement;
  let veilTimer, veilSlowTimer, veilNote;

  // A card link's textContent concatenates its title, description and tags
  // with no spaces ("Opening Formula One ChatExplore Formula 1..."). Prefer an
  // explicit label; otherwise join the visible text pieces with spaces and
  // keep only the first piece (the name) so the veil stays short.
  const labelFor = a => {
    if (!a || typeof a === "string") return (a || "").trim();
    const explicit = a.getAttribute && (a.getAttribute("data-open-label") || a.getAttribute("aria-label"));
    if (explicit) return explicit.replace(/^Open\s+/i, "").trim();
    const pieces = [];
    const walk = n => {
      for (const c of n.childNodes || []) {
        if (c.nodeType === 3) { const t = c.textContent.trim(); if (t) pieces.push(t); }
        else if (c.nodeType === 1 && !c.classList.contains("g-tags") && !c.classList.contains("g-tag")) walk(c);
      }
    };
    walk(a);
    return (pieces[0] || (a.textContent || "").trim()).replace(/^Open\s+/i, "").replace(/\s*[\u2192\u2197]\s*$/, "").slice(0, 80);
  };

  const dismissBoot = () => {
    const b = document.getElementById("cc-boot");
    if (!b) return;
    b.classList.add("cc-boot-out");
    setTimeout(() => b.remove(), 280);
  };

  const dropVeil = () => {
    clearTimeout(veilTimer);
    clearTimeout(veilSlowTimer);
    root.classList.remove("cc-page-leaving");
    root.classList.remove("nav-out");
    const v = document.querySelector(".cc-veil");
    if (v) v.remove();
  };

  const ready = () => { dropVeil(); dismissBoot(); };

  const leave = target => {
    root.classList.add("cc-page-leaving");
    if (document.querySelector(".cc-veil")) return;
    const label = labelFor(target);
    let icon = "icons/chatify.svg";
    try { icon = new URL("icons/chatify.svg", location.href).href; } catch (e) { }
    const v = document.createElement("div");
    v.className = "cc-veil";
    v.setAttribute("role", "status");
    v.innerHTML = '<div class="cc-veil-card"><span class="cc-orbit" aria-hidden="true"><svg viewBox="0 0 88 88"><circle class="cc-orbit-track" cx="44" cy="44" r="38"/><circle class="cc-orbit-head" cx="44" cy="44" r="38"/></svg><img src="' + icon + '" alt=""></span><div class="cc-veil-name">Chatify</div><div class="cc-veil-text"></div></div>';
    veilNote = v.querySelector(".cc-veil-text");
    veilNote.textContent = "Opening " + (label || "page") + "\u2026";
    v.addEventListener("click", () => { dropVeil(); });
    root.appendChild(v);
    requestAnimationFrame(() => v.classList.add("cc-veil-show"));
    veilTimer = setTimeout(() => {
      if (veilNote && veilNote.isConnected) veilNote.textContent = "Waking up the server - the first visit can take up to a minute.";
    }, 7000);
    veilSlowTimer = setTimeout(() => {
      if (veilNote && veilNote.isConnected) veilNote.textContent = "Still loading. The server may be waking up; you can keep waiting, or reload the page to try again.";
    }, 25000);
  };

  // Busy state: spinner plus words, never words alone. Returns a restore fn.
  const busy = (btn, label) => {
    if (!btn) return () => {};
    const prev = [...btn.childNodes];
    const spin = document.createElement("span");
    spin.className = "cc-spin cc-spin-btn"; spin.setAttribute("aria-hidden", "true");
    spin.innerHTML = '<svg viewBox="0 0 88 88"><circle class="cc-spin-track" cx="44" cy="44" r="38"/><circle class="cc-spin-head" cx="44" cy="44" r="38"/></svg>';
    btn.replaceChildren(spin, document.createTextNode(label));
    btn.setAttribute("aria-busy", "true");
    return () => { btn.replaceChildren(...prev); btn.removeAttribute("aria-busy"); };
  };

  window.CCLoading = { ready, leave, labelFor, busy };

  window.addEventListener("pageshow", e => { if (e.persisted) dropVeil(); });

  document.addEventListener("click", e => {
    if (e.defaultPrevented || e.button !== 0) return;
    const a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || a.target || a.download) return;
    let u;
    try { u = new URL(a.getAttribute("href"), location.href); } catch (e2) { return; }
    if (u.origin !== location.origin) return;
    if (u.pathname === location.pathname && u.search === location.search) return;
    leave(a);
  });

  if (document.body.classList.contains("chatify-settings-shell")) {
    // Configuration builds its final navigation and panels after its initial reads.
    // Do not expose that intermediate layout underneath the startup veil.
    let fallback;
    const settingsReady = () => { clearTimeout(fallback); requestAnimationFrame(() => requestAnimationFrame(ready)); };
    if (window.CCSettingsBootReady) settingsReady();
    else {
      document.addEventListener("cc-settings-boot-ready", settingsReady, { once: true });
      // A failed/missing script must never leave the page trapped under decoration.
      fallback = setTimeout(ready, 12000);
    }
  } else if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => setTimeout(dismissBoot, 120));
  } else {
    dismissBoot();
  }
})();
