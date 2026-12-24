"""Neo Monsters (ZigZaGame): a monster lookup built from the community wiki,
with the community tier list.

- Monsters, stats, skills, evolutions and where to get them: the Neo Monsters
  wiki on Fandom (MediaWiki API). Each monster page holds a ``{{Monsterbox}}``
  template; each skill page a ``{{MoveBox}}``. The ``MonsterDex/<from>-<to>``
  pages list every monster by index, including the newest ones (mostly
  mythics) that have no page yet.
- Tier list: the first posts of the "Neo Monsters tier list" thread on the
  ZigZaGame forum (Discourse), one image per monster, titled with its name.

The game has no gift code system, so there are no codes to collect here.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

import yaml
from bs4 import BeautifulSoup

NEO_VERSION = 1
BATCH = 50  # titles per MediaWiki query
# Fandom's Cloudflare challenges a script that calls itself a browser; an
# honest bot name is let through (MediaWiki asks API clients to name themselves).
USER_AGENT = "GiftCodeFinder-bot/1.0"

# Stars as the wiki writes them: "4.5" is a 4-star monster that evolves to 5.
RARITY = {
    "0": "Common",
    "1": "Uncommon",
    "2": "Rare",
    "3": "Super Rare",
    "3.5": "Epic",
    "3.55": "Epic",
    "4": "Epic",
    "4.5": "Super Epic",
    "4.55": "Super Epic",
    "5": "Super Epic",
    "5.5": "Legendary",
    "5.55": "Legendary",
    "6": "Legendary",
    "6.5": "Mythic",
    "7": "Mythic",
}
TIER_GROUPS = {"Mythics": "Mythic", "Legendaries": "Legendary", "Super Epics": "Super Epic", "Epics": "Epic"}
TIER_MODES = {"PvE tier list": "pve", "PvP tier list": "pvp"}
TIERS = ["S+", "S", "S-", "A", "B", "C", "D", "E", "F"]
STATS = {"hp": "hp", "atk": "atk", "def": "def", "spd": "spd"}
FORMS = ("initform", "2ndform", "3rdform", "4thform", "finalform")


@dataclass
class NeoConfig:
    api: str = "https://neomonsters.fandom.com/api.php"
    wiki: str = "https://neomonsters.fandom.com/wiki/"
    tier_topic: str | None = "https://www.neomonstersforum.com/t/26946"
    tier_posts: int = 12  # the list is in the first posts of the thread
    # Neo Monsters WarRoom, a community site built from the game's own data:
    # icon, element, cost and stats of every monster, the wiki's gaps included.
    warroom: str | None = "https://neo-monsters-warroom.pages.dev"
    # Shop packs typed in by hand (no site lists them): [{name, price, until, monsters, note}].
    packs: list = field(default_factory=list)
    # Special Eggs WarRoom has not listed yet, typed in by hand: [{name, until, monsters (the Mythic first), note}].
    eggs: list = field(default_factory=list)


@dataclass
class NeoResult:
    data: dict | None = None
    errors: list[str] = field(default_factory=list)
    checked_at: str | None = None
    changed: bool = False


def load_neo_config(path: str | Path) -> NeoConfig | None:
    """None when the file (or its ``neo`` section) is missing: the feature is off."""
    path = Path(path)
    if not path.exists():
        return None
    raw = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("neo")
    if not isinstance(raw, dict):
        return None
    config = NeoConfig()
    for key in ("api", "wiki", "tier_topic", "warroom"):
        if key in raw:
            setattr(config, key, raw[key] or None)
    if isinstance(raw.get("tier_posts"), int):
        config.tier_posts = raw["tier_posts"]
    if isinstance(raw.get("packs"), list):
        config.packs = [p for p in raw["packs"] if isinstance(p, dict) and p.get("name") and p.get("monsters")]
    if isinstance(raw.get("eggs"), list):
        config.eggs = [e for e in raw["eggs"] if isinstance(e, dict) and e.get("monsters")]
    return config


# --- Wikitext -------------------------------------------------------------------


def _split_top(text: str) -> list[str]:
    """Split on "|" outside of {{...}} and [[...]]."""
    parts, depth, start, i = [], 0, 0, 0
    while i < len(text):
        two = text[i : i + 2]
        if two in ("{{", "[["):
            depth += 1
            i += 2
            continue
        if two in ("}}", "]]") and depth:
            depth -= 1
            i += 2
            continue
        if text[i] == "|" and depth == 0:
            parts.append(text[start:i])
            start = i + 1
        i += 1
    parts.append(text[start:])
    return parts


def template(wikitext: str, name: str) -> dict | None:
    """Parameters of the first ``{{name|...}}`` (named ones by name, positional by number)."""
    match = re.search(r"\{\{\s*" + re.escape(name).replace(r"\ ", r"[ _]") + r"\s*(?=[|}])", wikitext or "", re.I)
    if not match:
        return None
    i, depth = match.end(), 1
    while i < len(wikitext) and depth:
        two = wikitext[i : i + 2]
        if two == "{{":
            depth, i = depth + 1, i + 2
        elif two == "}}":
            depth, i = depth - 1, i + 2
        else:
            i += 1
    inner = wikitext[match.end() : i - 2 if depth == 0 else i]
    params, n = {}, 0
    for part in _split_top(inner)[1:] if inner.startswith("|") else _split_top(inner):
        if "=" in part and not part.split("=", 1)[0].strip().startswith(("{{", "[[")):
            key, value = part.split("=", 1)
            params[key.strip().lower()] = value.strip()
        else:
            n += 1
            params[str(n)] = part.strip()
    return params


def _inline_template(match: re.Match) -> str:
    parts = _split_top(match.group(1))
    name = parts[0].strip().lower()
    args = [p for p in parts[1:] if "=" not in p]
    named = dict(p.split("=", 1) for p in parts[1:] if "=" in p)
    if name in ("ct", "tooltip"):
        return args[0] if args else ""
    if name == "sl":
        return (args[-1] if args else named.get("name", "")).strip()
    return ""


def clean(text: str | None) -> str:
    """Wikitext to plain text."""
    text = str(text or "")
    text = re.sub(r"<!--.*?-->|<ref[^>]*>.*?</ref>|<ref[^>]*/>", "", text, flags=re.S)
    for _ in range(5):  # innermost templates first
        new = re.sub(r"\{\{((?:(?!\{\{|\}\}).)*)\}\}", _inline_template, text, flags=re.S)
        if new == text:
            break
        text = new
    text = re.sub(r"\[\[(?:File|Image):[^\]]*\]\]", "", text, flags=re.I)
    text = re.sub(r"\[\[:?(?:[^\]|]*\|)?([^\]|]*)\]\]", r"\1", text)
    text = re.sub(r"\[https?://\S+\s+([^\]]+)\]", r"\1", text)
    text = re.sub(r"'''?", "", text)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&")
    return "\n".join(" ".join(line.split()) for line in text.splitlines()).strip()


def skill_key(name: str) -> str:
    """"Ultrathunder  (All)" and "ultrathunder (all)" are the same skill."""
    return " ".join(str(name).replace("(", " (").split()).lower()


def _num(value: str | None):
    text = re.sub(r"[,\s]", "", clean(value))
    try:
        number = float(text)
    except ValueError:
        return None
    return int(number) if number.is_integer() else number


def parse_monster(title: str, wikitext: str) -> dict | None:
    box = template(wikitext, "Monsterbox")
    if box is None:
        return None
    stars = clean(box.get("stars")) or None
    sources = []
    for n in range(1, 6):
        kind = clean(box.get(f"loc_type{n}"))
        if not kind:
            continue
        desc = [clean(box.get(f"loc_desc{n}{c}")) for c in "abcd"]
        sources.append({"type": kind, "desc": [d for d in desc if d]})
    evo = []
    for key in FORMS:
        form = clean(box.get(key))
        if form and form not in evo:
            evo.append(form)
    stats = {}
    for short in STATS:
        start, end = _num(box.get(f"stat_i{short}")), _num(box.get(f"stat_m{short}"))
        if start is not None or end is not None:
            stats[short] = [start, end]
    element = clean(box.get("element")).capitalize() or None
    return {
        "name": title,
        "no": _num(box.get("number")),
        "element": element,
        "stars": stars,
        "rarity": RARITY.get(stars or ""),
        "cost": _num(box.get("cost")),
        "image": clean(box.get("image") or box.get("img")) or None,
        "shiny": clean(box.get("shiny")).lower() == "enabled",
        "skills": {
            "active": [s for s in (clean(box.get(f"askill{n}")) for n in range(1, 5)) if s],
            "passive": [s for s in (clean(box.get(f"pskill{n}")) for n in range(1, 3)) if s],
            "secret": clean(box.get("sskill")) or None,
        },
        "stats": stats,
        "evo": evo if len(evo) > 1 else [],
        "from": sources,
    }


def parse_skill(wikitext: str) -> dict | None:
    box = template(wikitext, "MoveBox")
    if box is None:
        return None
    seconds = clean(box.get("seconds"))
    return {
        "time": seconds if seconds and seconds != "-" else None,
        "passive": seconds.lower() == "passive",
        "desc": clean(box.get("description")) or None,
        "strong": clean(box.get("strong")) or None,
        "weak": clean(box.get("weak")) or None,
        "synergy": clean(box.get("synergy")) or None,
        "notes": clean(box.get("notes")) or None,
    }


def parse_dex(title: str, wikitext: str) -> list[tuple[int, str]]:
    """``MonsterDex/3001-3100`` -> [(3001, "Momo (7 Star)"), ...]."""
    match = re.search(r"/(\d+)-\d+$", title)
    box = template(wikitext, "MonsterDex")
    if not match or not box:
        return []
    first = int(match[1])
    out = []
    for key, value in box.items():
        name = clean(value)
        if key.isdigit() and name and name.lower() != "monster":
            out.append((first + int(key) - 1, name))
    return sorted(out)


# --- Tier list (Discourse) ---------------------------------------------------------


def parse_tiers(posts: list[dict]) -> tuple[dict, dict]:
    """({"pve": {"Mythic": {"S+": [names]}}, "pvp": ...}, {name: image url})."""
    tiers: dict = {}
    images: dict[str, str] = {}
    author = posts[0].get("username") if posts else None
    for post in posts:
        if post.get("username") != author:
            continue
        soup = BeautifulSoup(post.get("cooked") or "", "html.parser")
        mode = group = tier = None
        for node in soup.find_all(["h1", "h2", "h3", "summary", "a", "img"]):
            if node.name in ("h1", "h2", "h3"):
                text = node.get_text(" ", strip=True)
                if text in TIER_MODES:
                    mode, group, tier = TIER_MODES[text], None, None
                elif text in TIERS:
                    tier = text
                else:
                    tier = None
                    # Another list of the thread ("HP Boost tier list", "Mythic monster
                    # second forms") ends the PvE/PvP one: its S/A/B are not ranks.
                    if re.search(r"tier list|second form", text, re.I):
                        mode = group = None
                continue
            if node.name == "summary":
                group = TIER_GROUPS.get(node.get_text(" ", strip=True))
                tier = None
                continue
            if node.name == "a" and "lightbox" not in (node.get("class") or []):
                continue
            if node.name == "img" and node.find_parent("a", class_="lightbox"):
                continue
            name = (node.get("title") or node.get("alt") or "").strip()
            src = node.get("href") if node.name == "a" else node.get("src")
            if not name or re.fullmatch(r"image|[\w-]+\.(png|jpe?g|gif|webp)", name, re.I):
                continue
            if src and src.startswith("http"):
                images.setdefault(name.lower(), src)
            if mode and group and tier:
                names = tiers.setdefault(mode, {}).setdefault(group, {}).setdefault(tier, [])
                if name not in names:
                    names.append(name)
    return tiers, images


def parse_combos(posts: list[dict]) -> list[dict]:
    """The tier list's "Combo explanation": "Demontoad - with Novadrake" ->
    [{"monster": "Demontoad", "with": ["Novadrake"], "note": ""}]."""
    author = posts[0].get("username") if posts else None
    out = []
    for post in posts:
        if post.get("username") != author:
            continue
        soup = BeautifulSoup(post.get("cooked") or "", "html.parser")
        for box in soup.find_all("details"):
            summary = box.find("summary")
            if not summary or "combo" not in summary.get_text(" ", strip=True).lower():
                continue
            summary.extract()
            for line in box.get_text("\n").splitlines():
                found = re.match(r"^\s*(.+?)\s+-\s+with\s+(.+?)\s*(?:\((.+)\))?\s*$", line)
                if found:
                    # "Ammityrant to remove after kills" -> "Ammityrant"; "exile" (no name) is left out.
                    partners = []
                    for part in re.split(r"\+|/|,| and ", found[2]):
                        name = re.match(r"^\s*((?:[A-Z][\w.'-]*)(?:\s+[A-Z][\w.'-]*)*)", part)
                        if name:
                            partners.append(name[1])
                    out.append({"monster": found[1].strip(), "with": partners, "note": (found[3] or "").strip()})
    return out


def tier_name(name: str) -> tuple[str, bool]:
    """"Kamiwyrm (s)" -> ("kamiwyrm", True): the secret-skill version."""
    secret = bool(re.search(r"\(s\)\s*$", name, re.I))
    return re.sub(r"\s*\(s\)\s*$", "", name, flags=re.I).strip().lower(), secret


# --- Fetching ---------------------------------------------------------------------


class Wiki:
    def __init__(self, config: NeoConfig, fetch):
        self.config, self.fetch = config, fetch

    def get(self, **params) -> dict:
        params.update(format="json", formatversion="2")
        return json.loads(self.fetch(f"{self.config.api}?{urlencode(params)}"))

    def query_all(self, list_name: str, prefix: str, **params) -> list[dict]:
        out, cont = [], {}
        for _ in range(100):  # 100 pages of 500 is far more than the wiki has
            data = self.get(action="query", list=list_name, **params, **cont)
            out += data.get("query", {}).get(list_name, [])
            if "continue" not in data:
                return out
            cont = {k: v for k, v in data["continue"].items() if k.startswith(prefix) or k == "continue"}
        return out

    def contents(self, titles: list[str], redirects: bool = False) -> dict[str, str]:
        """{asked title: wikitext}, following redirects when asked."""
        out = {}
        for i in range(0, len(titles), BATCH):
            chunk = titles[i : i + BATCH]
            params = dict(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(chunk))
            if redirects:
                params["redirects"] = "1"
            data = self.get(**params).get("query", {})
            back = {t: t for t in chunk}
            for step in ("normalized", "redirects"):
                for m in data.get(step, []):
                    for asked, now in list(back.items()):
                        if now == m["from"]:
                            back[asked] = m["to"]
            text = {p["title"]: p["revisions"][0]["slots"]["main"]["content"] for p in data.get("pages", []) if p.get("revisions")}
            for asked, final in back.items():
                if final in text:
                    out[asked] = text[final]
        return out

    def thumbs(self, files: list[str], width: int = 96) -> dict[str, str]:
        """{file name: scaled image url} for the files that exist."""
        out = {}
        for i in range(0, len(files), BATCH):
            chunk = files[i : i + BATCH]
            data = self.get(action="query", prop="imageinfo", iiprop="url", iiurlwidth=str(width), titles="|".join(f"File:{f}" for f in chunk)).get("query", {})
            back = {f"File:{f}": f for f in chunk}
            for m in data.get("normalized", []):
                if m["from"] in back:
                    back[m["to"]] = back.pop(m["from"])
            for page in data.get("pages", []):
                info = (page.get("imageinfo") or [{}])[0]
                url = info.get("thumburl") or info.get("url")
                if url and page.get("title") in back:
                    out[back[page["title"]]] = url
        return out


def squash(name: str) -> str:
    """"Garden Fairy Lily" and "Gardenfairy Lily" are one name, and so are
    "Rhinoël"/"Rhinoel" and "E.D. Grønn"/"E.D. Gronn"."""
    import unicodedata

    text = str(name).lower().translate(str.maketrans({"ø": "o", "æ": "ae", "œ": "oe", "ß": "ss", "đ": "d", "ł": "l"}))
    text = unicodedata.normalize("NFKD", text)
    return re.sub(r"[^a-z0-9]", "", text)


def _attach_tiers(monsters: list[dict], lists: dict, images: dict, links: dict | None = None) -> dict:
    """Each monster gets its ranks: {"pve": "S", "pvp": "A", "pve_secret": ...};
    every star form of a mythic gets the mythic's. Names the dex lacks keep
    their forum picture for the tier list page.

    The list names some monsters its own way: with their faction ("Celestial
    Novadrake"), spelled out where the game abbreviates ("Gummy Dragon Coffee"
    for "G.D. Coffee"), or with a slip ("Lilithia" for "Lilitha"). A name no
    monster has is tried by its last word, then by a close spelling.
    `links` gets {the list's name, lowercased: the monster's name} for the tier
    list page to open the right monster."""
    from difflib import SequenceMatcher

    ranks: dict[str, dict] = {}
    keys_of: dict[str, list[str]] = {}  # the list's name -> its keys
    groups_of: dict[str, str] = {}  # key -> the rarity group the list ranks it in
    names_here = {squash(m["name"]) for m in monsters}
    for mode, groups in lists.items():
        for group, by_tier in groups.items():
            for tier, names in by_tier.items():
                for name in names:
                    base, secret = tier_name(name.strip(" ,."))
                    # "Sharkrex (s - holy)": the monster "Sharkrex (Holy)" if there is
                    # one, else the secret-skill version of Sharkrex.
                    alt = re.match(r"^(.*?)\s*\(s\s*-\s*([^)]+)\)$", base, re.I)
                    if alt:
                        own = f"{alt[1]} ({alt[2]})"
                        base, secret = (own, False) if squash(own) in names_here else (alt[1], True)
                    keys = [squash(base)] + ([squash(base.split("/")[-1])] if "/" in base else [])
                    keys_of.setdefault(name, keys)
                    for key in keys:
                        groups_of.setdefault(key, group)
                        slot = f"{mode}_secret" if secret else mode
                        have = ranks.setdefault(key, {}).get(slot)
                        # Listed twice (Pandora: B, and S with a paid item): the lower rank.
                        if have is None or TIERS.index(tier) > TIERS.index(have):
                            ranks[key][slot] = tier
    matched = set()
    holders: dict[str, list[dict]] = {}  # key -> the monsters that took its ranks
    for m in monsters:
        for key in (squash(m["name"]), squash(_base_name(m["name"]))):
            if key in ranks:
                m["tier"] = ranks[key]
                m["tier_group"] = groups_of[key]
                matched.add(key)
                holders.setdefault(key, []).append(m)
                break

    def short(name: str) -> str:
        """"G.D. Coffee" -> "coffee": the name without the game's initials."""
        found = re.match(r"^(?:[A-Z]\.){2,}\s*(.+)$", name)
        return squash(found[1]) if found else ""

    plain = [m for m in monsters if not m.get("skin")]
    for name, keys in keys_of.items():
        if any(k in matched for k in keys):
            continue
        base = tier_name(name.strip(" ,."))[0].split("/")[-1]
        key = keys[-1]
        slots = set(ranks[key])
        # Only monsters that lack these ranks: "Magmamund" (PvE) is the "Magmagund"
        # the PvP list ranks, so it gets its PvE rank too.
        free = [m for m in plain if not slots & set(m.get("tier") or {})]
        words = base.split()
        last = squash(words[-1]) if len(words) > 1 else ""
        found = [m for m in free if last and len(last) >= 3 and last in (squash(m["name"]), squash(_base_name(m["name"])), short(m["name"]))]
        # "Celestial Utopion" is the Utopion of the Celestial faction.
        own = [m for m in found if squash(" ".join(words[:-1])) in {squash(f) for f in m.get("faction") or []}]
        found = own or found
        if not found:
            scored = sorted(((SequenceMatcher(None, key, squash(_base_name(m["name"]))).ratio(), squash(_base_name(m["name"]))) for m in free), reverse=True)
            if scored and scored[0][0] >= 0.88 and (len(scored) == 1 or scored[1][0] < scored[0][0] or scored[1][1] == scored[0][1]):
                found = [m for m in free if squash(_base_name(m["name"])) == scored[0][1]]
        for m in found:
            m["tier"] = {**(m.get("tier") or {}), **ranks[key]}
            m.setdefault("tier_group", groups_of[key])
            holders.setdefault(key, []).append(m)
        if found:
            matched.update(keys)
    if links is not None:
        def star(m: dict) -> int:
            found = re.search(r"\((\d) Star\)", m["name"], re.I)
            return int(found[1]) if found else 0

        for name, keys in keys_of.items():
            took = [m for k in keys for m in holders.get(k, []) if not m.get("skin")]
            if took:  # the final form, else the highest star form
                links[name.lower()] = max(took, key=lambda m: (bool(m.get("final")), star(m), not m["name"].endswith("(Shiny)")))["name"]
    by_key = {}
    for picture, url in images.items():
        by_key.setdefault(squash(tier_name(picture)[0]), url)
        by_key.setdefault(squash(tier_name(picture)[0].split("/")[-1]), url)
    lists_images = {}
    for name, keys in keys_of.items():
        url = next((by_key[k] for k in keys if k in by_key), None)
        if url and not any(k in matched for k in keys):
            lists_images[name.lower()] = url
    return lists_images


WARROOM_SPEED = 12  # WarRoom's speed is the game's raw number, 12 times the wiki's
# WarRoom's levels by number; its own names are one step off the wiki's ("Basic", "Common"...).
WARROOM_RARITY = {0: "Common", 1: "Uncommon", 2: "Rare", 3: "Super Rare", 4: "Epic", 5: "Super Epic", 6: "Legendary", 7: "Mythic"}


def _plain_name(name: str) -> str:
    """The name without the wiki's variant marks: "Loch/Shiny", "Elemphox (Shadow)",
    "Pupupa (Gold)", "Momo (6 star)" -> "Loch", "Elemphox", "Pupupa", "Momo"."""
    name = re.sub(r"/Shiny$", "", str(name), flags=re.I)
    return re.sub(r"(\s*\([^)]*\))+$", "", name).strip()


def _names_agree(ours: str, theirs: str, fuzzy: bool = True) -> bool:
    """The wiki's name and the game's name for one monster: "Gummydragon Lemon" is
    "G.D. Lemon"; small spelling slips ("Viridiwyvern"/"Viridwyvern") pass when fuzzy."""
    from difflib import SequenceMatcher

    a, b = squash(_plain_name(ours)), squash(theirs)
    if not a or not b:
        return False
    if a == b:
        return True
    short = re.match(r"^(?:[A-Z]\.){2,}\s*(.+)$", theirs or "")
    if short and a.endswith(squash(short[1])) and len(squash(short[1])) >= 3:
        return True
    return fuzzy and SequenceMatcher(None, a, b).ratio() >= 0.85


def _variant(record: dict) -> str:
    return "skin" if record.get("skinOf") else "revived" if record.get("revivedOf") else "shiny" if record.get("shiny") else ""


def _wanted_variant(m: dict) -> str:
    name = m["name"]
    if m.get("skin") or re.search(r"\(Skin\)", name, re.I):
        return "skin"
    if re.search(r"/Shiny$|\(Shiny\)", name, re.I):
        return "shiny"
    if re.search(r"\((?:mythic|revived)\)", name, re.I):
        return "revived"
    return ""


def _match_warroom(monsters: list[dict], records: list[dict]) -> dict[int, dict]:
    """{id(monster): its game record}. The wiki's MonsterDex numbers slip in places
    (its "Mrs. Bun" is #2046, the game's #2046 is Vinegazer), so a record is taken
    by number only when the names agree, else by name, the same variant and the
    nearest number first; a monster still alone takes its number's record when no
    other monster has claimed that one."""
    by_index: dict[int, list[dict]] = {}
    by_name: dict[str, list[dict]] = {}
    for r in records:
        by_index.setdefault(r["index"], []).append(r)
        by_name.setdefault(squash(r.get("name", "")), []).append(r)
        short = re.match(r"^(?:[A-Z]\.){2,}\s*(.+)$", r.get("name") or "")
        if short:
            by_name.setdefault(squash(short[1]), []).append(r)
    used: set[str] = set()
    found: dict[int, dict] = {}

    def pick(m: dict, pool: list[dict]) -> dict | None:
        want = _wanted_variant(m)
        pool = [r for r in pool if r["id"] not in used]
        pool.sort(key=lambda r: (_variant(r) != want, abs(r["index"] - (m.get("no") or 0)), r["id"]))
        return pool[0] if pool else None

    def take(m: dict, r: dict | None) -> None:
        if r is not None:
            found[id(m)] = r
            used.add(r["id"])

    # 1. Same number, names agree.
    for m in monsters:
        take(m, pick(m, [r for r in by_index.get(m.get("no"), []) if _names_agree(m["name"], r.get("name", ""))]))
    # 2. Same name at another number: the exact name first, then a close spelling.
    left = [m for m in monsters if id(m) not in found]
    for m in left:
        key = squash(_plain_name(m["name"]))
        take(m, pick(m, by_name.get(key, [])) if key else None)
    for m in [m for m in left if id(m) not in found]:
        near = [r for r in records if abs(r["index"] - (m.get("no") or 0)) <= 20 and _names_agree(m["name"], r.get("name", ""))]
        take(m, pick(m, near))
    # 3. Whatever is still alone takes its own number's record.
    for m in [m for m in monsters if id(m) not in found]:
        take(m, pick(m, by_index.get(m.get("no"), [])))
    # 4. The wiki shows some monsters twice under one number ("Stormoth" and
    # "Stormoth (7 star)", "Penguini" and "Penguini Classic"): the second shares the record.
    for m in [m for m in monsters if id(m) not in found]:
        a = squash(_plain_name(m["name"]))
        for r in by_index.get(m.get("no"), []):
            b = squash(r.get("name", ""))
            if a and b and (_names_agree(m["name"], r.get("name", "")) or a.startswith(b) or b.startswith(a)):
                found[id(m)] = r
                break
    return found


# --- Who needs whom ------------------------------------------------------------------

ELEMENT_NAMES = ("Fire", "Water", "Earth", "Storm", "Shadow", "Holy")
TYPE_NAMES = ("Angelic", "Aquatic", "Beast", "Bird", "Bug", "Demon", "Dragon", "Humanoid", "Phantom", "Plant", "Reptile", "Robotic", "Rock")
# A sentence that conditions the skill: without the partner, the skill cannot be used.
_REQUIRED = re.compile(r"usable only|only usable|can only be used|cannot be used unless|requires|only if", re.I)
# A sentence about the team at all.
_TEAMISH = re.compile(r"field|in your team|\bally\b|allies|allied|teammate|your team|reinforcement|team has|team contains", re.I)
# The skill makes the monster itself ("Summons 2 Rockoids", "leaving 1 Rockoid"): no partner needed.
_MAKES = r"(?:summons?|summoning|adds?|creates?|spawns?|leaving|leaves|transforms? into|turns? into|becomes?|replaced by|revives? as)\s+(?:\d+\s+|an?\s+|one\s+|two\s+|three\s+)?"


def skill_needs(records: list[dict], texts: dict, factions: dict) -> dict[str, list]:
    """{archetype: [[kind, target, need, skill], ...]} read from the game's skill texts.
    kind: "line" (a monster, by its line), "faction", "element" ("same" for the
    user's own element, LINK skills), "type". need: "required" (the skill cannot
    be used without it) or "boost" (it gets stronger). And ["makes", line, "", skill]
    for a monster a skill brings in itself ("leaving 1 Vanillawhelp in its place"):
    a squad with it needs no such partner."""
    lines: dict[str, str] = {}
    for r in records:
        if not _variant(r) and r.get("name") and r.get("lineKey"):
            lines.setdefault(r["name"], r["lineKey"])
    names = sorted((n for n in lines if len(n) >= 4), key=len, reverse=True)
    name_re = re.compile(r"(?<![A-Za-z.])(" + "|".join(re.escape(n) for n in names) + r")(?:s\b|(?![a-z]))") if names else None  # "Rockoids" too
    # A faction by its label, its spaced form ("Gummy Dragon") or the game's initials ("G.D.").
    faction_re = {}
    for key, label in (factions or {}).items():
        pats = {re.escape(label), re.escape(re.sub(r"(?<=[a-z])(dragon|fairy|soldier|terminator|golem|worm|drake)$", lambda m: " " + m[1].capitalize(), label))}
        for r in records:
            if key in (r.get("factions") or []):
                short = re.match(r"^((?:[A-Z]\.){2,})\s", r.get("name") or "")
                if short:
                    pats.add(re.escape(short[1]))
        faction_re[label] = re.compile(r"(?<![A-Za-z])(?:" + "|".join(sorted(pats, key=len, reverse=True)) + r")(?:s\b|\b|(?=[\s,)]))")
    own_lines: dict[str, set] = {}  # archetype -> the lines that use it: a skill naming its own line asks for nothing
    for r in records:
        if r.get("archetype"):
            own_lines.setdefault(r["archetype"], set()).update(x for x in (r.get("lineKey"), r.get("skinOf"), r.get("revivedOf")) if x)
    out: dict[str, list] = {}
    for arch, skills in (texts or {}).items():
        if not isinstance(skills, list):
            continue
        found = []
        for skill in skills:
            if not isinstance(skill, dict) or not skill.get("name"):
                continue
            text = skill.get("text") or ""
            if skill["name"].upper().startswith("LINK"):
                found.append(["element", "same", "required", skill["name"]])
            for sentence in re.split(r"(?<=\.)\s+", text):
                if name_re:  # what the skill brings in, whatever the sentence is about
                    for name in set(name_re.findall(sentence)):
                        if re.search(_MAKES + re.escape(name), sentence, re.I):
                            found.append(["makes", lines[name], "", skill["name"]])
                if not _TEAMISH.search(sentence):
                    continue
                need = "required" if _REQUIRED.search(sentence) else "boost"
                made = sentence
                if name_re:
                    for name in set(name_re.findall(sentence)):
                        if re.search(_MAKES + re.escape(name), sentence, re.I):
                            made = made.replace(name, "")  # its own summons are no partner
                            continue
                        if lines[name] not in own_lines.get(arch, ()):
                            found.append(["line", lines[name], need, skill["name"]])
                for label, pattern in faction_re.items():
                    if pattern.search(made) and not re.search(_MAKES + pattern.pattern, made, re.I):
                        found.append(["faction", label, need, skill["name"]])
                for element in ELEMENT_NAMES:
                    if re.search(rf"\b{element}\b(?: element)? (?:monsters?|ally|allies)", sentence):
                        found.append(["element", element, need, skill["name"]])
                if re.search(r"same[- ]element", sentence, re.I):
                    found.append(["element", "same", need, skill["name"]])
                for kind in TYPE_NAMES:
                    if re.search(rf"\b{kind}(?:-| )type\b|\b{kind} (?:ally|allies|monsters?)\b", sentence) and not re.search(rf"this monster is also {kind}", sentence, re.I):
                        found.append(["type", kind, need, skill["name"]])
        # One line per partner and skill, "required" over "boost".
        best: dict[tuple, list] = {}
        for item in found:
            key = (item[0], item[1], item[3])
            if key not in best or (item[2] == "required" and best[key][2] != "required"):
                best[key] = item
        if best:
            out[arch] = sorted(best.values())
    return out


def _warroom_entry(r: dict) -> dict:
    """A monster the wiki does not list yet (the newest ones): the game's record alone."""
    mark = {"skin": " (Skin)", "shiny": " (Shiny)", "revived": " (Revived)"}.get(_variant(r), "")
    return {"name": f"{r['name']}{mark}", "no": r["index"], "page": False, "skills": {}, "stats": {}, "evo": [], "from": [], "skin": bool(r.get("skinOf"))}


def _attach_warroom(monsters: list[dict], base: str, fetch, log=print, archetypes: dict | None = None, game: dict | None = None) -> tuple[dict[int, str], list[dict]]:
    """Fill the monsters from Neo Monsters WarRoom (data/game/*.json, read from
    the game itself): element, cost, type, faction, skills and, for monsters
    without a wiki page, stats. Monsters the wiki lacks are added.
    Returns ({id(monster): icon url}, the added monsters)."""
    from urllib.parse import quote

    base = base.rstrip("/")
    raw = json.loads(fetch(f"{base}/data/game/monsters.json"))
    records = [r for r in (raw.values() if isinstance(raw, dict) else raw) if isinstance(r, dict) and isinstance(r.get("index"), int) and r.get("id")]
    # Skills by archetype, from the game itself: newer than the wiki's lists
    # ("Birdshot" where the wiki still has "Gigablight"), and for every monster.
    try:
        texts = json.loads(fetch(f"{base}/data/game/skill_texts.en.json"))
    except Exception as exc:
        log(f"  WarRoom: không đọc được kỹ năng ({exc})")
        texts = {}

    def optional(name: str, default):
        try:
            return json.loads(fetch(f"{base}/data/{name}.json"))
        except Exception:
            return default

    archetypes = archetypes if archetypes is not None else {}
    elements = json.loads(fetch(f"{base}/data/game/elements.json"))
    rarities = sorted(json.loads(fetch(f"{base}/data/game/rarities.json")), key=lambda r: -(r.get("min") or 0))
    types = optional("game/types", {})
    factions = optional("game/factions", {})
    season = optional("pvp_season", {})
    # The forum tier list as WarRoom reads it, by line: notable roles under the
    # list's headings ("pve:Combo") and how much an HP boost is worth (S A B D, "worthy").
    ratings = optional("tiers", {})
    ratings = ratings if isinstance(ratings, dict) else {}
    line_top: dict[str, float] = {}  # the final form's stars, shiny/skin/revived copies aside
    for r in records:
        if r.get("lineKey") and isinstance(r.get("stars"), (int, float)) and not _variant(r):
            line_top[r["lineKey"]] = max(line_top.get(r["lineKey"], 0), r["stars"])
    limits: dict[str, int] = {}
    list_of: dict[str, str] = {}  # line -> "limited" / "semiLimited": a squad takes at most `max` from each list
    for kind, group in ((season or {}).get("lists") or {}).items():
        if isinstance(group, dict) and isinstance(group.get("max"), int):
            for line in group.get("lines") or []:
                limits.setdefault(line, group["max"])
                list_of.setdefault(line, kind)
    if game is not None:
        lists = (season or {}).get("lists") or {}
        game["season"] = {k: v["max"] for k, v in lists.items() if isinstance(v, dict) and isinstance(v.get("max"), int)}
        ladder = optional("ladder", {})
        game["ladder"] = ladder.get("groups") if isinstance(ladder, dict) else None  # ranks across rarities
        game["synergy"] = skill_needs(records, texts if isinstance(texts, dict) else {}, factions)
        game["_records"], game["_factions"] = records, factions  # for monsters typed in by hand (build pops them)

    def rarity_of(stars):
        for r in rarities:
            if r.get("min") is not None and isinstance(stars, (int, float)) and stars >= r["min"]:
                return WARROOM_RARITY.get(r.get("level"), r.get("name"))
        return WARROOM_RARITY[0] if isinstance(stars, (int, float)) else None

    # A form's place in its line: 1 for the first form; shiny, skin and revived
    # copies are numbered among their own kind.
    stage_of: dict[str, int] = {}
    by_line: dict[tuple, list[dict]] = {}
    for r in records:
        if r.get("lineKey"):
            by_line.setdefault((r["lineKey"], _variant(r)), []).append(r)
    for rs in by_line.values():
        for n, r in enumerate(sorted(rs, key=lambda r: (r.get("stars") or 0, r["index"])), 1):
            stage_of[r["id"]] = n

    found = _match_warroom(monsters, records)
    taken = {r["id"] for r in found.values()}
    added = []
    for r in sorted(records, key=lambda r: (r["index"], r["id"])):
        if r["id"] not in taken:
            added.append(_warroom_entry(r))
            found[id(added[-1])] = r
    # A new mythic's three forms share one name: "Hotaru (5 Star)", "(6 Star)", "(7 Star)", as the wiki writes them.
    same: dict[str, list[dict]] = {}
    for m in added:
        same.setdefault(m["name"], []).append(m)
    for forms in same.values():
        if len(forms) == 3:
            for star, m in zip((5, 6, 7), sorted(forms, key=lambda m: found[id(m)].get("stars") or 0)):
                m["name"] = f"{m['name']} ({star} Star)"

    icons, renumbered, changed, stats, with_skills = {}, 0, 0, 0, 0
    for m in [*monsters, *added]:
        r = found.get(id(m))
        if r is None:
            continue
        icons[id(m)] = f"{base}/assets/icons/game/{quote(r['id'])}.png"
        if m.get("no") != r["index"]:
            m["no"] = r["index"]  # the game's number; the wiki's dex slips in places
            renumbered += 1
        # The game's own element and cost over the wiki's hand-written ones.
        element = elements.get(r.get("element"), r.get("element"))
        cost = r.get("cost") if isinstance(r.get("cost"), int) else None
        if (element and m.get("element") not in (None, element)) or (cost is not None and m.get("cost") not in (None, cost)):
            changed += 1
        m["element"] = element or m.get("element")
        m["cost"] = cost if cost is not None else m.get("cost")
        if isinstance(r.get("toggleCost"), int):
            m["secret_cost"] = r["toggleCost"]
        kinds = [types.get(t, t) for t in [r.get("type"), *(r.get("extraTypes") or [])] if t]
        if kinds:
            m["type"] = list(dict.fromkeys(kinds))
        groups = [factions.get(f, f) for f in r.get("factions") or [] if f != "Shiny"]
        if groups:
            m["faction"] = groups
        if limits.get(r.get("lineKey")):
            m["pvp_limit"] = limits[r["lineKey"]]
            m["pvp_list"] = list_of[r["lineKey"]]
        m["gid"] = r["id"]  # the game's ID: WarRoom's squad links use it
        m["_rarity"] = rarity_of(r.get("stars"))
        if r.get("lineKey"):
            # Every form and copy of a line shares it; the lookup shows a line as one card.
            m["line"] = r.get("skinOf") or r.get("revivedOf") or r["lineKey"]  # a skin's line is its original's
            m["stage"] = stage_of.get(r["id"])
            if _variant(r):
                m["variant"] = _variant(r)
                m["skin"] = m.get("skin") or _variant(r) == "skin"  # "Momo (7 star)" #3001 is a skin in the game
            elif isinstance(r.get("stars"), (int, float)) and r["stars"] >= line_top.get(r["lineKey"], 0) - 1e-6:
                m["final"] = True
        rating = ratings.get(r.get("lineKey")) or {}
        if isinstance(rating, dict) and (rating.get("roles") or rating.get("hpBoost") or rating.get("form2")):
            # The list rates a line by its final form; build() keeps these for that form and the ranked ones.
            m["_extras"] = {
                "final": isinstance(r.get("stars"), (int, float)) and r["stars"] >= line_top.get(r.get("lineKey"), 0) - 1e-6,
                "roles": [x for x in rating.get("roles") or [] if isinstance(x, str) and ":" in x],
                "hp_boost": rating.get("hpBoost") if isinstance(rating.get("hpBoost"), str) else None,
                # A Mythic's 2nd form (evolved, not awakened: one copy) against its awakened one:
                # 1 about as good, 2 usable but a little lower, 3 weak until awakened.
                "form2": rating.get("form2") if rating.get("form2") in (1, 2, 3) else None,
            }
        arch = r.get("archetype")
        skills = texts.get(arch) if isinstance(texts, dict) else None
        if isinstance(skills, list) and skills:
            if arch not in archetypes:
                archetypes[arch] = [
                    {k: v for k, v in (("kind", x.get("kind")), ("name", x.get("name")), ("text", x.get("text")), ("time", x.get("tu")), ("uses", x.get("uses"))) if v is not None}
                    for x in skills
                    if isinstance(x, dict) and x.get("name")
                ]
            m["arch"] = arch

            def of_kind(kind, arch=arch):
                return [x["name"] for x in archetypes[arch] if x.get("kind") == kind]

            m["skills"] = {"active": of_kind("active"), "passive": of_kind("passive"), "secret": (of_kind("secret") or [None])[0]}
            with_skills += 1
        st = r.get("stats") or {}
        if not m.get("stats") and st:
            speed = st.get("Speed")
            m["stats"] = {
                "hp": [None, st.get("HP")],
                "atk": [None, st.get("Attack")],
                "def": [None, st.get("Defense")],
                "spd": [None, round(speed / WARROOM_SPEED) if isinstance(speed, (int, float)) else None],
            }
            m["stats_from"] = "WarRoom"
            stats += 1
    log(
        f"  WarRoom: {len(found)} monster khớp ({len(added)} chỉ có trong dữ liệu game, {renumbered} sửa số thứ tự), "
        f"{changed} sửa hệ/cost theo game, chỉ số cho {stats}, kỹ năng cho {with_skills}"
    )
    return icons, added


def _base_name(name: str) -> str:
    """"Jingwei (5 Star)" / "Cynthia (5 Star) (Skin)" -> "jingwei" / "cynthia"."""
    return re.sub(r"\s*\((?:\d Star|Skin|Secret Skill|Shiny)\)", "", name, flags=re.I).strip().lower()


def add_manual(monsters: list[dict], entries: list[dict], archetypes: dict, game: dict, log=print) -> list[dict]:
    """Monsters the game has released but WarRoom and the wiki do not have yet,
    typed in from in-game screenshots (data/neo_manual.json). An entry is left
    out once a monster of its name (or one of its other spellings) or of its
    number is there: the game's own data takes over. Returns the added ones."""
    have_nos = {m.get("no") for m in monsters if m.get("arch")}  # numbers the game's data confirms
    added = []
    for e in entries or []:
        if not isinstance(e, dict) or not e.get("name"):
            continue
        names = {squash(n) for n in [e["name"], *(e.get("spellings") or [])]}
        same = [m for m in monsters if squash(_plain_name(m["name"])) in names]
        # Only a monster with data of its own replaces the entry: a bare MonsterDex row gives way to it.
        if e.get("no") in have_nos or any(m.get("arch") or m.get("page") for m in same):
            log(f"  nhập tay: bỏ {e['name']} (dữ liệu game/wiki đã có)")
            continue
        monsters[:] = [m for m in monsters if not any(m is x for x in same)]
        arch = f"manual:{e['name']}"
        skills = [
            {k: x[k] for k in ("kind", "name", "text", "time", "uses") if x.get(k) is not None}
            for x in e.get("skills") or []
            if isinstance(x, dict) and x.get("name")
        ]
        archetypes[arch] = skills

        def of_kind(kind):
            return [x["name"] for x in skills if x.get("kind") == kind]

        evo = list(e.get("evo") or [e["name"]])
        m = {
            "name": e["name"],
            "no": e.get("no"),
            "element": e.get("element"),
            "stars": e.get("stars"),
            "rarity": e.get("rarity"),
            "cost": e.get("cost"),
            "shiny": False,
            "skills": {"active": of_kind("active"), "passive": of_kind("passive"), "secret": (of_kind("secret") or [None])[0]},
            "stats": e.get("stats") or {},
            "evo": evo,
            "from": [],
            "page": False,
            "skin": False,
            "type": list(e.get("type") or []),
            "line": arch,
            "stage": len(evo),
            "final": True,
            "arch": arch,
            "img": e.get("img"),
            # Other names a search finds it by: other spellings, its earlier forms.
            "aliases": [n for n in [*(e.get("spellings") or []), *evo] if n != e["name"]],
            "manual": {k: e[k] for k in ("source", "reviews") if e.get(k)},
        }
        if e.get("faction"):
            m["faction"] = list(e["faction"])
        needs = skill_needs(game.get("_records") or [], {arch: skills}, game.get("_factions") or {}).get(arch, [])
        needs += [list(x) for x in e.get("needs") or [] if isinstance(x, list) and len(x) == 4 and list(x) not in needs]
        if needs:
            game.setdefault("synergy", {})[arch] = sorted(needs)
        monsters.append(m)
        added.append(m)
    if added:
        log(f"  nhập tay (chưa có trong dữ liệu game): {', '.join(m['name'] for m in added)}")
    return added


def build(config: NeoConfig, fetch, log=print, manual: list[dict] | None = None) -> dict:
    wiki = Wiki(config, fetch)
    titles = [p["title"] for p in wiki.query_all("embeddedin", "ei", eititle="Template:Monsterbox", einamespace="0", eilimit="500")]
    pages = wiki.contents(titles)
    by_name: dict[str, dict] = {}
    for title, text in pages.items():
        monster = parse_monster(title, text)
        if monster and not title.lower().startswith("sandbox/") and title.lower() != "monster":  # drafts and the template's example
            by_name[title.lower()] = monster
    log(f"  wiki: {len(titles)} trang monster, đọc được {len(by_name)}")

    dex_titles = [p["title"] for p in wiki.query_all("allpages", "ap", apprefix="MonsterDex/", apnamespace="0", aplimit="500")]
    dex: list[tuple[int, str]] = []
    for title, text in wiki.contents(dex_titles).items():
        dex += parse_dex(title, text)
    log(f"  wiki: MonsterDex {len(dex)} mục ({len(dex_titles)} trang)")

    tiers, tier_images = {}, {}
    if config.tier_topic:
        try:
            tiers, tier_images = fetch_tiers(config, fetch)
            counted = sum(len(v) for m in tiers["lists"].values() for g in m.values() for v in g.values())
            log(f"  tier list: {counted} xếp hạng")
        except Exception as exc:  # the lookup is still worth publishing
            log(f"  tier list: lỗi {exc}")
            tiers = {"error": str(exc)}

    # One entry per MonsterDex index; monsters with a page but not (yet) in the dex keep their own.
    monsters: list[dict] = []
    seen = set()
    for no, name in dex:
        page = by_name.get(name.lower())
        entry = dict(page) if page else {"name": name, "no": no, "skills": {}, "stats": {}, "evo": [], "from": []}
        entry["no"] = no
        entry["page"] = bool(page)
        monsters.append(entry)
        seen.add(name.lower())
    # A page the dex names another way ("Loch/Shiny" for "Loch (Shiny)",
    # "Stormoth" for "Stormoth (7 star)") fills that dex entry instead of
    # showing the monster twice.
    by_no: dict = {}
    for m in monsters:
        by_no.setdefault(m["no"], []).append(m)
    for key, page in by_name.items():
        if key in seen:
            continue
        twin = next((m for m in by_no.get(page.get("no"), []) if not m["page"] and _names_agree(page["name"], _plain_name(m["name"])) and _wanted_variant(page) == _wanted_variant(m)), None)
        if twin is not None:
            twin.update({**page, "no": twin["no"], "page": True})
        else:
            monsters.append({**page, "page": True})

    for m in monsters:
        m["skin"] = bool(re.search(r"\(Skin\)", m["name"], re.I))

    warroom_icons: dict[int, str] = {}
    archetypes: dict[str, list] = {}
    game: dict = {}  # squad rules and who needs whom, from WarRoom
    if config.warroom:
        try:
            warroom_icons, added = _attach_warroom(monsters, config.warroom, fetch, log, archetypes, game)
            monsters += added
            # A dex row at a wrong number ("Romanoid" #2097, the game's is #1338)
            # repeats a monster that is listed, and found in the game, elsewhere.
            known = {squash(_plain_name(m["name"])) for m in monsters if m.get("arch")}
            stray = [m for m in monsters if not m.get("arch") and squash(_plain_name(m["name"])) in known]
            monsters[:] = [m for m in monsters if not any(m is x for x in stray)]
            if stray:
                log(f"  bỏ {len(stray)} mục MonsterDex lặp ở sai số: {', '.join(m['name'] for m in stray)}")
        except Exception as exc:  # the wiki's data is still worth publishing
            log(f"  WarRoom: lỗi {exc}")
    add_manual(monsters, manual or [], archetypes, game, log)
    game.pop("_records", None)
    game.pop("_factions", None)

    rarity_from_tiers: dict[str, str] = {}
    for mode in (tiers.get("lists") or {}).values():
        for group, by_tier in mode.items():
            for names in by_tier.values():
                for name in names:
                    rarity_from_tiers.setdefault(tier_name(name)[0], group)
    for m in monsters:
        name = m["name"]
        line = m.pop("_rarity", None)  # the game's, by this form's stars
        if not m.get("rarity"):
            m["rarity"] = rarity_from_tiers.get(name.lower()) or rarity_from_tiers.get(_base_name(name))
            if not m["rarity"] and re.search(r"\([567] Star\)", name, re.I):
                m["rarity"] = "Mythic"  # mythics come in 5, 6 and 7-star forms
            m["rarity"] = m["rarity"] or line

    if tiers.get("lists"):
        tiers["links"] = {}
        tiers["images"] = _attach_tiers(monsters, tiers["lists"], tier_images, tiers["links"])
    for m in monsters:
        extras = m.pop("_extras", None)
        if extras and (extras["final"] or m.get("tier")):
            if extras["roles"]:
                m["roles"] = extras["roles"]
            if extras["hp_boost"]:
                m["hp_boost"] = extras["hp_boost"]
            if extras.get("form2"):
                m["form2"] = extras["form2"]

    # Pictures: the wiki's thumbnail; else its other names for the same picture
    # (the page's own image, "<name>.png", the base form's for star forms and
    # skins); else the tier list's.
    def files(m: dict) -> list[str]:
        base = re.sub(r"\s*\((?:\d Star|Skin)\)", "", m["name"], flags=re.I).strip()
        names = [f"{m['name']} Thumb.png", m.get("image"), f"{m['name']}.png", f"{base} Thumb.png", f"{base}.png"]
        return list(dict.fromkeys(n for n in names if n))

    first = wiki.thumbs([f"{m['name']} Thumb.png" for m in monsters])
    rest = sorted({f for m in monsters if f"{m['name']} Thumb.png" not in first for f in files(m)[1:]})
    thumbs = {**first, **wiki.thumbs(rest)}
    # Last, any file of the wiki whose name is the monster's spelled another way
    # ("Shadowkit_(Shiny).png" for "Shadowkit/Shiny").
    left = [m for m in monsters if not any(f in thumbs for f in files(m))]
    if left:
        index: dict[str, list[str]] = {}
        for page in wiki.query_all("allimages", "ai", ailimit="500"):
            stem = re.sub(r"\.(png|jpe?g|gif|webp)$", "", page["name"], flags=re.I)
            stem = re.sub(r"[ _-]*(thumb|icon)$", "", stem, flags=re.I)
            index.setdefault(squash(stem), []).append(page["name"])
        for m in left:
            # Thumbnails first: "X_Thumb.png" sorts after "X.png".
            m["_files"] = sorted(index.get(squash(m["name"]), []), key=lambda n: "thumb" not in n.lower())
        thumbs.update(wiki.thumbs(sorted({f for m in left for f in m["_files"]})))
    missing = 0
    for m in monsters:
        found = next((thumbs[f] for f in [*files(m), *m.pop("_files", [])] if f in thumbs), None)
        typed = m.get("img") if m.get("manual") is not None else None  # a hand-typed monster's own picture
        m["img"] = found or warroom_icons.get(id(m)) or typed or tier_images.get(m["name"].lower()) or tier_images.get(_base_name(m["name"]))
        missing += not m["img"]
        m.pop("image", None)
    log(f"  ảnh: {len(monsters) - missing}/{len(monsters)}")

    wanted = sorted({skill_key(s) for m in monsters for s in [*m["skills"].get("active", []), *m["skills"].get("passive", []), m["skills"].get("secret")] if s})
    # Monster pages spell a skill many ways ("Gigawave(all)", "single sleep
    # revenge"); its page has one title, which these spellings mostly find.
    candidates = {key: _skill_titles(key) for key in wanted}
    skills_text = wiki.contents(sorted({t for titles in candidates.values() for t in titles}), redirects=True)
    skills = {}
    for key, titles in candidates.items():
        for title in titles:
            parsed = parse_skill(skills_text.get(title, ""))
            if parsed:
                skills[key] = parsed
                break
    log(f"  kỹ năng: {len(skills)}/{len(wanted)} có mô tả")

    monsters.sort(key=lambda m: (m.get("no") or 0, m["name"]), reverse=True)
    offers = []
    if config.warroom:
        try:
            offers += fetch_eggs(config.warroom, fetch, monsters)
        except Exception as exc:  # the lookup is still worth publishing
            log(f"  trứng đặc biệt: lỗi {exc}")
    offers += manual_eggs(config.eggs, monsters, offers)
    offers += manual_packs(config.packs, monsters)
    log(f"  gói đang bán: {len(offers)} ({sum(o['kind'] == 'egg' for o in offers)} trứng đặc biệt)")
    return {
        "version": NEO_VERSION,
        "wiki": config.wiki,
        "tier_topic": config.tier_topic,
        "archetypes": archetypes,  # skills by WarRoom archetype; a monster's "arch" names its own
        "synergy": game.get("synergy") or {},  # partners each archetype's skills ask for
        "ladder": game.get("ladder"),  # tier ranks across rarities ("Mythic A" ~ "Legendary S+")
        "season": game.get("season") or {},  # PvP: at most this many from each limited list
        "monsters": monsters,
        "skills": skills,
        "tiers": tiers,
        "offers": offers,  # Special Eggs and shop packs, each with a verdict from the tier list
    }


# --- What to buy -----------------------------------------------------------------------

VERDICTS = ("buy", "consider", "skip", "unranked")


def _best_tier(m: dict | None, mode: str) -> str | None:
    """The monster's rank in one mode ("pve" or "pvp"), its secret-skill version's if better."""
    tier = (m or {}).get("tier") or {}
    ranks = [t for t in (tier.get(mode), tier.get(f"{mode}_secret")) if t in TIERS]
    return min(ranks, key=TIERS.index) if ranks else None


def _rarity(m: dict) -> str | None:
    """The rarity the tier list ranks the monster among (the moths are Legendaries there)."""
    return m.get("tier_group") or m.get("rarity")


def _one_copy(m: dict, tier: str) -> str | None:
    """A Mythic's rank with the one copy an offer gives (its 2nd form): the tier
    list's own for a 2nd form about as good as awakened (form2 1), one lower for
    a usable one (2), none for one weak until awakened (3, 4 copies needed)."""
    if _rarity(m) != "Mythic" or m.get("form2") in (None, 1):
        return tier
    if m["form2"] == 2:
        return TIERS[min(TIERS.index(tier) + 1, len(TIERS) - 1)]
    return None


def _verdict_of(m: dict, tier: str) -> str:
    rank = TIERS.index(tier)
    if _rarity(m) == "Mythic":
        one = _one_copy(m, tier)
        if one is None:  # strong only awakened: worth it to whoever will collect the copies
            return "consider" if rank <= TIERS.index("S-") else "skip"
        rank = TIERS.index(one)
        return "buy" if rank <= TIERS.index("S-") else "consider" if rank <= TIERS.index("B") else "skip"
    if _rarity(m) == "Legendary" and rank <= TIERS.index("S"):
        return "consider"
    return "skip"


def _good(m: dict, tier: str) -> bool:
    """Worth a team slot as the offer gives it (a Mythic by its one copy)."""
    one = _one_copy(m, tier)
    return one is not None and TIERS.index(one) <= TIERS.index(GOOD.get(_rarity(m), "S+"))


def judge(monsters: list[dict], mode: str, bundle: bool = False) -> dict:
    """What an offer is worth in one mode, by its best monster. Tiers rank a
    monster against its own rarity: a Mythic's A is about a Legendary's S+.
    An offer gives one copy of a Mythic: it counts as its 2nd form (_one_copy).
    - buy: a Mythic ranked S- or better with one copy
    - consider: a Mythic ranked A or B with one copy, one ranked S- or better
      only once awakened (4 copies), or a Legendary ranked S or better
    - skip: ranked, but lower
    - unranked: nothing in it is on the list yet (often a brand-new Mythic).
    A bundle gives every monster in it: one worth considering that holds 3 or
    more monsters worth a team slot (GOOD) is worth buying."""
    ranked = [(m, _best_tier(m, mode)) for m in monsters if m and _best_tier(m, mode)]
    if not ranked:
        return {"verdict": "unranked"}
    order = {"Mythic": 0, "Legendary": 1, "Super Epic": 2, "Epic": 3}
    m, tier = min(ranked, key=lambda x: (VERDICTS.index(_verdict_of(*x)), order.get(_rarity(x[0]), 9), TIERS.index(x[1])))
    verdict = _verdict_of(m, tier)
    good = sum(1 for x, t in ranked if _good(x, t))
    if bundle and verdict == "consider" and good >= 3:
        verdict = "buy"
    out = {"verdict": verdict, "best": m["name"], "tier": tier, "good": good}
    if _rarity(m) == "Mythic" and m.get("form2"):
        out["form2"] = m["form2"]
    return out


# The lowest rank still worth a team slot, by rarity (the list ranks each rarity on its own).
GOOD = {"Mythic": "B", "Legendary": "S-", "Super Epic": "S", "Epic": "S+"}


def _rank(offer: dict, mode: str = "pvp") -> tuple:
    j = offer[mode]
    return (VERDICTS.index(j["verdict"]), TIERS.index(j["tier"]) if j.get("tier") else 99, offer.get("until") or "")


def _offer(kind: str, title: str, names: list[str], monsters: list[dict], **extra) -> dict:
    by_key = {}
    plain = [m for m in monsters if not m.get("skin")]
    for m in plain:  # the exact name first: "Searguard" is not "Searguard (Shiny)"
        by_key.setdefault(squash(m["name"]), m)
    for m in plain:
        by_key.setdefault(squash(_base_name(m["name"])), m)
    found = []
    for name in names:
        m = by_key.get(squash(name)) or by_key.get(squash(_base_name(name)))
        # A mythic is named without its star form: its 7-star (final) form.
        if m is None or not m.get("final"):
            finals = [x for x in monsters if x.get("final") and squash(_base_name(x["name"])) == squash(_base_name(name))]
            m = finals[0] if finals else m
        found.append(m)
    return {
        "kind": kind,
        "title": title,
        "monsters": [m["name"] if m else name for m, name in zip(found, names)],
        **{k: v for k, v in extra.items() if v not in (None, "", [])},
        # An egg is rolled for its Mythic: while the list has not ranked it, the egg is "unranked".
        **{mode: {"verdict": "unranked"} if kind == "egg" and found and not _best_tier(found[0], mode) else judge(found, mode, bundle=kind == "pack") for mode in ("pve", "pvp")},
    }


def fetch_eggs(base: str, fetch, monsters: list[dict]) -> list[dict]:
    """The Special Eggs running now (WarRoom's data/featured.json): one Mythic
    and the others of the egg, by line; each line's final form."""
    eggs = json.loads(fetch(f"{base.rstrip('/')}/data/featured.json")).get("eggs") or []
    final = {m["line"]: m for m in monsters if m.get("final") and m.get("line")}
    now = _now()
    out = []
    for egg in eggs:
        if not isinstance(egg, dict) or not egg.get("mythic") or str(egg.get("end") or "") <= now:
            continue
        lines = [egg["mythic"], *[x for x in egg.get("others") or [] if isinstance(x, str)]]
        names = [final[x]["name"] for x in lines if x in final]
        if not names or egg["mythic"] not in final:
            continue
        out.append(_offer("egg", f"Special Egg {final[egg['mythic']]['name']}", names, monsters, until=egg.get("end")))
    return sorted(out, key=_rank)


def manual_eggs(eggs: list[dict], monsters: list[dict], listed: list[dict]) -> list[dict]:
    """Special Eggs typed into config/neo.yaml while WarRoom has not listed them:
    one WarRoom lists (the same Mythic) or past its `until` (UTC) is left out."""
    now = _now()
    have = {squash(_base_name(o["monsters"][0])) for o in listed if o.get("kind") == "egg" and o.get("monsters")}
    out = []
    for e in eggs:
        names = [str(n) for n in e.get("monsters") or [] if n]
        until = str(e.get("until") or "").strip().replace(" ", "T") or None
        if not names or (until and until <= now) or squash(_base_name(names[0])) in have:
            continue
        if until and not until.endswith("Z"):
            until += ":00Z" if until.count(":") == 1 else "Z"
        offer = _offer("egg", "", names, monsters, until=until, note=e.get("note"))
        offer["title"] = str(e.get("name") or f"Special Egg {offer['monsters'][0]}")  # "Festival Egg Noelith"
        out.append(offer)
    return sorted(out, key=_rank)


def manual_packs(packs: list[dict], monsters: list[dict]) -> list[dict]:
    """Shop packs typed into config/neo.yaml; one past its `until` (UTC) is left out."""
    now = _now()
    out = []
    for p in packs:
        until = str(p.get("until") or "").strip() or None
        if until and until.replace(" ", "T") <= now:
            continue
        names = [str(n) for n in p.get("monsters") or [] if n]
        out.append(_offer("pack", str(p["name"]), names, monsters, price=p.get("price"), until=until, note=p.get("note")))
    return sorted(out, key=_rank)


# --- Monster Shop (star tickets) ---------------------------------------------------------
# Read from the game (data/neo_shop.json): no website lists it. The shop writes some
# names short where the data has them whole ("A.S. Myst" is "Abyssoldier Myst"), or
# not at all ("C.S. Lunartic" is "Lunartic").
SHOP_ABBREV = {"A.S.": "Abyssoldier", "C.S.": "Celestial", "F.D.": "Flutterdrake", "G.F.": "Gardenfairy", "G.D.": "Gummydragon", "V.D.": "Virusdragon"}


def _shop_names(name: str) -> list[str]:
    out = [name]
    short = re.match(r"^((?:[A-Z]\.){2,})\s+(.+)$", name)
    if short:
        if short[1] in SHOP_ABBREV:
            out.append(f"{SHOP_ABBREV[short[1]]} {short[2]}")
        out.append(short[2])
    return out


def _shop_index(monsters: list[dict]) -> tuple[dict, dict, dict]:
    """The monsters by their whole name, by the name without its form or copy marks, and by line."""
    full, plain, line = {}, {}, {}
    for m in monsters:
        if m.get("skin"):
            continue
        full.setdefault(squash(m["name"]), []).append(m)
        plain.setdefault(squash(_plain_name(m["name"])), []).append(m)
        if m.get("line"):
            line.setdefault(squash(m["line"]), []).append(m)
    return full, plain, line


def shop_monster(name: str, element: str | None, index: tuple[dict, dict, dict]) -> dict | None:
    """The monster a shop entry sells: by its name, the whole name first; of the shop's
    element (another element than the monster's own is its Shiny copy); its final form."""
    for n in _shop_names(name):
        key = squash(n)
        named = list({id(m): m for m in [*index[0].get(key, []), *index[1].get(key, [])]}.values())  # the whole name first
        for pool in (named, index[2].get(key)):
            if pool:
                return min(
                    pool,
                    key=lambda m: (
                        m.get("element") != element,  # the shop's element: the monster or its Shiny copy
                        not (m.get("final") or m.get("variant") == "shiny"),  # the final form (a Shiny copy is of it)
                        m.get("variant") is not None,  # the monster itself over a copy
                    ),
                )
    return None


def shop_verdict(m: dict, mode: str) -> str:
    """What one shop monster is worth in one mode. The shop sells a Mythic until it is
    awakened (4 copies), so it counts as awakened; a Legendary needs one copy.
    - buy: a Mythic ranked S- or better, a Legendary or a Super Epic ranked S+
    - consider: a Mythic ranked A or B, a Legendary ranked S or S-, a Super Epic ranked S, an Epic ranked S+
    - skip: lower; unranked: not on the list"""
    tier = _best_tier(m, mode)
    if not tier:
        return "unranked"
    rank, rarity = TIERS.index(tier), _rarity(m)
    if rarity == "Mythic":
        return "buy" if rank <= TIERS.index("S-") else "consider" if rank <= TIERS.index("B") else "skip"
    if rarity == "Legendary":
        return "buy" if rank == 0 else "consider" if rank <= TIERS.index("S-") else "skip"
    if rarity == "Super Epic":
        return "buy" if rank == 0 else "consider" if rank <= TIERS.index("S") else "skip"
    if rarity == "Epic" and rank == 0:
        return "consider"
    return "skip"


def shop_for_site(monsters: list[dict], path: str | Path) -> dict | None:
    """The Monster Shop (data/neo_shop.json) with each entry's monster as the site names
    it and a verdict per mode; None without the file. "other" holds materials: no verdict."""
    path = Path(path)
    if not path.exists():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    index = _shop_index(monsters)
    # A Shiny copy the tier list does not name is ranked as the monster itself (same skills).
    base = {m["line"]: m for m in monsters if m.get("final") and not m.get("variant") and m.get("line") and m.get("tier")}
    sections = []
    for s in raw.get("sections") or []:
        items = []
        for it in s.get("items") or []:
            row = {"label": it["name"], **{k: it[k] for k in ("element", "price", "ticket", "shop_only", "discount", "note") if it.get(k) is not None}}
            m = shop_monster(it["name"], it.get("element"), index)
            if m is not None:
                row["name"] = m["name"]
                if m.get("variant") == "shiny":
                    row["shiny"] = True
                    if not m.get("tier") and base.get(m.get("line")):
                        m = base[m["line"]]
                        row["tier"] = m["tier"]  # the monster's own, which the page shows for the copy
                if s.get("key") != "other":
                    row["pve"], row["pvp"] = shop_verdict(m, "pve"), shop_verdict(m, "pvp")
            items.append(row)
        sections.append({k: v for k, v in (("key", s.get("key")), ("title", s.get("title")), ("items", items), ("extra", s.get("extra"))) if v})
    return {"captured_at": raw.get("captured_at"), "sections": sections}


def _skill_titles(key: str) -> list[str]:
    """Page titles a skill may have: "ultrathunder (all)" -> "Ultrathunder (All)", ..."""
    words = key.split()
    cap = lambda w: "(" + w[1:2].upper() + w[2:] if w.startswith("(") else w[:1].upper() + w[1:]
    out = [
        " ".join(cap(w) for w in words),  # Each Word Capitalised
        key[:1].upper() + key[1:],  # only the first letter
        " ".join(w.upper() if w in ("link", "raw") else cap(w) for w in words),  # LINK / RAW moves
    ]
    return list(dict.fromkeys(out))


def fetch_tiers(config: NeoConfig, fetch) -> tuple[dict, dict]:
    base = config.tier_topic.rstrip("/")
    topic = json.loads(fetch(f"{base}.json"))
    stream = topic.get("post_stream", {})
    posts = list(stream.get("posts", []))
    have = {p["id"] for p in posts}
    wanted = [i for i in stream.get("stream", [])[: config.tier_posts] if i not in have]
    if wanted:
        more = json.loads(fetch(f"{base}/posts.json?{urlencode([('post_ids[]', i) for i in wanted])}"))
        posts += more.get("post_stream", {}).get("posts", [])
    posts = sorted(posts, key=lambda p: p.get("post_number", 0))[: config.tier_posts]
    lists, images = parse_tiers(posts)
    combos = parse_combos(posts)
    if not lists:
        raise ValueError("không tìm thấy bảng xếp hạng trong bài đầu của chủ đề")
    return {
        "lists": lists,
        "updated_at": max((p.get("updated_at") or "" for p in posts), default="") or None,
        "url": base,
        "title": topic.get("title"),
        "author": (posts[0] if posts else {}).get("username"),
        "combos": combos,
    }, images


# --- Saving -------------------------------------------------------------------------


def load_neo(path: str | Path) -> dict | None:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_manual(path: str | Path) -> list[dict]:
    """The monsters typed in by hand (data/neo_manual.json); none when the file is missing."""
    path = Path(path)
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [m for m in (raw.get("monsters") if isinstance(raw, dict) else raw) or [] if isinstance(m, dict)]


def update(config: NeoConfig, path: str | Path, fetch, log=print) -> NeoResult:
    """Rebuild the data; the saved file changes only when its content does.
    Errors are collected, the saved data is kept."""
    result = NeoResult(checked_at=_now())
    old = load_neo(path)
    try:
        data = build(config, fetch, log, manual=load_manual(Path(path).parent / "neo_manual.json"))
    except Exception as exc:
        result.errors.append(str(exc))
        log(f"✗ neo: {exc}")
        result.data = old
        return result
    if old and old.get("tiers", {}).get("error") is None and isinstance(data["tiers"], dict) and data["tiers"].get("error"):
        data["tiers"] = old.get("tiers")  # keep the last good tier list
    if not data["monsters"]:
        result.errors.append("không đọc được monster nào từ wiki")
        result.data = old
        return result
    # Squads players use, kept by hand from the forum (giftcode_finder/neo_teams.py).
    from .neo_teams import for_site

    data["teams"] = for_site(data["monsters"], Path(path).parent / "neo_teams.json")
    # The game's Monster Shop, read from in-game screenshots (data/neo_shop.json).
    shop = shop_for_site(data["monsters"], Path(path).parent / "neo_shop.json")
    if shop:
        data["shop"] = shop
    same = old is not None and {k: v for k, v in old.items() if k != "updated_at"} == data
    data["updated_at"] = old.get("updated_at") if same else result.checked_at
    if not same:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        result.changed = True
    result.data = data
    log(f"✓ neo: {len(data['monsters'])} monster, {len(data['skills'])} kỹ năng{' (mới)' if result.changed else ''}")
    return result


def summary(result: NeoResult | None, path: str | Path) -> dict | None:
    """What the page needs before loading the whole file."""
    data = result.data if result else load_neo(path)
    if not data or not data.get("monsters"):
        return None
    tiers = data.get("tiers") or {}
    return {
        "count": len(data["monsters"]),
        "updated_at": data.get("updated_at"),
        "checked_at": result.checked_at if result else None,
        "tiers_updated_at": tiers.get("updated_at"),
        "errors": result.errors if result else [],
        "version": (data.get("updated_at") or "")[:19],
        "featured": _featured(data["monsters"]),
    }


def _featured(monsters: list[dict], count: int = 8) -> list[dict]:
    """The best-rated monsters with a picture, for the home page."""
    order = ["S+", "S", "S-", "A"]
    rank = {"Mythic": 0, "Legendary": 1, "Super Epic": 2}
    seen, out = set(), []
    picks = [m for m in monsters if m.get("img") and not m.get("skin") and (m.get("tier") or {}).get("pvp") in order]
    picks.sort(key=lambda m: (order.index(m["tier"]["pvp"]), rank.get(m.get("rarity"), 9), -(m.get("no") or 0)))
    for m in picks:
        base = _base_name(m["name"])
        if base in seen:
            continue
        seen.add(base)
        out.append({"name": m["name"], "img": m["img"], "rarity": m.get("rarity"), "tier": m["tier"]["pvp"], "element": m.get("element")})
        if len(out) == count:
            break
    return out
