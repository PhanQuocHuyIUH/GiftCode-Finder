"use strict";

// The page's motion: view changes, the scrolling strip of patch versions,
// skeletons while data loads, a ripple where a finger or click lands, cards
// that rise into view, numbers that count up. Everything here is decoration:
// with "reduce motion" on, or without JavaScript, the page works the same.
const FX = (() => {
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");

  // A horizontal strip of links: bring one into view, or page left/right.
  function strip(track) {
    const behavior = (smooth) => (smooth && !reduced.matches ? "smooth" : "auto");
    return {
      center(item, smooth) {
        track.scrollTo({ left: item.offsetLeft - (track.clientWidth - item.offsetWidth) / 2, behavior: behavior(smooth) });
      },
      step(dir) {
        track.scrollBy({ left: dir * track.clientWidth * 0.8, behavior: behavior(true) });
      },
    };
  }

  // Swap views with a cross-fade where the browser supports it.
  function transition(update) {
    if (!document.startViewTransition || reduced.matches) {
      update();
      return;
    }
    document.startViewTransition(update);
  }

  // --- Skeletons: the shape of what is loading ------------------------------

  function node(tag, cls, children = []) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    for (const c of children) n.append(c);
    return n;
  }

  const lines = (n, cls = "sk-line") => Array.from({ length: n }, (_, i) => node("i", `${cls}${i === n - 1 ? " short" : ""}`));

  // kind: "grid" (cards with a picture), "list" (rows), "sheet" (a detail panel), "page" (a header and cards)
  function skeleton(kind = "list", count) {
    const root = node("div", `skeleton sk-${kind}`);
    root.setAttribute("aria-label", "Đang tải");
    root.setAttribute("role", "status");
    if (kind === "grid") {
      for (let i = 0; i < (count || 14); i++) root.append(node("div", "sk-card", [node("i", "sk-avatar"), ...lines(2)]));
    } else if (kind === "sheet") {
      root.append(node("div", "sk-head", [node("i", "sk-avatar big"), node("div", "sk-col", lines(2))]));
      root.append(node("div", "sk-tiles", Array.from({ length: 4 }, () => node("i", "sk-tile"))));
      root.append(...lines(4));
    } else if (kind === "page") {
      root.append(node("div", "sk-col sk-hero", [node("i", "sk-line kicker"), node("i", "sk-line title"), ...lines(2)]));
      const cards = node("div", "sk-cards");
      for (let i = 0; i < (count || 6); i++) cards.append(node("div", "sk-card wide", [node("div", "sk-head", [node("i", "sk-avatar"), node("div", "sk-col", lines(2))]), ...lines(3)]));
      root.append(cards);
    } else {
      for (let i = 0; i < (count || 4); i++) root.append(node("div", "sk-row", [node("i", "sk-avatar"), node("div", "sk-col", lines(2))]));
    }
    return root;
  }

  // --- A ripple where a finger or a click lands --------------------------------

  const PRESSABLE =
    ".btn, .chipbtn, .tab, .champ, .mini, .mover, .neo-tmon, .gcard, .code, .season, .pchip, .hf, .theme-btn, .nav-link, .sc-head.has-sheet, .db-card, .linkbtn, .pstrip-nav, .vswitch a, .promo";

  function ripple(event) {
    if (reduced.matches || event.button > 0) return;
    const target = event.target.closest(PRESSABLE);
    if (!target || target.disabled) return;
    const rect = target.getBoundingClientRect();
    const size = Math.max(rect.width, rect.height) * 2;
    const wave = document.createElement("span");
    wave.className = "fx-ripple";
    wave.style.cssText = `width:${size}px;height:${size}px;left:${event.clientX - rect.left - size / 2}px;top:${event.clientY - rect.top - size / 2}px`;
    if (getComputedStyle(target).position === "static") target.classList.add("fx-host");
    target.append(wave);
    wave.addEventListener("animationend", () => wave.remove(), { once: true });
  }

  // --- Cards rise into view, a little after one another -------------------------

  const REVEAL = ".sc, .champ, .gcard, .code, .panel, .neo-tmon, .neo-tier-row, .mover, .hf, .loot-row, .tsec, .neo-skill, .stile";
  const seen = new WeakSet();
  let order = 0;
  let orderReset = 0;

  function show(el) {
    if (!el.classList.contains("fx-rise") || el.classList.contains("fx-in")) return;
    if (io) io.unobserve(el);
    // Cards shown together rise one after another; a new batch starts over.
    clearTimeout(orderReset);
    orderReset = setTimeout(() => (order = 0), 120);
    const delay = Math.min(order++, 12) * 35;
    el.style.setProperty("--fx-delay", `${delay}ms`);
    el.classList.add("fx-in");
    // Once risen, the card's own transitions (hover, press) are back as they were.
    setTimeout(() => {
      el.classList.remove("fx-rise", "fx-in");
      el.style.removeProperty("--fx-delay");
    }, delay + 650);
  }

  const io =
    "IntersectionObserver" in window
      ? new IntersectionObserver((entries) => entries.forEach((e) => e.isIntersecting && show(e.target)), { threshold: 0 })
      : null;

  // What is on screen once laid out rises now; the rest when scrolled to. Also
  // whatever a layout shift brought on screen without the observer noticing.
  function sweep() {
    for (const el of document.querySelectorAll(".fx-rise:not(.fx-in)")) {
      const r = el.getBoundingClientRect();
      if (r.bottom > 0 && r.top < innerHeight && r.width > 0) show(el);
    }
  }

  function reveal(root) {
    if (!io || reduced.matches) return;
    const found = root.matches && root.matches(REVEAL) ? [root] : [];
    if (root.querySelectorAll) found.push(...root.querySelectorAll(REVEAL));
    for (const el of found) {
      if (seen.has(el)) continue;
      seen.add(el);
      el.classList.add("fx-rise");
      io.observe(el);
    }
    requestAnimationFrame(() => requestAnimationFrame(sweep));
    setTimeout(sweep, 600);
  }

  // --- Numbers count up the first time they show ----------------------------------

  function countUp(root) {
    if (reduced.matches || !root.querySelectorAll) return;
    for (const b of root.querySelectorAll(".fact b, .count b, .facts b")) {
      if (b.dataset.fxCounted) continue;
      const text = b.textContent.trim();
      if (!/^\d[\d.,]*$/.test(text)) continue;
      const target = Number(text.replace(/[.,]/g, ""));
      if (!target || target > 1e7) continue;
      b.dataset.fxCounted = "1";
      const start = performance.now();
      const duration = Math.min(900, 300 + target * 8);
      const format = (n) => n.toLocaleString("vi-VN");
      const step = (now) => {
        const t = Math.min(1, (now - start) / duration);
        b.textContent = format(Math.round(target * (1 - Math.pow(1 - t, 3))));
        if (t < 1) requestAnimationFrame(step);
        else b.textContent = text;
      };
      requestAnimationFrame(step);
    }
  }

  // --- Light and dark change colors smoothly --------------------------------------

  function themeChange(change) {
    if (reduced.matches) return change();
    document.documentElement.classList.add("fx-theme");
    change();
    setTimeout(() => document.documentElement.classList.remove("fx-theme"), 450);
  }

  function start() {
    document.addEventListener("pointerdown", ripple, { passive: true });
    const view = document.getElementById("view");
    if (view && "MutationObserver" in window) {
      new MutationObserver((records) => {
        for (const r of records) for (const added of r.addedNodes) if (added.nodeType === 1) {
          reveal(added);
          countUp(added);
        }
      }).observe(view, { childList: true, subtree: true });
      reveal(view);
      countUp(view);
    }
    // Dialogs (detail sheets) are added outside the view.
    new MutationObserver((records) => {
      for (const r of records) for (const added of r.addedNodes) if (added.nodeType === 1 && added.tagName === "DIALOG") {
        new MutationObserver(() => reveal(added)).observe(added, { childList: true, subtree: true });
      }
    }).observe(document.body, { childList: true });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();

  return { strip, transition, skeleton, themeChange, reveal };
})();
