"""TFT stats from the League of Legends Wiki, for seasons no game-data dump covers.

Since set 19 TFT runs on its own (Unreal) client: Community Dragon has no data
for it and Riot's Data Dragon has names and icons but no stats, abilities or
traits. The League of Legends Wiki keeps them, per set, in Lua data modules
(``Module:TFTUnitData/data``, ``Module:TFTTraitData/data``), read here through
the MediaWiki API. Texts there are in English.
"""

from __future__ import annotations

import json
import re
from urllib.parse import urlencode

API = "https://wiki.leagueoflegends.com/en-us/api.php"


# --- A small reader for the modules' Lua tables ----------------------------------


class LuaError(ValueError):
    pass


def parse_lua_table(text: str):
    """The value of ``return { ... }`` (tables, strings, numbers, booleans, nil).
    Tables with only [1], [2]... keys in order become lists; others dicts."""
    start = text.find("return")
    if start < 0:
        raise LuaError("không thấy 'return'")
    value, _ = _value(text, _skip(text, start + len("return")))
    return value


def _skip(s: str, i: int) -> int:
    while i < len(s):
        if s[i] in " \t\r\n":
            i += 1
        elif s.startswith("--[[", i):
            end = s.find("]]", i)
            i = len(s) if end < 0 else end + 2
        elif s.startswith("--", i):
            end = s.find("\n", i)
            i = len(s) if end < 0 else end + 1
        else:
            break
    return i


def _string(s: str, i: int):
    quote = s[i]
    out, i = [], i + 1
    while i < len(s):
        c = s[i]
        if c == "\\":
            nxt = s[i + 1] if i + 1 < len(s) else ""
            out.append({"n": "\n", "t": "\t", "r": "\r"}.get(nxt, nxt))
            i += 2
        elif c == quote:
            return "".join(out), i + 1
        else:
            out.append(c)
            i += 1
    raise LuaError("chuỗi không đóng")


def _value(s: str, i: int):
    i = _skip(s, i)
    c = s[i] if i < len(s) else ""
    if c in "\"'":
        return _string(s, i)
    if s.startswith("[[", i) or s.startswith("[=", i):
        m = re.match(r"\[(=*)\[", s[i:])
        close = "]" + m[1] + "]"
        end = s.find(close, i + len(m[0]))
        return s[i + len(m[0]) : end], end + len(close)
    if c == "{":
        return _table(s, i + 1)
    m = re.match(r"-?(?:0x[0-9a-fA-F]+|\d+(?:\.\d*)?(?:[eE][-+]?\d+)?|\.\d+)", s[i:])
    if m:
        text = m[0]
        number = int(text, 16) if "x" in text.lower() else float(text)
        return (int(number) if isinstance(number, float) and number.is_integer() and "." not in text else number), i + len(text)
    for word, val in (("true", True), ("false", False), ("nil", None)):
        if s.startswith(word, i):
            return val, i + len(word)
    raise LuaError(f"không hiểu giá trị ở vị trí {i}: {s[i:i + 30]!r}")


def _table(s: str, i: int):
    items: list = []
    keyed: dict = {}
    n = 0
    while True:
        i = _skip(s, i)
        if i >= len(s):
            raise LuaError("bảng không đóng")
        if s[i] == "}":
            i += 1
            break
        if s[i] == "[" and not s.startswith("[[", i) and not s.startswith("[=", i):
            key, i = _value(s, i + 1)
            i = _skip(s, i)
            if s[i] != "]":
                raise LuaError(f"thiếu ']' ở vị trí {i}")
            i = _skip(s, i + 1)
            if s[i] != "=":
                raise LuaError(f"thiếu '=' ở vị trí {i}")
            value, i = _value(s, i + 1)
            keyed[key] = value
        else:
            m = re.match(r"[A-Za-z_]\w*\s*=(?!=)", s[i:])
            if m:
                key = m[0].split("=")[0].strip()
                value, i = _value(s, i + len(m[0]))
                keyed[key] = value
            else:
                value, i = _value(s, i)
                n += 1
                keyed[n] = value
        i = _skip(s, i)
        if i < len(s) and s[i] in ",;":
            i += 1
    if keyed and all(isinstance(k, int) for k in keyed) and sorted(keyed) == list(range(1, len(keyed) + 1)):
        return [keyed[k] for k in range(1, len(keyed) + 1)], i
    return (keyed if keyed else items), i


# --- Wiki text ---------------------------------------------------------------------


def _template(match: re.Match) -> str:
    parts = _split(match.group(1))
    name = parts[0].strip().lower()
    args = [p.strip() for p in parts[1:] if not re.match(r"^\s*\w+\s*=", p)]
    if name == "ap":  # values per star level: {{ap|70|105|5000}}
        return "/".join(args)
    if name == "sl":  # a star level icon: "(3{{sl|1}})" is "(3★)"
        return "★"
    if name in ("as", "sbc", "tip", "tiptft", "tftt", "tfti", "tft", "ai", "ii", "ci", "fd", "pp", "nowrap", "tt"):
        if name in ("tip", "tiptft") and len(args) > 1:
            return args[1]
        return args[0] if args else ""
    return args[-1] if args else ""


def _split(text: str) -> list[str]:
    parts, depth, start = [], 0, 0
    i = 0
    while i < len(text):
        if text.startswith("{{", i) or text.startswith("[[", i):
            depth += 1
            i += 2
            continue
        if (text.startswith("}}", i) or text.startswith("]]", i)) and depth:
            depth -= 1
            i += 2
            continue
        if text[i] == "|" and depth == 0:
            parts.append(text[start:i])
            start = i + 1
        i += 1
    parts.append(text[start:])
    return parts


def clean(text: str | None) -> str:
    """The modules' wiki text as plain text, star values as "70/105/5000"."""
    text = str(text or "")
    for _ in range(8):  # innermost templates first
        new = re.sub(r"\{\{((?:(?!\{\{|\}\}).)*)\}\}", _template, text, flags=re.S)
        if new == text:
            break
        text = new
    text = re.sub(r"\[\[(?:File|Image):[^\]]*\]\]", "", text, flags=re.I)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]|]*)\]\]", r"\1", text)
    text = re.sub(r"'''?", "", text)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&")
    return "\n".join(" ".join(line.split()) for line in text.splitlines()).strip()


# --- Fetching ----------------------------------------------------------------------


def module(name: str, fetch, api: str = API):
    """A data module's table, e.g. ``module("TFTUnitData/data", fetch)``."""
    params = {"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main", "titles": f"Module:{name}", "format": "json", "formatversion": "2"}
    pages = json.loads(fetch(f"{api}?{urlencode(params)}"))["query"]["pages"]
    if not pages or not pages[0].get("revisions"):
        raise LuaError(f"không có Module:{name}")
    return parse_lua_table(pages[0]["revisions"][0]["slots"]["main"]["content"])


def season(table: dict, set_number: int) -> dict:
    """{name: the entry of that season} from a ``{name: {set: entry}}`` table."""
    out = {}
    for name, sets in table.items():
        entry = sets.get(set_number) if isinstance(sets, dict) else None
        if isinstance(entry, dict):
            out[name] = entry
    return out


def squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def enrich(db: dict, units: dict, traits: dict, trait_names: dict[str, str] | None = None) -> dict:
    """Fill a Data Dragon stat sheet (names, icons, costs only) with the wiki's
    stats, abilities and traits. ``trait_names``: {English name: the sheet's name},
    since the sheet may be in another language. Returns what was filled."""
    trait_names = trait_names or {}
    by_key = {squash(k): v for k, v in units.items()}
    counts = {"champions": 0, "traits": 0}
    for champ in db.get("champions") or []:
        # "DA_Akali_TrueDamage19" is the wiki's "Akali True Damage", "DA_AkaliKDA19" its "Akali".
        key = squash(re.sub(r"^(?:DA|TFT)\d*_|_?\d+$|\d+$", "", str(champ.get("id") or "")))
        unit = by_key.get(key) or by_key.get(squash(champ.get("name")))
        if unit is None:
            continue
        champ["stats"] = {
            "hp": unit.get("hp"),
            "mana": unit.get("mana"),
            "initialMana": unit.get("startmana"),
            "damage": unit.get("ad"),
            "armor": unit.get("arm"),
            "magicResist": unit.get("mr"),
            "attackSpeed": unit.get("as"),
            "range": unit.get("range"),
            "critChance": 0.25,
            "critMultiplier": 1.4,
        }
        names = [t for t in [*(unit.get("origin") or []), *(unit.get("class") or [])] if isinstance(t, str) and t.strip()]
        champ["traits"] = [trait_names.get(t, t) for t in names]
        desc = clean(unit.get("active") or unit.get("passive"))
        champ["ability"] = {"name": unit.get("abilityname"), "icon": None, "desc": desc, "variables": [], "lang": "en"}
        champ["role"] = unit.get("role") or champ.get("role")
        counts["champions"] += 1
    by_trait = {squash(k): v for k, v in traits.items()}
    english = {squash(v): k for k, v in trait_names.items()}
    for trait in db.get("traits") or []:
        source = by_trait.get(squash(trait["name"])) or by_trait.get(squash(english.get(squash(trait["name"]), "")))
        if source is None:
            continue
        # "(3★) POP/STARS: ..." lines are the breakpoints, what comes before them the trait.
        lines = clean(source.get("synergy") or source.get("description")).splitlines()
        breakpoints, intro = [], []
        for line in lines:
            m = re.match(r"^\((\d+)[^)]*\)\s*(.*)$", line.strip())
            if m:
                breakpoints.append({"min": int(m[1]), "max": None, "text": m[2]})
            elif not breakpoints:
                intro.append(line)
        intro = "\n".join(intro).strip()
        # Newer entries keep the breakpoints apart: "levels": {"2": "...", "4": "..."}.
        levels = source.get("levels")
        if isinstance(levels, dict) and not breakpoints:
            for count in sorted(levels, key=lambda k: int(k) if str(k).isdigit() else 0):
                if str(count).isdigit():
                    breakpoints.append({"min": int(count), "max": None, "text": clean(levels[count])})
        if intro and not trait.get("desc"):
            trait["desc"] = intro
            trait["lang"] = "en"
        if breakpoints and not trait.get("breakpoints"):
            trait["breakpoints"] = breakpoints
        counts["traits"] += 1
    db["stats_from"] = "League of Legends Wiki"
    return counts


ITEM_STATS = {
    "ad": ("SMCK", "%"),
    "ap": ("SMPT", ""),
    "as": ("Tốc độ đánh", "%"),
    "armor": ("Giáp", ""),
    "arm": ("Giáp", ""),
    "mr": ("Kháng phép", ""),
    "hp": ("Máu", ""),
    "health": ("Máu", ""),
    "crit": ("Chí mạng", "%"),
    "mana": ("Năng lượng", ""),
    "omnivamp": ("Hút máu toàn phần", "%"),
    "durability": ("Độ bền", "%"),
    "damageamp": ("Khuếch đại sát thương", "%"),
    "dmg_amp": ("Khuếch đại sát thương", "%"),
    "dmg_red": ("Giảm sát thương", "%"),
    "manaregen": ("Hồi năng lượng", ""),
    "critchance": ("Chí mạng", "%"),
}


def enrich_items(db: dict, items: dict, key: str, item_names: dict[str, str] | None = None) -> int:
    """Fill items' texts, stats and recipes from ``Module:TFTItemData/data``,
    whose entries hold one version per set ("Current" for the live one).
    ``item_names``: {English name: the sheet's name}."""
    by_name = {squash(item_names.get(name, name)): versions for name, versions in items.items() if isinstance(versions, dict)}
    english = {squash(v): k for k, v in (item_names or {}).items()}
    filled = 0
    for item in db.get("items") or []:
        versions = by_name.get(squash(item["name"])) or (items.get(english.get(squash(item["name"]), "")) if english else None)
        entry = versions.get(key) if isinstance(versions, dict) else None
        if not isinstance(entry, dict):
            continue
        raw = entry.get("pass") or entry.get("act") or entry.get("description")
        text = "\n".join(clean(x) for x in raw if isinstance(x, str)) if isinstance(raw, list) else clean(raw)
        if text and not item.get("desc"):
            item["desc"] = text
            item["lang"] = "en"
        stats = entry.get("stats") if isinstance(entry.get("stats"), dict) else {}
        if stats and not item.get("stats"):
            item["stats"] = [
                {"label": ITEM_STATS.get(k, (k, ""))[0], "value": f"{v}{ITEM_STATS.get(k, ('', ''))[1]}"}
                for k, v in stats.items()
                if isinstance(v, (int, float))
            ]
        recipe = [r for r in entry.get("recipe") or [] if isinstance(r, str)]
        if recipe and not item.get("from"):
            # "B. F. Sword" on the wiki is Data Dragon's "B.F. Sword".
            local = {squash(k): v for k, v in (item_names or {}).items()}
            item["from"] = [local.get(squash(r), r) for r in recipe]
        filled += 1
    return filled
