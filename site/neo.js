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
  const state = { q: "", element: "all", type: "all", role: "all", rarity: "all", sort: "new", allForms: false, limit: PAGE, mode: "pve", group: "Mythic", shopSec: "limited", shopAll: false };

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
  const fill = (node, ...parts) => node.replaceChildren(...parts.flat(Infinity).filter((p) => p !== null && p !== undefined && p !== false && p !== ""));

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
      el("a", { class: active === "squad" ? "is-on" : "", href: "#/neo/doi-hinh", "aria-current": active === "squad" ? "page" : null }, "Dựng đội"),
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
    for (const [key, members] of byKey) {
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
      const g = { key, forms, variants, rep, members };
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
      m.secret_cost != null && `Cost khi tắt Secret Skill: ${m.secret_cost}`,
      m.pvp_limit && `PvP mùa này: tối đa ${m.pvp_limit} con mỗi đội`,
      ...Object.entries(MODES).map(([mode, label]) => {
        const list = (m.roles || []).filter((r) => roleOf(r)[0] === mode).map((r) => roleName(roleOf(r)[1]));
        return list.length > 0 && `Vai trò ${label}: ${list.join(", ")}`;
      }),
      m.hp_boost && `HP Boost: ${m.hp_boost === "worthy" ? "đáng cân nhắc" : m.hp_boost}`,
      FORM2[m.form2] && `Dạng 2 (1 bản, chưa thức tỉnh): ${FORM2[m.form2]}`,
    ].filter(Boolean);
    return facts.length ? el("p", { class: "neo-facts" }, facts.join(" · ")) : null;
  }

  // A monster just released, typed in from in-game screenshots on the forum until
  // WarRoom has it: where it comes from, its line, and what players said of it.
  function manualParts(m) {
    const src = m.manual.source || {};
    const evo = m.evo || [];
    const reviews = m.manual.reviews || [];
    return [
      el(
        "p",
        { class: "note" },
        "Monster mới, chưa có trong dữ liệu game của Neo Monsters WarRoom và wiki: hệ, cost, chỉ số và kỹ năng chép từ ảnh chụp trong game trên ",
        src.url ? el("a", { href: src.url, target: "_blank", rel: "noopener" }, "diễn đàn ZigZaGame ↗") : "diễn đàn ZigZaGame",
        src.date ? ` (${src.date})` : "",
        m.tier ? ". Tier lấy từ tier list trên diễn đàn." : ". Tier list chưa xếp hạng.",
        " Trang tự chuyển sang dữ liệu game khi WarRoom cập nhật.",
      ),
      evo.length > 1 && el("p", { class: "neo-manual-evo" }, el("b", {}, "Tiến hóa: "), evo.join(" → "), " (chỉ số và kỹ năng ở trên là của dạng cuối)."),
      reviews.length > 0 &&
        el(
          "section",
          { class: "sheet-sec" },
          el("h3", {}, "Người chơi nhận xét (diễn đàn)"),
          el(
            "ul",
            { class: "neo-reviews" },
            reviews.map((r) => el("li", {}, el("b", {}, r.author), ": ", r.text, " ", r.url && el("a", { href: r.url, target: "_blank", rel: "noopener" }, "Bài viết ↗"))),
          ),
          el("p", { class: "fineprint" }, "Ý kiến cá nhân, viết trong ngày đầu monster ra mắt; có thể khác tier list sau này."),
        ),
    ].filter(Boolean);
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
          el("h3", {}, m.stats_from === "WarRoom" ? "Chỉ số (theo Neo Monsters WarRoom)" : m.manual ? "Chỉ số (cấp tối đa, theo ảnh trong game)" : "Chỉ số (cấp tối đa)"),
          bars,
          el("p", { class: "neo-bars-note" }, lv1 ? "Vạch mờ là chỉ số ở cấp 1. " : "", "Thanh đầy = mức của monster mạnh nhất về chỉ số đó."),
        ),
      );
    }
    const team = partnersSection(m);
    if (team) parts.push(team);
    const used = teamsSection(m);
    if (used) parts.push(used);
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
    if (m.manual) parts.push(...manualParts(m));
    else if (!m.page)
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
    if (!m.manual) parts.push(el("p", { class: "fineprint" }, m.page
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
    fill(view, viewSwitch("dex"), el("div", { class: "neo-mtop" }, back, ownedToggle(m)), body, footer(summary));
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
    const named = (m) => fold([m.name, ...(m.aliases || []), ...(m.faction || [])].join(" ")).includes(q);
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
    buy: ["Nên mua", "Mythic hạng S- trở lên ngay với 1 bản, hoặc gói mua thẳng có từ 3 monster dùng tốt"],
    consider: ["Cân nhắc", "Mythic hạng A–B với 1 bản, Mythic chỉ mạnh khi thức tỉnh, hoặc Legendary hạng S trở lên"],
    skip: ["Bỏ qua", "Các monster trong gói đều xếp thấp hơn"],
    unranked: ["Chưa có hạng", "Tier list chưa xếp hạng Mythic của trứng hay monster nào của gói (thường là Mythic mới ra)"],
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

  // A Mythic's 2nd form (evolved, not awakened), as the tier list rates it against the awakened one.
  const FORM2 = { 1: "mạnh gần bằng khi thức tỉnh", 2: "dùng được, yếu hơn khi thức tỉnh một chút", 3: "yếu, phải thức tỉnh (đủ 4 bản) mới mạnh" };

  // An offer gives one copy of a Mythic: its rank as a 2nd form (one lower for form2 2), none for form2 3.
  function oneCopy(m, tier) {
    if ((m.tier_group || m.rarity) !== "Mythic" || !m.form2 || m.form2 === 1) return tier;
    return m.form2 === 2 ? TIERS[Math.min(TIERS.indexOf(tier) + 1, TIERS.length - 1)] : null;
  }

  function verdictOf(m, tier) {
    let rank = TIERS.indexOf(tier);
    const rarity = m.tier_group || m.rarity; // the group the tier list ranks it in
    if (rarity === "Mythic") {
      const one = oneCopy(m, tier);
      if (one === null) return rank <= TIERS.indexOf("S-") ? "consider" : "skip"; // strong only awakened
      rank = TIERS.indexOf(one);
      return rank <= TIERS.indexOf("S-") ? "buy" : rank <= TIERS.indexOf("B") ? "consider" : "skip";
    }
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
    const good = ranked.filter(([x, t]) => {
      const one = oneCopy(x, t);
      return one !== null && TIERS.indexOf(one) <= TIERS.indexOf(GOOD[x.tier_group || x.rarity] || "S+");
    }).length;
    if (bundle && verdict === "consider" && good >= 3) verdict = "buy";
    const mythic = (m.tier_group || m.rarity) === "Mythic" && m.form2;
    return { verdict, best: m.name, tier, good, ...(mythic ? { form2: m.form2 } : {}) };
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
    const egg = /^\S+ Egg\b/.exec(o.title || ""); // "Special Egg", "Festival Egg"
    const kind = { egg: `${egg ? egg[0] : "Special Egg"} (roll)`, pack: "Gói mua thẳng", mine: "Gói bạn tự chấm" }[o.kind];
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
        j.best ? `${why}: ${j.best} hạng ${j.tier} ${MODES[state.mode]}${FORM2[j.form2] ? `, dạng 2 ${FORM2[j.form2]}` : ""}.` : `${why}.`,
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
              el("span", {}, el("b", {}, name), el("small", {}, [m && m.rarity, m && FORM2[m.form2] && `dạng 2 ${FORM2[m.form2]}`, m && m.pvp_limit && `PvP giới hạn ${m.pvp_limit}/đội`].filter(Boolean).join(" · "))),
              tierBadges(m && m.tier),
            ),
          );
        }),
      ),
    );
  }

  // The game's Monster Shop (star tickets), read from in-game screenshots: one tab per
  // section of the shop, the monsters worth their tickets first.
  const SHOP_VERDICTS = { buy: "Nên đổi", consider: "Cân nhắc", skip: "Bỏ qua", unranked: "Chưa có hạng" };
  const SHOP_NOTES = {
    limited: "Mỗi bản 3 vé 7★, đủ 4 bản (12 vé) mới thức tỉnh đủ. Shop bán tới khi đủ bản nên Mythic được chấm theo dạng thức tỉnh.",
    mythic: "Chỉ có trong shop. Mỗi bản 20 vé 6★ (80 vé cho đủ 4 bản).",
    legendary: "Đang giảm 50%. Legendary chỉ cần 1 bản.",
    lower: "Phần lớn chỉ có trong shop; nhiều con tier list không xếp hạng.",
    other: "Monster nguyên liệu và vật phẩm, không chấm theo tier list.",
  };

  function shopBlock(set) {
    const sections = (data.shop && data.shop.sections) || [];
    const sec = sections.find((s) => s.key === state.shopSec) || sections[0];
    if (!sec) return null;
    const rows = sec.items.map((it) => {
      const m = it.name ? findMonster(it.name) : null;
      const tier = it.tier || (m && m.tier);
      const verdict = it[state.mode];
      const rank = bestTier({ tier }, state.mode);
      return { it, m, tier, verdict, rank: rank ? TIERS.indexOf(rank) : 99 };
    });
    if (sec.key !== "other")
      rows.sort((a, b) => VERDICT_ORDER.indexOf(a.verdict || "unranked") - VERDICT_ORDER.indexOf(b.verdict || "unranked") || a.rank - b.rank || a.it.price - b.it.price);
    const worth = rows.filter((r) => r.verdict === "buy" || r.verdict === "consider");
    const shown = sec.key === "other" || state.shopAll ? rows : worth;
    const row = ({ it, m, tier, verdict }) =>
      el(
        "li",
        { class: "neo-shop-row", "data-verdict": verdict || "none" },
        el(
          "button",
          { type: "button", class: "neo-offer-mon", onclick: () => (m ? open(m) : toast(`Chưa có thông tin về ${it.label}`)) },
          avatar(it.label, m && m.img),
          el(
            "span",
            {},
            el("b", {}, it.label, it.shiny ? " (Shiny)" : ""),
            el("small", {}, [it.element, `${it.price} vé ${it.ticket}`, it.shop_only && "Shop Only", it.discount && `giảm ${it.discount}`].filter(Boolean).join(" · ")),
            it.note && el("small", {}, it.note),
          ),
          el("span", { class: "neo-shop-end" }, tierBadges(tier), verdict && el("span", { class: "neo-verdict" }, SHOP_VERDICTS[verdict])),
        ),
      );
    return el(
      "section",
      { class: "panel neo-shop" },
      filterRow("Mục", sections.map((s) => chip(s.title, s === sec, () => set({ shopSec: s.key })))),
      el("p", { class: "neo-offer-why" }, SHOP_NOTES[sec.key] || ""),
      shown.length ? el("ul", { class: "neo-offer-mons" }, shown.map(row)) : el("p", { class: "empty" }, "Không có con nào đáng đổi ở chế độ này."),
      sec.key !== "other" &&
        rows.length > worth.length &&
        el(
          "button",
          { type: "button", class: "chipbtn", onclick: () => set({ shopAll: !state.shopAll }) },
          state.shopAll ? "Chỉ hiện con đáng đổi" : `Hiện cả ${rows.length - worth.length} con còn lại`,
        ),
      (sec.extra || []).length > 0 && el("ul", { class: "neo-from" }, sec.extra.map((x) => el("li", {}, x))),
      el("p", { class: "fineprint" }, `Chép từ màn hình Monster Shop trong game ngày ${String(data.shop.captured_at || "").split("-").reverse().join("/")}; phần này không tự cập nhật.`),
    );
  }

  // The odds of a roll, from the egg screens of the game (LIST, and "!" for the pity rule),
  // read on 24/12/2026: every Special Egg had the same table; a Festival Egg raises Legendary and Super Epic.
  function eggOdds() {
    return el(
      "div",
      { class: "panel neo-odds" },
      el("p", {}, el("b", {}, "Special Egg: "), "Mythic 1% (Mythic nổi bật 0,75%) · Legendary 4% (mỗi Legendary nổi bật 0,708%) · Super Epic 25% (Super Epic nổi bật 2,895%) · Epic 70%."),
      el("p", {}, el("b", {}, "Festival Egg: "), "Mythic 1% (Mythic nổi bật 0,75%) · Legendary 6,1% (mỗi Legendary nổi bật 0,907%) · Super Epic 37,9% (Super Epic nổi bật 3,668%) · Epic 55%."),
      el(
        "p",
        {},
        el("b", {}, "Pity: "),
        "chưa ra Mythic nổi bật thì lần Hatch 10 thứ 30 chắc chắn ra (1.200 gem nếu mỗi lần 40 gem). Hatch 1 không tính; ra Mythic khác không làm mất đếm; đếm riêng từng banner và mất khi banner hết.",
      ),
      el("p", {}, "Mỗi Hatch 10 có khoảng 7% ra ít nhất 1 Mythic nổi bật; trung bình khoảng 12 lần Hatch 10 (khoảng 500 gem) mới ra bản đầu tiên, khoảng 11% số người phải chờ tới Pity."),
      el("p", { class: "fineprint" }, "Theo bảng tỉ lệ (LIST) và luật Pity trong game, xem ngày 24/12/2026."),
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
        el("h2", { class: "neo-offer-sec" }, "Special Egg & Festival Egg đang chạy (roll)"),
        eggOdds(),
        eggs.length ? el("div", { class: "neo-offers" }, eggs.map((o) => offerCard(o))) : el("p", { class: "empty" }, "Hiện không có Special Egg nào."),
        data.shop ? [el("h2", { class: "neo-offer-sec" }, "Monster Shop (đổi bằng vé 6★ / 7★)"), shopBlock(set)] : null,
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
        "Neo Monsters · Gói, Special Egg & Monster Shop",
        "Nên mua gói nào?",
        "Các gói mua thẳng bằng gem trong shop, các Special Egg đang chạy (mỗi trứng có 1 Mythic và vài monster kèm theo) và Monster Shop đổi bằng vé, xếp theo tier list cộng đồng cho chế độ bạn chơi. Bấm vào monster để xem chi tiết.",
      ),
      el("div", { class: "tft-tools" }, controls),
      body,
      el(
        "p",
        { class: "fineprint" },
        "Cách chấm: theo monster tốt nhất trong gói. Mỗi lần mua chỉ có 1 bản Mythic (cần 4 bản mới thức tỉnh đủ), nên Mythic được chấm theo dạng 2 như tier list đánh giá. Nên mua = Mythic hạng S- trở lên với 1 bản; Cân nhắc = Mythic hạng A–B với 1 bản, Mythic chỉ mạnh khi thức tỉnh, hoặc Legendary hạng S trở lên; còn lại là Bỏ qua. Gói mua thẳng có từ 3 monster dùng tốt thì thành Nên mua. Tier list xếp mỗi độ hiếm riêng (A mythic ≈ S+ legendary). Trứng là roll: nhãn chấm theo monster tốt nhất, không tính tỉ lệ ra (tỉ lệ ghi ở mục trứng). Monster Shop: Nên đổi = Mythic hạng S- trở lên, Legendary hoặc Super Epic S+; Cân nhắc = Mythic A–B, Legendary S và S-, Super Epic S, Epic S+. Danh sách Special Egg từ ",
        el("a", { href: "https://neo-monsters-warroom.pages.dev/database/", target: "_blank", rel: "noopener" }, "Neo Monsters WarRoom"),
        ".",
      ),
      footer(summary),
    );
    paint();
  }

  // --- Squad builder ------------------------------------------------------------
  // A squad is 16 monsters; in PvP their cost adds up to 206 at most, and the
  // season's Limited / Semi-Limited lists allow 1 / 2 of theirs. A monster's
  // value is its tier-list rank in the mode, across rarities (WarRoom's ladder:
  // a Mythic A is about a Legendary S+). Its skills name the partners it needs
  // (read from the game's skill texts): missing a required one leaves it 30% of
  // its value, as the players say such a monster loses 60-80% of its power.

  const SQUAD_SIZE = 16;
  const COST_CAP = 206;
  const OWNED = "neo-owned";
  const squad = { mode: "pvp", pool: "all", cores: [], element: "all", faction: "all", count: 3 };
  const EXCLUDED = "neo-excluded"; // monsters left out of every suggestion
  const readSet = (key) => {
    try {
      const list = JSON.parse(localStorage.getItem(key) || "[]");
      return new Set(Array.isArray(list) ? list : []);
    } catch {
      return new Set();
    }
  };
  const saveSet = (key, set) => {
    try {
      localStorage.setItem(key, JSON.stringify([...set]));
    } catch {
      toast("Trình duyệt không cho lưu danh sách này.");
    }
  };

  const readOwned = () => {
    try {
      const list = JSON.parse(localStorage.getItem(OWNED) || "[]");
      return new Set(Array.isArray(list) ? list : []);
    } catch {
      return new Set();
    }
  };
  const saveOwned = (set) => {
    try {
      localStorage.setItem(OWNED, JSON.stringify([...set]));
    } catch {
      toast("Trình duyệt không cho lưu danh sách này.");
    }
  };
  const lineKeyOf = (m) => (groupOf.get(m) || { key: m.name }).key;

  // "I have it" on the monster page: a line counts as owned whatever its form.
  function ownedToggle(m) {
    const key = lineKeyOf(m);
    const button = el("button", { type: "button", class: "chipbtn neo-own" });
    const paint = () => {
      const on = readOwned().has(key);
      button.textContent = on ? "✓ Đã có" : "+ Đánh dấu đã có";
      button.classList.toggle("is-on", on);
      button.setAttribute("aria-pressed", String(on));
    };
    button.addEventListener("click", () => {
      const owned = readOwned();
      if (owned.has(key)) owned.delete(key);
      else owned.add(key);
      saveOwned(owned);
      paint();
    });
    paint();
    return button;
  }

  let ladderIndex = null;
  function rankValue(m, mode) {
    if (!ladderIndex) {
      ladderIndex = new Map();
      (data.ladder || []).forEach((labels, i) => labels.forEach((label) => ladderIndex.set(label, i)));
    }
    const tier = bestTier(m, mode);
    const rarity = m.tier_group || m.rarity;
    if (!tier) return rarity === "Mythic" ? 8 : rarity === "Legendary" ? 5 : 1; // not ranked yet
    const i = ladderIndex.get(`${rarity} ${tier}`);
    return i == null ? 2 : ((data.ladder || []).length - i) * 2 + 4;
  }

  const lineName = (line) => {
    const g = groups.find((x) => x.key === `l:${line}`);
    return g ? g.rep.name : line;
  };
  // The tier list's combos ("Demontoad - with Novadrake") as needs too.
  let comboNeeds = null;
  function needsOf(m) {
    if (!comboNeeds) {
      comboNeeds = new Map();
      for (const c of (data.tiers && data.tiers.combos) || []) {
        const who = findMonster(c.monster);
        if (!who || !who.line) continue;
        for (const partner of c.with) {
          const p = findMonster(partner);
          if (p && p.line) {
            if (!comboNeeds.has(who.line)) comboNeeds.set(who.line, []);
            comboNeeds.get(who.line).push(["line", p.line, "boost", "Combo theo tier list"]);
          }
        }
      }
    }
    return [...((data.synergy || {})[m.arch] || []).filter((n) => n[0] !== "makes"), ...(comboNeeds.get(m.line) || [])];
  }
  // The monsters its skills bring in themselves ("leaving 1 Vanillawhelp in its place").
  const makesOf = (m) => ((data.synergy || {})[m.arch] || []).filter((n) => n[0] === "makes").map((n) => n[1]);

  function needText(need, m) {
    const [kind, target] = need;
    if (kind === "line") return lineName(target);
    if (kind === "faction") return `phe ${target}`;
    if (kind === "type") return `loài ${target}`;
    if (kind === "element") return target === "same" ? `đồng minh cùng hệ ${m.element || ""}`.trim() : `monster hệ ${target}`;
    return target;
  }

  // What a team holds, counted: lines, factions, types, elements. Kept up to
  // date while the builder tries monsters, so a try costs no pass over the team.
  function teamStats(team) {
    const stats = { line: new Map(), faction: new Map(), type: new Map(), element: new Map(), makes: new Map() };
    for (const m of team) countIn(stats, m, 1);
    return stats;
  }
  function countIn(stats, m, by) {
    const bump = (map, key) => key && map.set(key, (map.get(key) || 0) + by);
    bump(stats.line, m.line);
    bump(stats.element, m.element);
    for (const f of m.faction || []) bump(stats.faction, f);
    for (const t of m.type || []) bump(stats.type, t);
    for (const line of makesOf(m)) bump(stats.makes, line);
  }
  const has = (m, kind, key) => (kind === "line" ? m.line === key : kind === "element" ? m.element === key : (m[kind] || []).includes(key));

  // How far the team meets a need, 0 to 1: a faction or a LINK skill wants a few
  // allies (1 of the faction is 0.6, 2 or more is all of it).
  function needLevel(need, m, stats) {
    const [kind, target] = need;
    const key = kind === "element" && target === "same" ? m.element : target;
    const count = (stats[kind] ? stats[kind].get(key) || 0 : 2) - (stats[kind] && has(m, kind, key) ? 1 : 0); // the others
    // A partner some member (itself included) brings in by a skill is there too.
    if (kind === "line") return count > 0 || (stats.makes.get(target) || 0) > 0 ? 1 : 0;
    if (kind === "type" || (kind === "element" && target !== "same")) return count > 0 ? 1 : 0;
    return count >= 2 ? 1 : count === 1 ? 0.6 : 0;
  }
  const needMet = (need, m, stats) => needLevel(need, m, stats) >= 1;

  const distinct = (needs) => [...new Map(needs.map((n) => [`${n[0]}:${n[1]}`, n])).values()];
  const needCache = new Map();
  function splitNeeds(m) {
    if (!needCache.has(m)) {
      const needs = needsOf(m);
      const required = distinct(needs.filter((n) => n[2] === "required"));
      needCache.set(m, { required, boosts: distinct(needs.filter((n) => n[2] !== "required" && !required.some((r) => r[0] === n[0] && r[1] === n[1]))) });
    }
    return needCache.get(m);
  }
  // --- Learning from the squads players use ---
  // How often each line is in a real squad of the mode, and how often two lines
  // are in one together. A monster players use gets a little more value; one that
  // sits in a squad with the monsters players put it with gets more again.
  const LEARN = { use: 0.6, pair: 0.12, pairCap: 0.6 };
  let learned = null;
  function learnFrom(skip = null) {
    learned = { pvp: { use: new Map(), pair: new Map(), most: 1 }, pve: { use: new Map(), pair: new Map(), most: 1 } };
    for (const t of playerTeams()) {
      if (t === skip || (skip && t.url === skip.url && t.note === skip.note && t.monsters.join() === skip.monsters.join())) continue;
      const lines = [...new Set(t.members.map((m) => m.line).filter(Boolean))];
      for (const mode of t.mode ? [t.mode] : ["pvp", "pve"]) {
        const L = learned[mode];
        for (const a of lines) {
          L.use.set(a, (L.use.get(a) || 0) + 1);
          L.most = Math.max(L.most, L.use.get(a));
          for (const b of lines) if (a !== b) {
            if (!L.pair.has(a)) L.pair.set(a, new Map());
            L.pair.get(a).set(b, (L.pair.get(a).get(b) || 0) + 1);
          }
        }
      }
    }
  }
  function learnedFactor(m, stats, mode) {
    if (!learned) learnFrom();
    const L = learned[mode];
    if (!L || !m.line) return 1;
    let factor = 1 + LEARN.use * ((L.use.get(m.line) || 0) / L.most);
    const partners = L.pair.get(m.line);
    if (partners) {
      let together = 0;
      for (const [line, n] of partners) if (stats.line.get(line)) together += n;
      factor *= 1 + Math.min(LEARN.pairCap, LEARN.pair * together);
    }
    return factor;
  }

  function strength(m, stats, mode) {
    const { required, boosts } = splitNeeds(m);
    let factor = 1;
    if (required.length) factor = 0.3 + 0.7 * (required.reduce((sum, n) => sum + needLevel(n, m, stats), 0) / required.length);
    if (boosts.length) factor *= 1 + Math.min(0.3, 0.1 * boosts.reduce((sum, n) => sum + needLevel(n, m, stats), 0));
    return rankValue(m, mode) * factor * learnedFactor(m, stats, mode);
  }
  const teamScore = (team, stats, mode) => team.reduce((sum, m) => sum + strength(m, stats, mode), 0);

  // The monsters to pick from: each line's final form, ranked or of a ranked rarity.
  function squadPool(mode) {
    const owned = readOwned();
    const excluded = readSet(EXCLUDED);
    const out = [];
    for (const g of groups) {
      const m = g.forms.find((f) => f.final) || g.rep;
      if (!m || m.cost == null || kindOf(m)) continue;
      if (!m.tier && !TIER_GROUPS.includes(m.tier_group || m.rarity)) continue;
      if (squad.pool === "mine" && !owned.has(g.key)) continue;
      if (excluded.has(g.key)) continue;
      out.push(m);
    }
    return out.sort((a, b) => rankValue(b, mode) - rankValue(a, mode));
  }

  // avoid: monsters an earlier suggestion used, worth a little less here so the suggestions differ.
  // prefer: a weight per monster (the faction or element the suggestions are filtered by).
  function buildSquad(cores, mode, pool, avoid = new Set(), prefer = () => 1) {
    const team = [...new Set(cores)];
    const used = new Set(team.map(lineKeyOf));
    const stats = teamStats(team);
    const cap = mode === "pvp" ? COST_CAP : Infinity;
    const byLine = new Map(pool.filter((m) => m.line).map((m) => [m.line, m]));
    const costOf = (list) => list.reduce((sum, m) => sum + (m.cost || 0), 0);
    let cost = costOf(team);
    const lists = {};
    for (const m of team) if (m.pvp_list) lists[m.pvp_list] = (lists[m.pvp_list] || 0) + 1;
    const fits = (extra) => {
      if (cost + costOf(extra) > cap) return false;
      if (mode !== "pvp") return true;
      const count = { ...lists };
      for (const m of extra) if (m.pvp_list) count[m.pvp_list] = (count[m.pvp_list] || 0) + 1;
      return Object.entries(count).every(([list, n]) => n <= ((data.season || {})[list] ?? 99));
    };
    const join = (m) => {
      team.push(m);
      used.add(lineKeyOf(m));
      countIn(stats, m, 1);
      cost += m.cost || 0;
      if (m.pvp_list) lists[m.pvp_list] = (lists[m.pvp_list] || 0) + 1;
    };
    // What a monster needs to work: the monster a skill names, the best of a faction.
    const partnersFor = (m) =>
      splitNeeds(m)
        .required.filter((n) => needLevel(n, m, stats) === 0)
        .map((n) => (n[0] === "line" ? byLine.get(n[1]) : n[0] === "faction" ? pool.find((x) => x !== m && (x.faction || []).includes(n[1]) && !used.has(lineKeyOf(x))) : null))
        .filter((x) => x && x !== m && !used.has(lineKeyOf(x)));
    // The cores' partners first, then the strongest additions.
    for (const core of [...team]) for (const p of partnersFor(core)) if (team.length < SQUAD_SIZE && fits([p])) join(p);
    const shortlist = pool.slice(0, 220);
    while (team.length < SQUAD_SIZE) {
      const base = teamScore(team, stats, mode);
      // The cost left is shared by the slots left: a monster dearer than its share must be worth it.
      const share = mode === "pvp" ? (cap - cost) / (SQUAD_SIZE - team.length) : Infinity;
      let pick = null;
      let gain = 0;
      for (const c of shortlist) {
        if (used.has(lineKeyOf(c))) continue;
        countIn(stats, c, 1);
        const add = [c, ...new Set(partnersFor(c))].slice(0, SQUAD_SIZE - team.length);
        for (const p of add.slice(1)) countIn(stats, p, 1);
        if (fits(add)) {
          const per = costOf(add) / add.length;
          let g = (teamScore(team, stats, mode) + teamScore(add, stats, mode) - base) / add.length;
          if (per > share) g *= share / per;
          if (add.some((m) => avoid.has(lineKeyOf(m)))) g *= 0.8;
          g *= add.reduce((sum, m) => sum + prefer(m), 0) / add.length;
          if (g > gain) {
            gain = g;
            pick = add;
          }
        }
        for (const m of add) countIn(stats, m, -1);
      }
      if (!pick) break;
      pick.forEach(join);
    }
    return team;
  }

  // WarRoom's Squad Builder opens a squad from its link: {"v":1,"n":name,"s":[[game ID, 0], ...]}.
  function warroomLink(name, team) {
    const json = JSON.stringify({ v: 1, n: name.slice(0, 60), s: team.filter((m) => m.gid).map((m) => [m.gid, 0]) });
    const bytes = new TextEncoder().encode(json);
    let binary = "";
    for (const b of bytes) binary += String.fromCharCode(b);
    return `https://neo-monsters-warroom.pages.dev/#squad=${btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "")}`;
  }

  // Whether a squad keeps the rules: cost and, in PvP, the season's lists.
  function squadFits(team, mode) {
    if (mode !== "pvp") return true;
    if (team.reduce((sum, m) => sum + (m.cost || 0), 0) > COST_CAP) return false;
    const count = {};
    for (const m of team) if (m.pvp_list) count[m.pvp_list] = (count[m.pvp_list] || 0) + 1;
    return Object.entries(count).every(([list, n]) => n <= ((data.season || {})[list] ?? 99));
  }

  // --- Squads players use (kept by hand from the ZigZaGame forum) ---

  const MODE_LABEL = { pvp: "PvP", pve: "PvE" };
  // The squads, their names as monsters; a squad "has" a monster when it holds any form of its line.
  function playerTeams() {
    return (data.teams || [])
      .map((t) => ({ ...t, members: t.monsters.map((n) => byName.get(n.toLowerCase())).filter(Boolean) }))
      .filter((t) => t.members.length >= 8);
  }
  const teamHas = (t, m) => t.members.some((x) => lineKeyOf(x) === lineKeyOf(m));
  const dayFmt = (iso) => (iso ? dateFmt.format(new Date(iso)) : "");

  function sourceLine(t) {
    return el(
      "p",
      { class: "neo-team-src" },
      t.mode ? el("span", { class: "neo-tier" }, MODE_LABEL[t.mode] || t.mode) : null,
      ` ${t.author || "?"} · ${dayFmt(t.date)} · `,
      el("a", { href: t.url, target: "_blank", rel: "noopener" }, "bài gốc ↗"),
      t.note ? el("span", { class: "neo-team-note", title: t.note }, ` “${t.note.length > 120 ? `${t.note.slice(0, 120)}…` : t.note}”`) : null,
    );
  }

  // On the monster page: the squads with it, as small grids.
  function teamsSection(m) {
    const teams = playerTeams().filter((t) => teamHas(t, m));
    if (!teams.length) return null;
    const box = el("section", { class: "sheet-sec" });
    let shown = 3;
    const paint = () =>
      fill(
        box,
        el("h3", {}, `Đội người chơi dùng (${teams.length})`),
        el("p", { class: "neo-offer-why" }, "Đội có con này mà người chơi đăng trên diễn đàn ZigZaGame (đã nhận diện từ ảnh chụp màn hình đội)."),
        teams.slice(0, shown).map((t) =>
          el(
            "div",
            { class: "neo-team-mini" },
            sourceLine(t),
            el(
              "div",
              { class: "neo-mini-slots" },
              t.members.map((x) => el("a", { class: `neo-mini-slot${lineKeyOf(x) === lineKeyOf(m) ? " is-on" : ""}`, href: monsterHash(x), title: x.name, onclick: () => (cameFromList = true) }, avatar(x.name, x.img))),
            ),
          ),
        ),
        teams.length > shown ? el("button", { type: "button", class: "btn", onclick: () => ((shown += 5), paint()) }, `Xem thêm ${teams.length - shown} đội`) : null,
      );
    paint();
    return box;
  }

  // A squad as a grid of 16 slots, as the game shows it. A tap on a slot opens
  // its details: why it is there, what it lacks, and the monsters that could
  // take its place within the rules. Locked slots stay when the rest is refilled.
  // more: monsters you do not have yet that would complete this squad best.
  function teamCard(initial, opts) {
    const { title, mode, cores = [], more = [], source = null } = opts;
    let team = [...initial];
    const locked = new Set(cores.map(lineKeyOf));
    let selected = null;
    const box = el("article", { class: "panel neo-squad" });
    const rolesOf = (stats) => {
      const role = new Map();
      for (const m of team)
        for (const n of splitNeeds(m).required)
          if (n[0] === "line" && needMet(n, m, stats)) for (const x of team) if (x.line === n[1] && !role.has(x)) role.set(x, `đi kèm ${m.name}`);
      return role;
    };
    const alternatives = (m) => {
      const pool = squadPool(mode);
      const stats = teamStats(team);
      const base = teamScore(team, stats, mode);
      const out = [];
      for (const c of pool.slice(0, 260)) {
        if (team.some((x) => lineKeyOf(x) === lineKeyOf(c))) continue;
        const next = team.map((x) => (x === m ? c : x));
        if (!squadFits(next, mode)) continue;
        const s2 = teamStats(next);
        out.push({ c, gain: teamScore(next, s2, mode) - base });
      }
      return out.sort((a, b) => b.gain - a.gain).slice(0, 6);
    };
    const refill = () => {
      const keep = team.filter((m) => locked.has(lineKeyOf(m)));
      team = buildSquad(keep, mode, squadPool(mode).filter((m) => !keep.includes(m)));
      selected = null;
      paint();
    };
    const paint = () => {
      const stats = teamStats(team);
      const cost = team.reduce((sum, m) => sum + (m.cost || 0), 0);
      const role = rolesOf(stats);
      const missing = [];
      for (const m of team) for (const n of splitNeeds(m).required) if (!needMet(n, m, stats)) missing.push(`${m.name} thiếu ${needText(n, m)}`);
      const slot = (m) => {
        const unmet = splitNeeds(m).required.some((n) => !needMet(n, m, stats));
        const tier = m.tier && (m.tier[mode] || m.tier[`${mode}_secret`]);
        return el(
          "button",
          {
            type: "button",
            class: `neo-slot${unmet ? " is-warn" : ""}${selected === m ? " is-on" : ""}${locked.has(lineKeyOf(m)) ? " is-locked" : ""}`,
            title: unmet ? `${m.name}: thiếu đồng đội bắt buộc` : m.name,
            "aria-pressed": String(selected === m),
            onclick: () => {
              selected = selected === m ? null : m;
              paint();
            },
          },
          avatar(m.name, m.img),
          el("b", {}, m.name),
          el("small", {}, `Cost ${m.cost ?? "?"}`, tier ? el("span", { class: "neo-tier", "data-tier": tier.replace("+", "p").replace("-", "m") }, tier) : null),
          locked.has(lineKeyOf(m)) ? el("i", { class: "neo-slot-mark", "aria-label": "Đã khoá" }, "🔒") : role.has(m) ? el("i", { class: "neo-slot-mark is-link", title: role.get(m) }, "🔗") : null,
        );
      };
      const empty = Array.from({ length: Math.max(0, SQUAD_SIZE - team.length) }, () => el("div", { class: "neo-slot is-empty" }, "Trống"));
      let detail = null;
      if (selected && team.includes(selected)) {
        const m = selected;
        const notes = [];
        if (cores.includes(m)) notes.push("Chủ lực.");
        if (role.has(m)) notes.push(`${role.get(m)[0].toUpperCase()}${role.get(m).slice(1)}.`);
        const met = distinct(needsOf(m)).filter((n) => needMet(n, m, stats));
        const unmet = splitNeeds(m).required.filter((n) => !needMet(n, m, stats));
        if (met.length) notes.push(`Hợp với ${met.slice(0, 4).map((n) => needText(n, m)).join(", ")}.`);
        const key = lineKeyOf(m);
        detail = el(
          "div",
          { class: "neo-slot-detail" },
          el("div", { class: "neo-slot-head" }, avatar(m.name, m.img), el("div", {}, el("b", {}, m.name), el("small", {}, [m.rarity, m.element, `Cost ${m.cost}`, m.pvp_list && mode === "pvp" ? (m.pvp_list === "limited" ? "Limited" : "Semi-Limited") : ""].filter(Boolean).join(" · ")), tierBadges(m.tier))),
          notes.length ? el("p", { class: "neo-offer-why" }, notes.join(" ")) : null,
          unmet.length ? el("p", { class: "neo-squad-warn" }, `Thiếu ${unmet.map((n) => needText(n, m)).join(", ")}: kỹ năng cần chúng không dùng được.`) : null,
          el(
            "div",
            { class: "neo-squad-actions" },
            el("button", { type: "button", class: "chipbtn", onclick: () => open(m) }, "Xem trang"),
            el("button", { type: "button", class: `chipbtn${locked.has(key) ? " is-on" : ""}`, onclick: () => (locked.has(key) ? locked.delete(key) : locked.add(key), paint()) }, locked.has(key) ? "🔒 Bỏ khoá" : "Khoá con này"),
            el("button", { type: "button", class: "chipbtn", onclick: () => ((team = team.filter((x) => x !== m)), (selected = null), paint()) }, "Bỏ khỏi đội"),
            el(
              "button",
              {
                type: "button",
                class: "chipbtn",
                title: "Không gợi ý con này nữa (bỏ loại ở phần Đang loại)",
                onclick: () => {
                  const excluded = readSet(EXCLUDED);
                  excluded.add(key);
                  saveSet(EXCLUDED, excluded);
                  locked.delete(key);
                  team = team.filter((x) => x !== m);
                  refill();
                  if (opts.onExclude) opts.onExclude();
                },
              },
              "Loại khỏi gợi ý",
            ),
          ),
          el("p", { class: "neo-offer-why" }, "Đổi bằng con khác (hợp luật, xếp theo mức đội mạnh lên):"),
          el(
            "div",
            { class: "neo-alts" },
            alternatives(m).map(({ c, gain }) =>
              el(
                "button",
                {
                  type: "button",
                  class: "mini neo-alt",
                  onclick: () => {
                    team = team.map((x) => (x === m ? c : x));
                    selected = c;
                    paint();
                  },
                },
                avatar(c.name, c.img),
                el("span", {}, el("b", {}, c.name), el("small", {}, `${gain >= 0 ? "+" : ""}${gain.toFixed(1)} điểm · Cost ${c.cost}`)),
              ),
            ),
          ),
        );
      }
      const text = [`${title} (${MODES[mode]}, cost ${cost}${mode === "pvp" ? `/${COST_CAP}` : ""})`, ...team.map((m, i) => `${i + 1}. ${m.name} (${m.cost})`)].join("\n");
      fill(
        box,
        el(
          "header",
          { class: "neo-offer-head" },
          el(
            "div",
            {},
            el(
              "small",
              {},
              source
                ? `${team.length} monster · cost gốc ${cost} (trong game thấp hơn khi tắt Secret Skill)`
                : `${team.length}/${SQUAD_SIZE} monster · cost ${cost}${mode === "pvp" ? ` / ${COST_CAP}` : ""} · ${Math.round(teamScore(team, stats, mode))} điểm`,
            ),
            el("h3", {}, title),
          ),
        ),
        source ? sourceLine(source) : null,
        source ? null : missing.length ? el("p", { class: "neo-squad-warn" }, `Chưa đủ đồng đội bắt buộc: ${missing.slice(0, 4).join("; ")}.`) : el("p", { class: "neo-offer-why" }, "Mọi đồng đội bắt buộc đều có trong đội. Bấm vào một ô để xem lý do, đổi con khác hoặc khoá."),
        el("div", { class: "neo-slots" }, team.map(slot), empty),
        detail,
        more.length
          ? el(
              "div",
              { class: "neo-squad-more" },
              el("p", { class: "neo-offer-why" }, `Nên kiếm thêm (đội đủ ${SQUAD_SIZE} con mạnh nhất từ những con bạn có):`),
              el("div", { class: "neo-evo" }, more.map((x) => el("a", { class: "mini", href: monsterHash(x), onclick: () => (cameFromList = true) }, avatar(x.name, x.img), el("span", {}, x.name)))),
            )
          : null,
        el(
          "div",
          { class: "neo-squad-actions" },
          source && !locked.size ? null : el("button", { type: "button", class: "btn", onclick: refill }, locked.size ? "Điền lại phần chưa khoá" : "Dựng lại"),
          el("a", { class: "btn", href: warroomLink(title, team), target: "_blank", rel: "noopener" }, "Mở trong WarRoom ↗"),
          el("button", { type: "button", class: "btn", onclick: () => navigator.clipboard.writeText(text).then(() => toast("Đã chép danh sách đội.")).catch(() => toast("Không chép được.")) }, "Chép danh sách"),
        ),
      );
    };
    paint();
    return box;
  }

  // A box to pick monsters by name (suggested as you type).
  function namePicker(placeholder, onPick) {
    const id = `neo-pick-${Math.random().toString(36).slice(2, 8)}`;
    const list = el("datalist", { id }, groups.filter((g) => !kindOf(g.rep)).map((g) => el("option", { value: g.rep.name })));
    const input = el("input", { class: "search", list: id, placeholder, "aria-label": placeholder, autocomplete: "off" });
    const pick = () => {
      const m = findMonster(input.value.trim());
      if (!input.value.trim()) return;
      if (!m) return toast(`Không tìm thấy monster “${input.value.trim()}”.`);
      const g = groupOf.get(m);
      onPick((g && (g.forms.find((f) => f.final) || g.rep)) || m);
      input.value = "";
    };
    input.addEventListener("keydown", (e) => e.key === "Enter" && (e.preventDefault(), pick()));
    input.addEventListener("change", () => findMonster(input.value.trim()) && pick());
    return el("div", { class: "tools-row" }, input, el("button", { type: "button", class: "btn", onclick: pick }, "Thêm"), list);
  }

  // Suggested squads are built once per setting; "more" adds to them, and edits made in a card stay.
  let suggestions = null;

  function renderSquad(view, summary) {
    document.title = "Neo Monsters – dựng đội hình – GiftCode Finder";
    const controls = el("div", { class: "db-filters" });
    const ownedBox = el("details", { class: "panel neo-owned" });
    const coreBox = el("section", { class: "panel neo-pack-form" });
    const body = el("div", { class: "neo-body" });
    let coreCard = null;
    let coreKey = "";
    let realCards = null;
    let realKey = "";
    let realShown = 3;
    const paint = () => {
      const owned = readOwned();
      const excluded = readSet(EXCLUDED);
      if (squad.pool === "mine" && !owned.size) squad.pool = "all";
      const pool = squadPool(squad.mode);
      // The factions with a few monsters in the pool can lead suggestions.
      const factionCount = new Map();
      for (const m of pool) for (const f of m.faction || []) factionCount.set(f, (factionCount.get(f) || 0) + 1);
      const factions = [...factionCount].filter(([, n]) => n >= 3).map(([f]) => f).sort();
      if (squad.faction !== "all" && !factions.includes(squad.faction)) squad.faction = "all";
      controls.replaceChildren(
        filterRow("Chế độ", Object.entries(MODES).reverse().map(([k, label]) => chip(label, squad.mode === k, () => set({ mode: k })))),
        filterRow("Monster", [chip("Toàn bộ game", squad.pool === "all", () => set({ pool: "all" })), chip(`Chỉ con tôi có (${owned.size})`, squad.pool === "mine", () => (owned.size ? set({ pool: "mine" }) : toast("Đánh dấu vài monster đã có trước đã.")))]),
        filterRow("Hệ", [chip("Tất cả", squad.element === "all", () => set({ element: "all" })), ...Object.entries(ELEMENTS).map(([k, [label, color]]) => chip(label, squad.element === k, () => set({ element: k }), el("i", { class: "tier-dot", style: `background:${color}` })))]),
        factions.length ? filterRow("Phe", [chip("Tất cả", squad.faction === "all", () => set({ faction: "all" })), ...factions.map((f) => chip(f, squad.faction === f, () => set({ faction: f })))]) : null,
      );
      const ownedMonsters = groups.filter((g) => owned.has(g.key)).map((g) => g.rep);
      const bulk = el("textarea", { class: "search neo-bulk", rows: 3, placeholder: "Dán cả danh sách: mỗi dòng hoặc mỗi dấu phẩy một con (vd. Thalazaar, Abyssoldier Myst, Vanillawhelp)", "aria-label": "Dán danh sách monster đã có" });
      fill(
        ownedBox,
        el("summary", {}, `Monster của tôi (${owned.size})`),
        el("p", { class: "neo-offer-why" }, "Đánh dấu các con bạn có (cả dòng tiến hoá tính là một, tên dạng nào cũng được). Lưu trên máy này; cũng đánh dấu được ở trang chi tiết monster."),
        namePicker("Gõ tên monster bạn có rồi Enter…", (m) => {
          owned.add(lineKeyOf(m));
          saveOwned(owned);
          paint();
        }),
        bulk,
        el(
          "div",
          { class: "neo-squad-actions" },
          el(
            "button",
            {
              type: "button",
              class: "btn",
              onclick: () => {
                const names = bulk.value.split(/[\n,;]+/).map((x) => x.replace(/^\s*\d+[.)]\s*/, "").replace(/\(\d+\)\s*$/, "").trim()).filter(Boolean);
                const lost = [];
                let added = 0;
                for (const name of names) {
                  const m = findMonster(name);
                  if (!m) lost.push(name);
                  else if (!owned.has(lineKeyOf(m))) (owned.add(lineKeyOf(m)), added++);
                }
                saveOwned(owned);
                toast(`Đã thêm ${added} con.${lost.length ? ` Không tìm thấy: ${lost.slice(0, 5).join(", ")}${lost.length > 5 ? "…" : ""}` : ""}`);
                paint();
              },
            },
            "Thêm cả danh sách",
          ),
          el("button", { type: "button", class: "btn", onclick: () => navigator.clipboard.writeText(ownedMonsters.map((m) => m.name).join(", ")).then(() => toast("Đã chép danh sách: dán vào ô này ở máy khác để chuyển.")).catch(() => toast("Không chép được.")) }, "Chép danh sách của tôi"),
          owned.size ? el("button", { type: "button", class: "btn", onclick: () => confirm("Xoá hết danh sách monster đã có?") && (saveOwned(new Set()), paint()) }, "Xoá hết") : null,
        ),
        el(
          "div",
          { class: "neo-pack-chips" },
          ownedMonsters.map((m) =>
            el("button", { type: "button", class: "chipbtn", title: "Bỏ khỏi danh sách", onclick: () => {
              owned.delete(lineKeyOf(m));
              saveOwned(owned);
              paint();
            } }, m.name, " ×"),
          ),
        ),
      );
      fill(
        coreBox,
        el("h2", { class: "neo-offer-sec" }, "Tự dựng từ con chủ lực"),
        el("p", { class: "neo-offer-why" }, "Chọn 1–3 con bạn muốn dùng: trang thêm đồng đội bắt buộc của chúng (con mà kỹ năng cần, thiếu là mất phần lớn sức mạnh), rồi điền đủ 16 con theo tier, cost và độ hợp nhau."),
        namePicker("Gõ tên con chủ lực rồi Enter…", (m) => {
          if (!squad.cores.includes(m)) squad.cores = [...squad.cores, m].slice(-3);
          paint();
        }),
        el("div", { class: "neo-pack-chips" }, squad.cores.map((m) => el("button", { type: "button", class: "chipbtn", onclick: () => set({ cores: squad.cores.filter((x) => x !== m) }) }, m.name, " ×"))),
        excluded.size
          ? el(
              "div",
              { class: "neo-pack-chips" },
              el("small", { class: "neo-offer-why" }, "Đang loại khỏi gợi ý:"),
              [...excluded].map((key) => {
                const g = groups.find((x) => x.key === key);
                return el("button", { type: "button", class: "chipbtn", title: "Bỏ loại", onclick: () => {
                  excluded.delete(key);
                  saveSet(EXCLUDED, excluded);
                  suggestions = null;
                  paint();
                } }, g ? g.rep.name : key, " ×");
              }),
            )
          : null,
      );
      // With your own monsters, what the whole game would add to the squad.
      const moreFor = (team) => {
        if (squad.pool !== "mine" || team.length >= SQUAD_SIZE) return [];
        const keep = squad.pool;
        squad.pool = "all";
        const all = squadPool(squad.mode);
        squad.pool = keep;
        return buildSquad(team, squad.mode, all.filter((m) => !team.includes(m))).slice(team.length, team.length + 6);
      };
      const parts = [];
      // Squads players use first: those with the chosen monsters, in the chosen mode.
      const real = playerTeams().filter((t) => (!t.mode || t.mode === squad.mode) && squad.cores.every((c) => teamHas(t, c)));
      if (!realCards || realKey !== `${squad.mode}|${squad.cores.map(lineKeyOf).join("+")}`) {
        realKey = `${squad.mode}|${squad.cores.map(lineKeyOf).join("+")}`;
        realCards = real.map((t) =>
          teamCard(t.members, { title: `Đội của ${t.author || "người chơi"}`, mode: squad.mode, cores: squad.cores.filter((c) => t.members.includes(c)), source: t }),
        );
        realShown = 3;
      }
      parts.push(
        el("h2", { class: "neo-offer-sec" }, `Đội người chơi dùng${squad.cores.length ? ` có ${squad.cores.map((m) => m.name).join(" + ")}` : ""} (${real.length})`),
        real.length
          ? [el("p", { class: "neo-offer-why" }, "Đội thật người chơi đăng trên diễn đàn ZigZaGame, nhận diện từ ảnh chụp màn hình đội. Bấm vào ô để xem từng con hoặc đổi thử."), el("div", { class: "neo-squads" }, realCards.slice(0, realShown))]
          : el("p", { class: "empty" }, squad.cores.length ? "Chưa có đội người chơi nào có các con này; xem gợi ý tự động bên dưới." : "Chưa có đội người chơi nào cho chế độ này."),
        realCards.length > realShown ? el("button", { type: "button", class: "btn neo-more", onclick: () => ((realShown += 3), paint()) }, `Xem thêm ${realCards.length - realShown} đội người chơi`) : null,
      );
      const key = [squad.mode, squad.pool, squad.cores.map(lineKeyOf).join("+"), owned.size, excluded.size].join("|");
      if (squad.cores.length) {
        if (!coreCard || coreKey !== key) {
          const team = buildSquad(squad.cores, squad.mode, pool.filter((m) => !squad.cores.includes(m)));
          coreCard = teamCard(team, { title: `Đội ${squad.cores.map((m) => m.name).join(" + ")}`, mode: squad.mode, cores: squad.cores, more: moreFor(team), onExclude: () => ((suggestions = null), paint()) });
          coreKey = key;
        }
        parts.push(el("h2", { class: "neo-offer-sec" }, "Gợi ý tự động quanh con chủ lực (tham khảo)"), coreCard);
      }
      // Suggested squads: around the strongest monsters (of different elements
      // when no filter is set), each squad unlike the ones before.
      const filterKey = [squad.mode, squad.pool, squad.element, squad.faction, owned.size, excluded.size].join("|");
      if (!suggestions || suggestions.key !== filterKey) suggestions = { key: filterKey, cards: [], avoid: new Set(), elements: new Set(), next: 0 };
      const leads = pool.filter((m) => (squad.element === "all" || m.element === squad.element) && (squad.faction === "all" || (m.faction || []).includes(squad.faction)));
      const prefer = (m) => ((squad.element !== "all" && m.element === squad.element) || (squad.faction !== "all" && (m.faction || []).includes(squad.faction)) ? 1.25 : 1);
      const spread = squad.element === "all" && squad.faction === "all";
      while (suggestions.cards.length < squad.count && suggestions.next < leads.length) {
        const core = leads[suggestions.next++];
        if (suggestions.avoid.has(lineKeyOf(core))) continue;
        if (spread && suggestions.elements.has(core.element) && suggestions.elements.size < 6) continue;
        const team = buildSquad([core], squad.mode, pool.filter((m) => m !== core), suggestions.avoid, prefer);
        team.forEach((m) => suggestions.avoid.add(lineKeyOf(m)));
        suggestions.elements.add(core.element);
        suggestions.cards.push(teamCard(team, { title: `Đội quanh ${core.name}`, mode: squad.mode, cores: [core], more: moreFor(team), onExclude: () => ((suggestions = null), paint()) }));
        if (spread && suggestions.elements.size >= 6) suggestions.elements = new Set(); // every element once: start over
      }
      const filterNote = [squad.element !== "all" ? `hệ ${squad.element}` : "", squad.faction !== "all" ? `phe ${squad.faction}` : ""].filter(Boolean).join(", ");
      parts.push(
        el("h2", { class: "neo-offer-sec" }, `${squad.pool === "mine" ? "Gợi ý tự động từ monster của bạn" : "Gợi ý tự động"} (tham khảo)${filterNote ? ` · ${filterNote}` : ""}`),
        el("p", { class: "neo-offer-why" }, "Trang tự dựng theo tier list và mô tả kỹ năng, chưa có kinh nghiệm thực chiến: dùng để tham khảo."),
        suggestions.cards.length ? el("div", { class: "neo-squads" }, suggestions.cards) : el("p", { class: "empty" }, "Không có con nào hợp bộ lọc để dựng đội."),
        suggestions.next < leads.length ? el("button", { type: "button", class: "btn neo-more", onclick: () => set({ count: squad.count + 3 }) }, "Xem thêm 3 đội") : null,
      );
      fill(body, parts);
    };
    const set = (change) => {
      if (!("count" in change)) squad.count = 3;
      Object.assign(squad, change);
      paint();
    };
    fill(
      view,
      viewSwitch("squad"),
      head(
        "Neo Monsters · Dựng đội hình",
        "Dựng đội 16 monster",
        "Gợi ý đội theo tier list cộng đồng và theo đồng đội mà kỹ năng của mỗi con cần (đọc từ dữ liệu game). PvP giữ luật cost tối đa 206 và giới hạn Limited/Semi-Limited của mùa hiện tại. Bấm vào một ô trong đội để đổi con khác, khoá hoặc loại.",
      ),
      el("div", { class: "tft-tools" }, controls),
      ownedBox,
      coreBox,
      body,
      el(
        "p",
        { class: "fineprint" },
        "Cách tính: giá trị mỗi con theo hạng tier list của chế độ, quy đổi giữa các độ hiếm theo bảng của WarRoom (Mythic A ≈ Legendary S+). Con thiếu đồng đội bắt buộc chỉ tính 30% giá trị; mỗi đồng đội giúp tăng sức mạnh cộng thêm 10% (tối đa 30%). Học từ đội người chơi dùng: con hay có trong đội thật được ưu tiên hơn, và con đi cùng những con mà người chơi hay xếp chung với nó được cộng thêm; càng nhiều đội thật, gợi ý càng sát. Đồng đội lấy từ mô tả kỹ năng trong dữ liệu game và các combo người soạn tier list ghi. Lọc theo hệ hoặc phe thì đội ưu tiên con của hệ, phe đó. Đây là gợi ý để bắt đầu, nên chỉnh theo lối chơi của bạn.",
      ),
      footer(summary),
    );
    paint();
  }

  // On the monster page: who it needs, and who it helps.
  function partnersSection(m) {
    if (!data.synergy) return null;
    const needs = distinct(needsOf(m));
    const own = new Set(makesOf(m)); // partners it brings in itself
    const required = needs.filter((n) => n[2] === "required" && !(n[0] === "line" && own.has(n[1])));
    const boosts = needs.filter((n) => n[2] !== "required" && !required.some((r) => r[0] === n[0] && r[1] === n[1]));
    const skillsOf = (n) => [...new Set(needsOf(m).filter((x) => x[0] === n[0] && x[1] === n[1]).map((x) => x[3]))].join(", ");
    const item = (n) => {
      const target = n[0] === "line" ? groups.find((g) => g.key === `l:${n[1]}`) : null;
      return el(
        "li",
        {},
        target ? el("a", { href: monsterHash(target.rep), onclick: () => (cameFromList = true) }, target.rep.name) : el("b", {}, needText(n, m)),
        el("small", {}, ` — ${skillsOf(n)}`),
      );
    };
    const helps = m.line
      ? groups
          .map((g) => g.forms.find((f) => f.final) || g.rep)
          .filter((x) => x && x !== m && x.line !== m.line && needsOf(x).some((n) => n[0] === "line" && n[1] === m.line))
          .sort((a, b) => rankValue(b, "pvp") - rankValue(a, "pvp"))
          .slice(0, 8)
      : [];
    const made = [...own].map((line) => groups.find((g) => g.key === `l:${line}`)).filter(Boolean);
    const madeBy = (line) => [...new Set(((data.synergy || {})[m.arch] || []).filter((n) => n[0] === "makes" && n[1] === line).map((n) => n[3]))].join(", ");
    if (!required.length && !boosts.length && !helps.length && !made.length) return null;
    return el(
      "section",
      { class: "sheet-sec" },
      el("h3", {}, "Đồng đội"),
      required.length ? [el("p", { class: "neo-squad-warn" }, "Bắt buộc có trong đội (thiếu là kỹ năng không dùng được):"), el("ul", { class: "neo-from" }, required.map(item))] : null,
      made.length
        ? [
            el("p", { class: "neo-offer-why" }, "Tự tạo ra trong trận (không cần mang theo):"),
            el("ul", { class: "neo-from" }, made.map((g) => el("li", {}, el("a", { href: monsterHash(g.rep), onclick: () => (cameFromList = true) }, g.rep.name), el("small", {}, ` — ${madeBy(g.key.slice(2))}`)))),
          ]
        : null,
      boosts.length ? [el("p", { class: "neo-offer-why" }, "Mạnh hơn khi có:"), el("ul", { class: "neo-from" }, boosts.slice(0, 8).map(item))] : null,
      helps.length
        ? [el("p", { class: "neo-offer-why" }, "Là đồng đội mà các con này cần:"), el("div", { class: "neo-evo" }, helps.map((x) => el("a", { class: "mini", href: monsterHash(x), onclick: () => (cameFromList = true) }, avatar(x.name, x.img), el("span", {}, x.name))))]
        : null,
      el("p", { class: "neo-bars-note" }, el("a", { href: "#/neo/doi-hinh", onclick: () => (squad.cores = [m]) }, "Dựng đội quanh con này →")),
    );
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
      else if (sub === "doi-hinh") renderSquad(view, summary);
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

  // Measuring the builder: for each real squad, learn from the others, build around
  // one of its monsters and count how many of its members the build also picks.
  function measure(settings = {}, mode = "pvp") {
    Object.assign(LEARN, settings);
    needCache.clear();
    const out = [];
    for (const t of playerTeams().filter((x) => x.mode === mode)) {
      learnFrom(t);
      const core = t.members.find((m) => (m.tier_group || m.rarity) === "Mythic") || t.members[0];
      const pool = squadPool(mode).filter((m) => m !== core);
      const built = buildSquad([core], mode, pool);
      const real = new Set(t.members.map(lineKeyOf));
      out.push({ author: t.author, core: core.name, hit: built.filter((m) => m !== core && real.has(lineKeyOf(m))).length, of: t.members.length - 1 });
    }
    learnFrom();
    return { average: out.reduce((s, x) => s + x.hit, 0) / (out.length || 1), cases: out };
  }

  return { render, promo, load, open, measure };
})();
