"use strict";

// Neo Monsters (ZigZaGame): look up any monster (stats, skills, evolutions,
// where to get it) and the community tier list. The data (neo.json) is large,
// so it loads only when this page opens.
// Uses el(), ago() from app.js (loaded after this file, but only called once
// the page runs).
const NEO = (() => {
  const ELEMENTS = {
    Fire: ["Fire", "#e4572e"],
    Water: ["Water", "#3a86ff"],
    Earth: ["Earth", "#a47148"],
    Storm: ["Storm", "#2ec4b6"],
    Shadow: ["Shadow", "#8e6cc9"],
    Holy: ["Holy", "#e9c46a"],
  };
  // Game terms stay as the game writes them (types, the tier list's role headings).
  const TYPES = ["Angelic", "Aquatic", "Beast", "Bird", "Bug", "Demon", "Dragon", "Humanoid", "Phantom", "Plant", "Reptile", "Robotic", "Rock"];
  const typeName = (t) => t;
  const ROLES = [
    "Combo",
    "Countering",
    "Disruption",
    "General support",
    "Sleep/Stun control",
    "Stun burst",
    "Versus super buffed enemies",
    "Win conditions",
    "Cheap throw / end-game options",
    "The best epics",
    "Special rocks",
    "Others",
  ];
  const roleName = (heading) => heading;
  const roleOf = (role) => role.split(/:(.*)/).slice(0, 2); // "pve:Combo" -> ["pve", "Combo"]
  const RARITIES = ["Mythic", "Legendary", "Super Epic", "Epic", "Super Rare", "Rare", "Uncommon", "Common"];
  const TIER_GROUPS = ["Mythic", "Legendary", "Super Epic", "Epic"];
  const TIERS = ["S+", "S", "S-", "A", "B", "C", "D", "E", "F"];
  const MODES = { pve: "PvE", pvp: "PvP" };
  const SORTS = [
    ["new", "Mới nhất"],
    ["hp", "HP"],
    ["atk", "ATK"],
    ["def", "DEF"],
    ["spd", "SPD"],
    ["tier", "Tier PvP"],
  ];
  const FROM = {
    Evolve: "Evolve",
    "Ultra-Evolve": "Ultra-Evolve",
    EGG: "Gold Egg",
    Island: "Island",
    Event: "Event",
    Missions: "Online Missions",
    Ingredient: "Ingredient Missions",
    Fruit: "Youth Fruit",
    Summon: "Summon",
    Login: "Login Bonus",
    Starter: "Starter",
    Awaken: "Awaken",
    Tutorial: "Tutorial",
    Unknown: "Chưa rõ",
  };
  const PAGE = 120;
  const dateFmt = new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" });

  let data = null;
  let loading = null;
  let byName = new Map();
  let byKey = new Map();
  let byBase = new Map(); // "bastia" -> Bastia (7 Star): the tier list names a mythic without its star form
  let groups = []; // one per evolution line: { forms, variants, rep }
  let groupOf = new Map(); // monster -> its line
  let statCap = {}; // the bar's full length per stat
  let cameFromList = false; // the monster page's back link goes back when the lookup opened it
  const state = { q: "", element: "all", type: "all", role: "all", rarity: "all", sort: "new", allForms: false, limit: PAGE, mode: "pve", group: "Mythic" };

  const fold = (text) =>
    String(text || "")
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .replace(/đ/g, "d")
      .toLowerCase();
  const squash = (text) => String(text || "").toLowerCase().replace(/[^a-z0-9]/g, "");
  const skillKey = (name) => String(name).replace(/\(/g, " (").split(/\s+/).filter(Boolean).join(" ").toLowerCase();

  function load(summary) {
    if (data) return Promise.resolve(data);
    if (!loading) {
      const v = encodeURIComponent((summary && summary.version) || "");
      loading = fetch(`neo.json?v=${v}`)
        .then((response) => {
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          return response.json();
        })
        .then((json) => {
          data = json;
          byName = new Map(json.monsters.map((m) => [m.name.toLowerCase(), m]));
          byKey = new Map();
          for (const m of json.monsters) if (!byKey.has(squash(m.name))) byKey.set(squash(m.name), m);
          byBase = new Map();
          for (const m of json.monsters) {
            if (m.skin) continue;
            const key = squash(String(m.name).replace(/\s*\((?:\d Star|Shiny)\)/gi, ""));
            const star = Number((String(m.name).match(/\((\d) Star\)/i) || [])[1] || 0);
            const have = byBase.get(key);
            if (!have || star > have.star) byBase.set(key, { m, star });
          }
          buildGroups(json.monsters);
          return json;
        })
        .catch((error) => {
          loading = null;
          throw error;
        });
    }
    return loading;
  }

  // "Kamiwyrm (s)" in the tier list is Kamiwyrm with its secret skill.
  function findMonster(name) {
    // The tier list's own names ("Celestial Novadrake") were matched when the data was built.
    const linked = ((data && data.tiers && data.tiers.links) || {})[String(name).toLowerCase()];
    if (linked && byName.get(linked.toLowerCase())) return byName.get(linked.toLowerCase());
    const base = String(name).replace(/\s*\(s\)\s*$/i, "").replace(/[,.]+$/, "");
    const last = base.split("/").pop();
    const viaBase = byBase.get(squash(base)) || byBase.get(squash(last));
    return byName.get(base.toLowerCase()) || byKey.get(squash(base)) || byKey.get(squash(last)) || (viaBase && viaBase.m) || null;
  }

  // --- Small pieces -------------------------------------------------------------

  function avatar(name, src) {
    // Newer monsters often have no picture on the wiki yet: their initials instead.
    const fallback = () => el("span", { class: "av av-none", title: "Wiki chưa có ảnh của monster này" }, initials(name));
    if (!src) return fallback();
    const img = el("img", { class: "av", src, alt: "", loading: "lazy", decoding: "async", referrerpolicy: "no-referrer" });
    img.addEventListener("error", () => img.replaceWith(fallback()), { once: true });
    return img;
  }

  function initials(name) {
    const words = String(name).replace(/\(.*?\)/g, "").split(/\s+/).filter(Boolean);
    return (words.length > 1 ? words[0][0] + words[1][0] : (words[0] || "?").slice(0, 2)).toUpperCase();
  }

  function elementTag(element) {
    const [label, color] = ELEMENTS[element] || [element || "Chưa rõ hệ", "var(--faint)"];
    return el("span", { class: "neo-el" }, el("i", { class: "tier-dot", style: `background:${color}` }), label);
  }

  function starText(stars) {
    if (stars === null || stars === undefined || stars === "") return "";
    const n = Number(stars);
    const full = Math.floor(n);
    // "4.5": 4 stars now, 5 once evolved; "3.55": 3 now, 5 at the end.
    const top = n === full ? full : String(stars).endsWith("55") ? full + 2 : full + 1;
    return top > full ? `${full}★ → ${top}★` : `${full}★`;
  }

  function tierBadges(tier) {
    if (!tier) return null;
    const out = [];
    for (const mode of Object.keys(MODES)) {
      if (tier[mode]) out.push(el("span", { class: "neo-tier", "data-tier": tier[mode].replace("+", "p").replace("-", "m") }, `${MODES[mode]} ${tier[mode]}`));
      if (tier[`${mode}_secret`]) out.push(el("span", { class: "neo-tier", title: "Khi bật Secret Skill" }, `${MODES[mode]} ${tier[`${mode}_secret`]} (Secret)`));
    }
    return out.length ? el("span", { class: "neo-tiers" }, out) : null;
  }

  // replaceChildren() would print a skipped (null) part as the word "null".
  const fill = (node, ...parts) => node.replaceChildren(...parts.flat().filter((p) => p !== null && p !== undefined && p !== false && p !== ""));

  const fmt = (n) => (typeof n === "number" ? n.toLocaleString("vi-VN") : "—");
  const maxStat = (m, key) => ((m.stats || {})[key] || [])[1] ?? ((m.stats || {})[key] || [])[0] ?? -1;
  const tierRank = (m) => {
    const t = (m.tier && (m.tier.pvp || m.tier.pve)) || null;
    return t ? TIERS.indexOf(t) : 99;
  };

  function chip(label, on, onclick, extra) {
    return el("button", { type: "button", class: `chipbtn${on ? " is-on" : ""}`, "aria-pressed": String(on), onclick }, extra, label);
  }

  function filterRow(label, chips) {
    return el("div", { class: "filter-row" }, el("span", { class: "filter-label" }, label), el("div", { class: "kind-tabs", role: "group", "aria-label": label }, chips));
  }

  function viewSwitch(active) {
    return el(
      "nav",
      { class: "vswitch", "aria-label": "Chế độ xem" },
      el("a", { class: active === "dex" ? "is-on" : "", href: "#/neo", "aria-current": active === "dex" ? "page" : null }, "Tra cứu monster"),
      el("a", { class: active === "tier" ? "is-on" : "", href: "#/neo/tier-list", "aria-current": active === "tier" ? "page" : null }, "Tier list"),
      el("a", { class: active === "buy" ? "is-on" : "", href: "#/neo/nen-mua", "aria-current": active === "buy" ? "page" : null }, "Nên mua gì"),
    );
  }

  function head(kicker, title, meta) {
    return el("section", { class: "phead" }, el("div", { class: "phead-main" }, el("p", { class: "kicker" }, kicker), el("h1", {}, title), meta && el("p", { class: "phead-meta" }, meta)));
  }

  // --- Evolution lines ----------------------------------------------------------

  const SHINY = /\/Shiny$|\(Shiny\)/i;
  const kindOf = (m) => m.variant || (m.skin ? "skin" : SHINY.test(m.name) ? "shiny" : "");
  const VARIANTS = { shiny: "Shiny", skin: "Skin", revived: "Revived" };

  // One card per line (its final form); the monster page shows every form and copy.
  function buildGroups(monsters) {
    const byKey = new Map();
    for (const m of monsters) {
      const evo = m.evo || [];
      const key = m.line ? `l:${m.line}` : evo.length > 1 ? `e:${squash(evo[evo.length - 1])}` : `n:${m.name}`;
      if (!byKey.has(key)) byKey.set(key, []);
      byKey.get(key).push(m);
    }
    const richer = (m) => (m.final ? 8 : 0) + (m.tier ? 4 : 0) + (m.page ? 2 : 0) + (m.img ? 1 : 0);
    const order = (m) => m.stage ?? ((m.evo || []).indexOf(m.name) + 1 || 99);
    groups = [];
    groupOf = new Map();
    for (const members of byKey.values()) {
      // The wiki lists a few monsters twice under one number ("Stormoth", "Stormoth (7 star)"): one form each.
      const seen = new Map();
      for (const m of [...members].sort((a, b) => richer(b) - richer(a))) {
        const k = `${kindOf(m)}:${m.no ?? m.name}`;
        if (!seen.has(k)) seen.set(k, m);
      }
      const kept = [...seen.values()];
      const forms = kept.filter((m) => !kindOf(m)).sort((a, b) => order(a) - order(b) || (a.no || 0) - (b.no || 0));
      const variants = {};
      for (const m of kept.filter((m) => kindOf(m))) (variants[kindOf(m)] ||= []).push(m);
      for (const list of Object.values(variants)) list.sort((a, b) => order(a) - order(b) || (a.no || 0) - (b.no || 0));
      const rep = [...(forms.length ? forms : kept)].sort((a, b) => richer(b) - richer(a) || order(b) - order(a))[0];
      const g = { forms, variants, rep, members };
      groups.push(g);
      for (const m of members) groupOf.set(m, g);
    }
    // A bar is full at the 99th percentile of final forms: one odd value (a wiki typo) does not shrink the rest.
    statCap = {};
    for (const key of ["hp", "atk", "def", "spd"]) {
      const values = monsters.filter((m) => m.final && maxStat(m, key) > 0).map((m) => maxStat(m, key)).sort((a, b) => a - b);
      statCap[key] = values.length ? values[Math.floor(values.length * 0.99)] : 1;
    }
  }

  // "Dạng 2/3", "Shiny", ...: where a monster sits in its line.
  function formLabel(m) {
    const g = groupOf.get(m);
    if (!g) return "";
    const kind = kindOf(m);
    if (kind) return VARIANTS[kind];
    const i = g.forms.indexOf(m);
    return g.forms.length > 1 && i >= 0 ? `Dạng ${i + 1}/${g.forms.length}` : "";
  }

  const STATS = [
    ["hp", "HP"],
    ["atk", "ATK"],
    ["def", "DEF"],
    ["spd", "SPD"],
  ];

  // The stats as bars, as the game shows them; the full page also marks level 1.
  function statBars(m, compact) {
    const st = m.stats || {};
    const pct = (v, key) => Math.max(2, Math.min(100, (v / (statCap[key] || 1)) * 100)).toFixed(1);
    const rows = STATS.map(([key, label]) => {
      const [a, b] = st[key] || [];
      const v = b ?? a;
      if (v == null) return null;
      return el(
        "div",
        { class: `neo-bar${state.sort === key ? " is-sort" : ""}`, "data-stat": key },
        el("span", { class: "neo-bar-label" }, label),
        el(
          "span",
          { class: "neo-bar-track", role: "img", "aria-label": `${label} ${fmt(v)}` },
          el("i", { class: "neo-bar-fill", style: `width:${pct(v, key)}%` }),
          !compact && a != null && b != null ? el("i", { class: "neo-bar-lv1", style: `width:${pct(a, key)}%`, title: `Cấp 1: ${fmt(a)}` }) : null,
        ),
        el("b", {}, fmt(v)),
      );
    }).filter(Boolean);
    return rows.length ? el("div", { class: `neo-bars${compact ? " is-compact" : ""}` }, rows) : null;
  }

  const monsterHash = (m) => `#/neo/m/${encodeURIComponent(m.name)}`;

  // --- The monster sheet --------------------------------------------------------

  function open(name) {
    const m = typeof name === "string" ? findMonster(name) : name;
    if (!m) {
      toast(`Chưa có thông tin về ${name}`);
      return;
    }
    cameFromList = true;
    if (lastSub !== null && !lastSub.startsWith("m/")) scrolls.set(lastSub, window.scrollY); // for the way back
    location.hash = monsterHash(m);
  }

  // own: the monster's own skill from the game data (WarRoom), when there is one;
  // the wiki's page of the skill adds what it is strong and weak against.
  function skillBlock(name, kind, own) {
    const wiki = data.skills[skillKey(name)];
    const s = own ? { ...(wiki || {}), desc: own.text || (wiki && wiki.desc), time: own.time != null ? String(own.time) : null, passive: kind === "passive", uses: own.uses } : wiki;
    const time = [
      s && s.time ? (s.passive ? "Passive" : /^\d+(\/\d+)*$/.test(s.time) ? `${s.time} secs` : s.time) : kind === "passive" ? "Passive" : "",
      s && s.uses ? `dùng ${s.uses} lần/trận` : "",
    ]
      .filter(Boolean)
      .join(" · ");
    return el(
      "li",
      { class: "neo-skill" },
      el("div", { class: "neo-skill-head" }, el("b", {}, name), time && el("small", {}, time)),
      s && s.desc ? el("p", {}, s.desc) : el("p", { class: "none" }, "Chưa có mô tả kỹ năng này."),
      s && (s.strong || s.weak)
        ? el("p", { class: "neo-skill-vs" }, s.strong && [el("span", {}, "Mạnh với: "), s.strong], s.strong && s.weak && " · ", s.weak && [el("span", {}, "Bị khắc chế bởi: "), s.weak])
        : null,
    );
  }

  // Type, faction, the secret skill's cost and this PvP season's limit: from the game's data (WarRoom).
  function gameFacts(m) {
    const facts = [
      (m.type || []).length && `Type: ${m.type.map(typeName).join(", ")}`,
      (m.faction || []).length && `Faction: ${m.faction.join(", ")}`,
      m.secret_cost != null && `Cost khi bật Secret Skill: ${m.secret_cost}`,
      m.pvp_limit && `PvP mùa này: tối đa ${m.pvp_limit} con mỗi đội`,
      ...Object.entries(MODES).map(([mode, label]) => {
        const list = (m.roles || []).filter((r) => roleOf(r)[0] === mode).map((r) => roleName(roleOf(r)[1]));
        return list.length > 0 && `Vai trò ${label}: ${list.join(", ")}`;
      }),
      m.hp_boost && `HP Boost: ${m.hp_boost === "worthy" ? "đáng cân nhắc" : m.hp_boost}`,
    ].filter(Boolean);
    return facts.length ? el("p", { class: "neo-facts" }, facts.join(" · ")) : null;
  }

  function sheetBody(m) {
    const parts = [];
    const color = (ELEMENTS[m.element] || [, "var(--line-2)"])[1];
    const sub = [m.rarity, starText(m.stars), m.cost != null ? `Cost ${m.cost}` : null].filter(Boolean);
    parts.push(
      el(
        "header",
        { class: "sheet-head", style: `--tone:${color}` },
        avatar(m.name, m.img),
        el(
          "div",
          { class: "sheet-title" },
          el("small", {}, [`Monster #${m.no ?? "?"}`, formLabel(m)].filter(Boolean).join(" · ")),
          el("h2", {}, m.name),
          el("p", {}, elementTag(m.element), sub.length ? ` · ${sub.join(" · ")}` : ""),
          gameFacts(m),
          tierBadges(m.tier),
        ),
      ),
    );
    const bars = statBars(m, false);
    if (bars) {
      const lv1 = STATS.some(([key]) => ((m.stats || {})[key] || [])[0] != null);
      parts.push(
        el(
          "section",
          { class: "sheet-sec" },
          el("h3", {}, m.stats_from === "WarRoom" ? "Chỉ số (theo Neo Monsters WarRoom)" : "Chỉ số (cấp tối đa)"),
          bars,
          el("p", { class: "neo-bars-note" }, lv1 ? "Vạch mờ là chỉ số ở cấp 1. " : "", "Thanh đầy = mức của monster mạnh nhất về chỉ số đó."),
        ),
      );
    }
    const own = (data.archetypes || {})[m.arch];
    if (own && own.length) {
      const group = (kind, title) => {
        const list = own.filter((x) => x.kind === kind);
        return list.length > 0 && [el("h3", {}, title), el("ul", { class: "neo-skills" }, list.map((x) => skillBlock(x.name, kind, x)))];
      };
      parts.push(el("section", { class: "sheet-sec" }, group("active", "Skills"), group("passive", "Passive Skills"), group("secret", "Secret Skill")));
    }
    const sk = m.skills || {};
    if (!(own && own.length) && ((sk.active || []).length || (sk.passive || []).length || sk.secret)) {
      parts.push(
        el(
          "section",
          { class: "sheet-sec" },
          (sk.active || []).length > 0 && [el("h3", {}, "Skills"), el("ul", { class: "neo-skills" }, sk.active.map((s) => skillBlock(s, "active")))],
          (sk.passive || []).length > 0 && [el("h3", {}, "Passive Skills"), el("ul", { class: "neo-skills" }, sk.passive.map((s) => skillBlock(s, "passive")))],
          sk.secret && [el("h3", {}, "Secret Skill"), el("ul", { class: "neo-skills" }, skillBlock(sk.secret, "secret"))],
        ),
      );
    }
    if ((m.from || []).length) {
      parts.push(
        el(
          "section",
          { class: "sheet-sec" },
          el("h3", {}, "Cách lấy"),
          el("ul", { class: "neo-from" }, m.from.map((f) => el("li", {}, el("b", {}, FROM[f.type] || f.type), f.desc.length ? `: ${f.desc.join(" · ")}` : ""))),
        ),
      );
    }
    if (!m.page)
      parts.push(
        el(
          "p",
          { class: "note" },
          m.stats_from === "WarRoom"
            ? "Wiki chưa có trang riêng cho monster này: hệ, cost, chỉ số và kỹ năng lấy từ Neo Monsters WarRoom (dựng từ dữ liệu game), chưa có cách lấy."
            : "Wiki chưa có trang riêng cho monster này nên chưa có chỉ số và kỹ năng.",
        ),
      );
    const wikiUrl = `${data.wiki}${encodeURIComponent(m.name.replace(/ /g, "_"))}`;
    parts.push(el("p", { class: "fineprint" }, m.page
          ? el("a", { href: wikiUrl, target: "_blank", rel: "noopener" }, "Xem trên wiki Neo Monsters ↗")
          : m.stats_from === "WarRoom"
            ? el("a", { href: "https://neo-monsters-warroom.pages.dev/database/", target: "_blank", rel: "noopener" }, "Nguồn: Neo Monsters WarRoom ↗")
            : "Nguồn: wiki Neo Monsters (Fandom)."));
    return parts;
  }

  // --- The monster page ---------------------------------------------------------

  // Every form of the line, then its Shiny/Skin/Revived copies; a tap swaps the page in place.
  function formSwitch(cur, pick) {
    const g = groupOf.get(cur);
    if (!g || g.members.length < 2) return null;
    const button = (m) =>
      el(
        "button",
        { type: "button", class: `mini neo-form${m === cur ? " is-on" : ""}`, "aria-pressed": String(m === cur), onclick: () => m !== cur && pick(m) },
        avatar(m.name, m.img),
        el("span", {}, el("b", {}, m.name), el("small", {}, formLabel(m) || (m.rarity || ""))),
      );
    const rows = [];
    if (g.forms.length)
      rows.push(
        el(
          "div",
          { class: "neo-forms-row" },
          el("span", { class: "filter-label" }, "Tiến hoá"),
          el("div", { class: "neo-evo" }, g.forms.map((m, i) => [i > 0 && el("span", { class: "neo-arrow", "aria-hidden": "true" }, "→"), button(m)])),
        ),
      );
    for (const [kind, label] of Object.entries(VARIANTS))
      if ((g.variants[kind] || []).length) rows.push(el("div", { class: "neo-forms-row" }, el("span", { class: "filter-label" }, label), el("div", { class: "neo-evo" }, g.variants[kind].map(button))));
    return el("section", { class: "panel neo-forms" }, rows);
  }

  function renderMonster(view, summary, name) {
    const m = byName.get(String(name).toLowerCase()) || findMonster(name);
    const back = el(
      "a",
      {
        class: "neo-back",
        href: "#/neo",
        onclick: (e) => {
          if (cameFromList) {
            e.preventDefault();
            history.back();
          }
        },
      },
      "← Quay lại",
    );
    if (!m) {
      document.title = "Neo Monsters – GiftCode Finder";
      fill(view, viewSwitch("dex"), back, head("Neo Monsters", "Không tìm thấy monster", `Không có monster nào tên “${name}”.`), footer(summary));
      return;
    }
    const body = el("div", { class: "neo-mpage" });
    const paint = (cur) => {
      document.title = `${cur.name} – Neo Monsters – GiftCode Finder`;
      fill(body, formSwitch(cur, (next) => {
        history.replaceState(null, "", monsterHash(next));
        paint(next);
      }), el("article", { class: "panel neo-sheet" }, sheetBody(cur)));
    };
    fill(view, viewSwitch("dex"), back, body, footer(summary));
    paint(m);
  }

  // --- Monster lookup -----------------------------------------------------------

  // The cards: one per line (its final form). A search also finds the earlier
  // forms and copies by name ("Loch" shows Loch, the first form of Stormloch).
  function filtered() {
    const q = fold(state.q.trim());
    const fits = (m) =>
      (state.element === "all" || m.element === state.element) &&
      (state.type === "all" || (m.type || []).includes(state.type)) &&
      (state.role === "all" || (m.roles || []).some((r) => roleOf(r)[1] === state.role)) &&
      (state.rarity === "none" ? !m.rarity : state.rarity === "all" || m.rarity === state.rarity);
    const named = (m) => fold([m.name, ...(m.faction || [])].join(" ")).includes(q);
    const skilled = (m) => {
      const sk = m.skills || {};
      return fold([...(sk.active || []), ...(sk.passive || []), sk.secret || ""].join(" ")).includes(q);
    };
    let list = [];
    if (state.allForms) list = data.monsters.filter((m) => fits(m) && (!q || named(m) || skilled(m)));
    else
      for (const g of groups) {
        if (!fits(g.rep)) continue;
        if (!q) {
          list.push(g.rep);
          continue;
        }
        const others = g.members.filter((m) => m !== g.rep && named(m) && (g.forms.includes(m) || Object.values(g.variants).some((v) => v.includes(m))));
        if (named(g.rep) || skilled(g.rep)) list.push(g.rep);
        list.push(...others);
      }
    // Tiers rank monsters against their own rarity: a mythic's A is not a super epic's.
    const rarityRank = (m) => (RARITIES.includes(m.rarity) ? RARITIES.indexOf(m.rarity) : 99);
    if (state.sort === "tier") list.sort((a, b) => rarityRank(a) - rarityRank(b) || tierRank(a) - tierRank(b) || (b.no || 0) - (a.no || 0));
    else if (state.sort !== "new") list.sort((a, b) => maxStat(b, state.sort) - maxStat(a, state.sort));
    return list;
  }

  // The monster's active skills, in a line under its stats on the lookup card.
  function skillLine(m) {
    const own = (data.archetypes || {})[m.arch];
    const names = own ? own.filter((x) => x.kind !== "passive").map((x) => x.name) : [...((m.skills || {}).active || []), (m.skills || {}).secret].filter(Boolean);
    return names.length ? el("span", { class: "neo-card-skills", title: names.join(" · ") }, names.join(" · ")) : null;
  }

  function card(m) {
    const color = (ELEMENTS[m.element] || [, "var(--line)"])[1];
    const g = groupOf.get(m);
    const isRep = g && g.rep === m;
    const count = g ? g.forms.length + Object.values(g.variants).reduce((n, v) => n + v.length, 0) : 1;
    // A form found by a search says where it leads; a line's card says how many forms it holds.
    const where = !isRep && g && g.rep ? `${formLabel(m) || "Dạng khác"} · của ${g.rep.name}` : !state.allForms && count > 1 ? `${count} dạng` : "";
    return el(
      "button",
      { type: "button", class: "champ", style: `--tone:${color}`, onclick: () => open(m) },
      avatar(m.name, m.img),
      el("b", {}, m.name),
      el("small", {}, [m.rarity || "Chưa rõ độ hiếm", starText(m.stars)].filter(Boolean).join(" · ")),
      where && el("small", { class: "neo-card-forms" }, where),
      statBars(m, true),
      skillLine(m),
      tierBadges(m.tier),
    );
  }

  function renderDex(view, summary) {
    document.title = "Neo Monsters – tra cứu monster – GiftCode Finder";
    const body = el("div", { class: "neo-body" });
    const search = el("input", { class: "search", type: "search", placeholder: "Tìm tên monster hoặc kỹ năng…", value: state.q, "aria-label": "Tìm monster" });
    const filters = el("div", { class: "db-filters" });
    const paint = () => {
      const counts = new Map();
      for (const m of state.allForms ? data.monsters : groups.map((g) => g.rep)) counts.set(m.rarity || "none", (counts.get(m.rarity || "none") || 0) + 1);
      filters.replaceChildren(
        filterRow("Hệ", [chip("Tất cả", state.element === "all", () => set({ element: "all" })), ...Object.entries(ELEMENTS).map(([k, [label, color]]) => chip(label, state.element === k, () => set({ element: k }), el("i", { class: "tier-dot", style: `background:${color}` })))]),
        filterRow("Loài", [chip("Tất cả", state.type === "all", () => set({ type: "all" })), ...TYPES.map((k) => chip(typeName(k), state.type === k, () => set({ type: k })))]),
        filterRow("Vai trò", [
          chip("Tất cả", state.role === "all", () => set({ role: "all" })),
          ...ROLES
            .filter((k) => data.monsters.some((m) => (m.roles || []).some((r) => roleOf(r)[1] === k)))
            .map((k) => chip(roleName(k), state.role === k, () => set({ role: k }))),
        ]),
        filterRow("Độ hiếm", [
          chip("Tất cả", state.rarity === "all", () => set({ rarity: "all" })),
          ...RARITIES.filter((r) => counts.get(r)).map((r) => chip(r, state.rarity === r, () => set({ rarity: r }), null)),
          counts.get("none") ? chip("Chưa rõ", state.rarity === "none", () => set({ rarity: "none" })) : null,
        ]),
        filterRow("Xếp", SORTS.map(([k, label]) => chip(label, state.sort === k, () => set({ sort: k })))),
      );
      const list = filtered();
      fill(
        body,
        el("p", { class: "neo-count" }, `${list.length.toLocaleString("vi-VN")} monster`),
        list.length ? el("div", { class: "champ-grid neo-grid" }, list.slice(0, state.limit).map(card)) : el("p", { class: "empty" }, "Không có monster nào khớp."),
        list.length > state.limit ? el("button", { type: "button", class: "btn neo-more", onclick: () => set({ limit: state.limit + PAGE * 2 }, true) }, `Xem thêm (${(list.length - state.limit).toLocaleString("vi-VN")} monster nữa)`) : null,
      );
    };
    const set = (change, keepLimit) => {
      Object.assign(state, change);
      if (!keepLimit) state.limit = PAGE;
      paint();
    };
    let timer;
    search.addEventListener("input", () => {
      clearTimeout(timer);
      timer = setTimeout(() => set({ q: search.value }), 150);
    });
    const skins = el("label", { class: "toggle" }, el("input", { type: "checkbox", checked: state.allForms, onchange: (e) => set({ allForms: e.target.checked }) }), " Hiện mọi dạng, Shiny, Skin");
    fill(
      view,
      viewSwitch("dex"),
      head(
        "Neo Monsters · ZigZaGame",
        "Tra cứu monster",
        `${groups.length.toLocaleString("vi-VN")} dòng monster (${data.monsters.length.toLocaleString("vi-VN")} dạng và bản Shiny/Skin) theo MonsterDex. Mỗi thẻ là dạng cuối của một dòng tiến hoá, dạng được tier list xếp hạng; tìm theo tên vẫn ra các dạng trước. Bấm vào một monster để xem mọi dạng, chỉ số, kỹ năng, cách lấy.`,
      ),
      el("div", { class: "tft-tools" }, el("div", { class: "tools-row" }, search, skins), filters),
      body,
      footer(summary),
    );
    paint();
  }

  // --- Tier list ----------------------------------------------------------------

  function renderTier(view, summary) {
    document.title = "Neo Monsters – tier list – GiftCode Finder";
    const tiers = data.tiers || {};
    const lists = tiers.lists || {};
    const body = el("div", { class: "neo-body" });
    const controls = el("div", { class: "db-filters" });
    const paint = () => {
      const groups = lists[state.mode] || {};
      if (!groups[state.group]) state.group = TIER_GROUPS.find((g) => groups[g]) || state.group;
      controls.replaceChildren(
        filterRow("Chế độ", Object.entries(MODES).filter(([k]) => lists[k]).map(([k, label]) => chip(label, state.mode === k, () => set({ mode: k })))),
        filterRow("Loại", TIER_GROUPS.filter((g) => groups[g]).map((g) => chip(g, state.group === g, () => set({ group: g })))),
      );
      const byTier = groups[state.group] || {};
      const rows = TIERS.filter((t) => (byTier[t] || []).length).map((t) =>
        el(
          "section",
          { class: "neo-tier-row" },
          el("div", { class: "neo-tier-label", "data-tier": t.replace("+", "p").replace("-", "m") }, t),
          el(
            "div",
            { class: "neo-tier-mons" },
            byTier[t].map((name) => {
              const m = findMonster(name);
              const secret = /\(s\)\s*$/i.test(name);
              const label = name.replace(/\s*\(s\)\s*$/i, "").replace(/[,.]+$/, "");
              const img = (m && m.img) || ((tiers.images || {})[name.toLowerCase()]) || null;
              return el(
                "button",
                { type: "button", class: "neo-tmon", title: secret ? `${label} (khi bật Secret Skill)` : label, onclick: () => (m ? open(m) : toast(`Wiki chưa có thông tin về ${label}`)) },
                avatar(label, img),
                el("span", {}, label.replace(/\//g, "/\u200b"), secret ? el("sup", {}, "Secret") : ""),
              );
            }),
          ),
        ),
      );
      fill(body, rows.length ? rows : el("p", { class: "empty" }, "Chưa có tier list cho mục này."));
    };
    const set = (change) => {
      Object.assign(state, change);
      paint();
    };
    const when = tiers.updated_at ? `cập nhật ${dateFmt.format(new Date(tiers.updated_at))} (${ago(tiers.updated_at)})` : "";
    fill(
      view,
      viewSwitch("tier"),
      head(
        "Neo Monsters · Tier list cộng đồng",
        "Tier list PvE & PvP",
        [
          "Xếp theo độ mạnh và hữu dụng so với các monster cùng loại (S+ mạnh nhất, F yếu nhất), do ",
          tiers.author || "người lập chủ đề",
          " soạn trên diễn đàn ZigZaGame",
          when ? `, ${when}` : "",
          ". Secret = hạng khi bật Secret Skill.",
        ].join(""),
      ),
      tiers.error ? el("p", { class: "note" }, `Lần kiểm tra gần nhất không đọc được tier list: ${tiers.error}`) : null,
      el("div", { class: "tft-tools" }, controls),
      body,
      el("p", { class: "fineprint" }, "Nguồn: ", el("a", { href: tiers.url || "https://www.neomonstersforum.com/", target: "_blank", rel: "noopener" }, tiers.title || "Neo Monsters tier list"), ". Mỗi loại xếp riêng; so sánh ước lượng của người soạn (chủ yếu cho PvP): A mythic ≈ S+ legendary, D mythic ≈ S- legendary ≈ S+ super epic."),
      footer(summary),
    );
    paint();
  }

  // --- What to buy ------------------------------------------------------------------

  const VERDICTS = {
    buy: ["Nên mua", "Mythic hạng S- trở lên, hoặc gói mua thẳng có từ 3 monster dùng tốt"],
    consider: ["Cân nhắc", "Mythic hạng A–B, hoặc Legendary hạng S trở lên"],
    skip: ["Bỏ qua", "Các monster trong gói đều xếp thấp hơn"],
    unranked: ["Chưa có hạng", "Tier list chưa xếp monster nào trong gói (thường là Mythic mới ra)"],
  };
  const VERDICT_ORDER = Object.keys(VERDICTS);

  // The same rules as judge() in giftcode_finder/neo.py, for the packs typed in here.
  const GOOD = { Mythic: "B", Legendary: "S-", "Super Epic": "S", Epic: "S+" };
  const RARITY_ORDER = { Mythic: 0, Legendary: 1, "Super Epic": 2, Epic: 3 };

  function bestTier(m, mode) {
    const t = (m && m.tier) || {};
    const ranks = [t[mode], t[`${mode}_secret`]].filter((x) => TIERS.includes(x));
    return ranks.length ? ranks.sort((a, b) => TIERS.indexOf(a) - TIERS.indexOf(b))[0] : null;
  }

  function verdictOf(m, tier) {
    const rank = TIERS.indexOf(tier);
    const rarity = m.tier_group || m.rarity; // the group the tier list ranks it in
    if (rarity === "Mythic") return rank <= TIERS.indexOf("S-") ? "buy" : rank <= TIERS.indexOf("B") ? "consider" : "skip";
    if (rarity === "Legendary" && rank <= TIERS.indexOf("S")) return "consider";
    return "skip";
  }

  // By the best monster; a bundle (every monster is yours) with 3+ worth a team slot goes from Cân nhắc to Nên mua.
  function judgeHere(monsters, mode, bundle) {
    const ranked = monsters.filter(Boolean).map((m) => [m, bestTier(m, mode)]).filter(([, t]) => t);
    if (!ranked.length) return { verdict: "unranked" };
    const order = (m) => RARITY_ORDER[m.tier_group || m.rarity] ?? 9;
    ranked.sort((a, b) => VERDICT_ORDER.indexOf(verdictOf(...a)) - VERDICT_ORDER.indexOf(verdictOf(...b)) || order(a[0]) - order(b[0]) || TIERS.indexOf(a[1]) - TIERS.indexOf(b[1]));
    const [m, tier] = ranked[0];
    let verdict = verdictOf(m, tier);
    const good = ranked.filter(([x, t]) => TIERS.indexOf(t) <= TIERS.indexOf(GOOD[x.tier_group || x.rarity] || "S+")).length;
    if (bundle && verdict === "consider" && good >= 3) verdict = "buy";
    return { verdict, best: m.name, tier, good };
  }

  // A pack names a monster as the shop does ("Hotaru"): its final form, which the tier list ranks.
  function packMonster(name) {
    const m = findMonster(name);
    if (!m || m.final || !m.line) return m;
    return data.monsters.find((x) => x.final && x.line === m.line) || m;
  }

  const MY_PACKS = "neo-my-packs";
  const readPacks = () => {
    try {
      const list = JSON.parse(localStorage.getItem(MY_PACKS) || "[]");
      return Array.isArray(list) ? list : [];
    } catch {
      return [];
    }
  };
  const savePacks = (list) => {
    try {
      localStorage.setItem(MY_PACKS, JSON.stringify(list));
    } catch {
      toast("Trình duyệt không cho lưu gói này.");
    }
  };

  function myOffer(pack) {
    const found = pack.monsters.map(packMonster);
    return {
      kind: "mine",
      title: pack.name || "Gói chưa đặt tên",
      price: pack.price || null,
      monsters: found.map((m, i) => (m ? m.name : pack.monsters[i])),
      pve: judgeHere(found, "pve", true),
      pvp: judgeHere(found, "pvp", true),
    };
  }

  // Type a pack seen in the shop: its monsters (suggested as you type) and its price; it is judged at once and kept in this browser.
  function packForm(onChange) {
    const draft = { name: "", price: "", monsters: [] };
    const list = el("datalist", { id: "neo-names" }, [...new Set(data.monsters.filter((m) => !m.skin).map((m) => m.name.replace(/\s*\(\d Star\)$/i, "")))].sort().map((n) => el("option", { value: n })));
    const name = el("input", { class: "search", placeholder: "Tên gói (tuỳ chọn)", "aria-label": "Tên gói", oninput: (e) => (draft.name = e.target.value.trim()) });
    const price = el("input", { class: "search neo-price", type: "number", min: "0", inputmode: "numeric", placeholder: "Giá (gem)", "aria-label": "Giá gói (gem)", oninput: (e) => {
      draft.price = e.target.value;
      paintDraft();
    } });
    const who = el("input", { class: "search", list: "neo-names", placeholder: "Gõ tên monster trong gói rồi Enter…", "aria-label": "Thêm monster vào gói", autocomplete: "off" });
    const chips = el("div", { class: "neo-pack-chips" });
    const preview = el("div", {});
    const add = () => {
      const text = who.value.trim();
      if (!text) return;
      const m = packMonster(text);
      if (!m) {
        toast(`Không tìm thấy monster “${text}”.`);
        return;
      }
      if (!draft.monsters.includes(m.name)) draft.monsters.push(m.name);
      who.value = "";
      paintDraft();
    };
    who.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        add();
      }
    });
    who.addEventListener("change", () => findMonster(who.value.trim()) && add());
    const pack = () => ({ id: Date.now(), name: draft.name, price: Number(draft.price) || null, monsters: [...draft.monsters] });
    function paintDraft() {
      fill(
        chips,
        draft.monsters.map((n) =>
          el("button", { type: "button", class: "chipbtn", title: "Bỏ khỏi gói", onclick: () => {
            draft.monsters = draft.monsters.filter((x) => x !== n);
            paintDraft();
          } }, n, " ×"),
        ),
      );
      fill(preview, draft.monsters.length ? offerCard(myOffer(pack())) : null);
    }
    const save = el("button", { type: "button", class: "btn", onclick: () => {
      if (!draft.monsters.length) {
        toast("Thêm ít nhất 1 monster vào gói.");
        return;
      }
      savePacks([pack(), ...readPacks()].slice(0, 30));
      draft.monsters = [];
      draft.name = "";
      draft.price = "";
      name.value = price.value = "";
      paintDraft();
      onChange();
    } }, "Lưu gói");
    const form = el(
      "section",
      { class: "panel neo-pack-form" },
      el("h2", { class: "neo-offer-sec" }, "Tự chấm gói"),
      el("p", { class: "neo-offer-why" }, "Thấy gói nào trong shop thì gõ tên các monster trong gói (có gợi ý) và giá gem: trang chấm ngay theo tier list. Gói lưu trên máy này, không gửi đi đâu."),
      el("div", { class: "tools-row" }, name, price),
      el("div", { class: "tools-row" }, who, el("button", { type: "button", class: "btn", onclick: add }, "Thêm")),
      chips,
      preview,
      el("div", {}, save),
      list,
    );
    form.repaint = paintDraft;
    return form;
  }

  function timeLeft(iso) {
    const ms = Date.parse(iso) - Date.now();
    if (!(ms > 0)) return "đã kết thúc";
    const h = Math.floor(ms / 3600000);
    return h >= 24 ? `còn ${Math.floor(h / 24)} ngày ${h % 24} giờ` : `còn ${h} giờ ${Math.floor((ms % 3600000) / 60000)} phút`;
  }

  function offerCard(o, action) {
    const j = o[state.mode] || { verdict: "unranked" };
    const [label, why] = VERDICTS[j.verdict] || VERDICTS.unranked;
    const price = typeof o.price === "number" ? `${o.price.toLocaleString("vi-VN")} gem` : o.price;
    const kind = { egg: "Special Egg (roll)", pack: "Gói mua thẳng", mine: "Gói bạn tự chấm" }[o.kind];
    const meta = [kind, price, o.until && timeLeft(o.until)].filter(Boolean).join(" · ");
    return el(
      "article",
      { class: "panel neo-offer", "data-verdict": j.verdict },
      el(
        "header",
        { class: "neo-offer-head" },
        el("div", {}, el("small", {}, meta), el("h3", {}, o.title)),
        el("span", { class: "neo-verdict", title: why }, label),
      ),
      action || null,
      el(
        "p",
        { class: "neo-offer-why" },
        j.best ? `${why}: ${j.best} hạng ${j.tier} ${MODES[state.mode]}.` : `${why}.`,
        o.kind !== "egg" && j.good != null ? ` ${j.good}/${o.monsters.length} monster dùng tốt trong ${MODES[state.mode]}.` : "",
        o.kind !== "egg" && j.good && typeof o.price === "number" ? ` Khoảng ${Math.round(o.price / j.good).toLocaleString("vi-VN")} gem cho mỗi monster dùng tốt.` : "",
      ),
      o.note && el("p", { class: "neo-offer-why" }, o.note),
      el(
        "ul",
        { class: "neo-offer-mons" },
        o.monsters.map((name) => {
          const m = findMonster(name);
          return el(
            "li",
            {},
            el(
              "button",
              { type: "button", class: "neo-offer-mon", onclick: () => (m ? open(m) : toast(`Chưa có thông tin về ${name}`)) },
              avatar(name, m && m.img),
              el("span", {}, el("b", {}, name), el("small", {}, [m && m.rarity, m && m.pvp_limit && `PvP giới hạn ${m.pvp_limit}/đội`].filter(Boolean).join(" · "))),
              tierBadges(m && m.tier),
            ),
          );
        }),
      ),
    );
  }

  function renderBuy(view, summary) {
    document.title = "Neo Monsters – nên mua gói nào – GiftCode Finder";
    const body = el("div", { class: "neo-body" });
    const controls = el("div", { class: "db-filters" });
    const form = packForm(() => paint());
    const paint = () => {
      form.repaint();
      controls.replaceChildren(filterRow("Chơi chủ yếu", Object.entries(MODES).map(([k, label]) => chip(label, state.mode === k, () => set({ mode: k })))));
      const now = Date.now();
      const rank = (o) => {
        const j = o[state.mode] || {};
        return [VERDICT_ORDER.indexOf(j.verdict || "unranked"), j.tier ? TIERS.indexOf(j.tier) : 99];
      };
      const offers = (data.offers || [])
        .filter((o) => !o.until || Date.parse(o.until) > now)
        .sort((a, b) => rank(a)[0] - rank(b)[0] || rank(a)[1] - rank(b)[1] || String(a.until || "").localeCompare(String(b.until || "")));
      const packs = offers.filter((o) => o.kind === "pack");
      const eggs = offers.filter((o) => o.kind === "egg");
      const mine = readPacks();
      const remove = (id) => {
        savePacks(readPacks().filter((p) => p.id !== id));
        paint();
      };
      fill(
        body,
        form,
        mine.length ? el("h2", { class: "neo-offer-sec" }, "Gói bạn đã chấm") : null,
        mine.length
          ? el("div", { class: "neo-offers" }, mine.map((p) => offerCard(myOffer(p), el("button", { type: "button", class: "chipbtn neo-pack-del", onclick: () => remove(p.id) }, "Xoá gói"))))
          : null,
        el("h2", { class: "neo-offer-sec" }, "Gói mua thẳng bằng gem"),
        packs.length
          ? el("div", { class: "neo-offers" }, packs.map((o) => offerCard(o)))
          : el(
              "p",
              { class: "note" },
              "Chưa có gói chung nào. Gói trong shop chỉ hiện trong game (không trang nào đăng danh sách): dùng ô Tự chấm gói ở trên, hoặc nhập vào mục packs của config/neo.yaml để mọi người cùng thấy.",
            ),
        el("h2", { class: "neo-offer-sec" }, "Special Egg đang chạy (roll)"),
        eggs.length ? el("div", { class: "neo-offers" }, eggs.map((o) => offerCard(o))) : el("p", { class: "empty" }, "Hiện không có Special Egg nào."),
      );
    };
    const set = (change) => {
      Object.assign(state, change);
      paint();
    };
    fill(
      view,
      viewSwitch("buy"),
      head(
        "Neo Monsters · Gói & Special Egg đang bán",
        "Nên mua gói nào?",
        "Các gói mua thẳng bằng gem trong shop và các Special Egg đang chạy (mỗi trứng có 1 Mythic và vài monster kèm theo), xếp theo tier list cộng đồng cho chế độ bạn chơi. Bấm vào monster để xem chi tiết.",
      ),
      el("div", { class: "tft-tools" }, controls),
      body,
      el(
        "p",
        { class: "fineprint" },
        "Cách chấm: theo monster tốt nhất trong gói. Nên mua = Mythic hạng S- trở lên; Cân nhắc = Mythic hạng A–B hoặc Legendary hạng S trở lên; còn lại là Bỏ qua. Với gói mua thẳng, trang đếm thêm số monster “dùng tốt” (Mythic từ B, Legendary từ S-, Super Epic từ S, Epic S+ trở lên) vì mua là nhận đủ cả gói: gói đáng cân nhắc mà có từ 3 con dùng tốt thì thành Nên mua. Tier list xếp mỗi độ hiếm riêng (A mythic ≈ S+ legendary). Special Egg là roll: trang không biết tỉ lệ ra Mythic nên không tính đến. Hãy xem thêm đội bạn đang thiếu gì. Danh sách Special Egg từ ",
        el("a", { href: "https://neo-monsters-warroom.pages.dev/database/", target: "_blank", rel: "noopener" }, "Neo Monsters WarRoom"),
        ".",
      ),
      footer(summary),
    );
    paint();
  }

  function footer(summary) {
    return el(
      "p",
      { class: "fineprint" },
      "Dữ liệu monster từ ",
      el("a", { href: data.wiki, target: "_blank", rel: "noopener" }, "wiki Neo Monsters (Fandom)"),
      " do cộng đồng viết (mô tả kỹ năng bằng tiếng Anh); kỹ năng theo dữ liệu game của mọi monster, cùng ảnh, hệ và chỉ số các monster wiki còn thiếu, từ ",
      el("a", { href: "https://neo-monsters-warroom.pages.dev/", target: "_blank", rel: "noopener" }, "Neo Monsters WarRoom"),
      ". Neo Monsters không có hệ thống giftcode nên trang không có code cho game này.",
      summary && summary.updated_at ? ` Dữ liệu đổi lần cuối ${dateFmt.format(new Date(summary.updated_at))}.` : "",
    );
  }

  // --- The page -----------------------------------------------------------------

  let lastSub = null;
  const scrolls = new Map();

  function render(view, appData, sub, options = {}) {
    document.title = "Neo Monsters – GiftCode Finder";
    view.className = "wrap tftpage neopage";
    const summary = appData.neo;
    if (!summary) {
      view.replaceChildren(head("Neo Monsters", "Chưa có dữ liệu", "Trang sẽ có thông tin monster sau lần quét tới."));
      return;
    }
    if (!data) {
      view.replaceChildren(FX.skeleton("page", 3), FX.skeleton("grid", 14));
      load(summary)
        .then(() => {
          if (location.hash.replace(/^#\/?/, "").startsWith("neo")) render(view, appData, sub, options);
        })
        .catch((error) => {
          view.replaceChildren(el("p", { class: "empty" }, `Không tải được dữ liệu Neo Monsters: ${error.message}. `, el("a", { href: location.href, onclick: () => location.reload() }, "Thử lại")));
        });
      return;
    }
    // Back from a monster page, a list returns where it was (open() noted it).
    const returning = lastSub !== null && lastSub.startsWith("m/") && scrolls.has(sub);
    lastSub = sub;
    if (sub.startsWith("m/")) renderMonster(view, summary, sub.slice(2));
    else {
      cameFromList = false;
      if (sub === "tier-list") renderTier(view, summary);
      else if (sub === "nen-mua") renderBuy(view, summary);
      else renderDex(view, summary);
    }
    if (returning) {
      // Again once the page's fade-in has laid it out.
      const y = scrolls.get(sub);
      requestAnimationFrame(() => window.scrollTo(0, y));
      setTimeout(() => window.scrollTo(0, y), 350);
    }
    else if (!options.keepScroll) window.scrollTo(0, 0);
  }

  // The home page card that leads here.
  function promo(summary) {
    if (!summary) return null;
    return el(
      "a",
      { class: "panel promo", href: "#/neo", "aria-label": "Tra cứu Neo Monsters" },
      el("span", { class: "kicker" }, "Neo Monsters"),
      el("b", { class: "promo-title" }, `Tra cứu ${summary.count.toLocaleString("vi-VN")} monster`),
      el("span", { class: "promo-sub" }, "Chỉ số, kỹ năng, tiến hoá, cách lấy và tier list PvE/PvP của cộng đồng."),
      el("span", { class: "promo-cta" }, "Mở tra cứu →"),
    );
  }

  return { render, promo, load, open };
})();
