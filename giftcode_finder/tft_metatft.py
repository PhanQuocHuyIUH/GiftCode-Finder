"""A TFT season from MetaTFT's game data (https://www.metatft.com/tables).

Since set 19 TFT runs on its own (Unreal) client: Community Dragon does not
read it and Riot's Data Dragon has names and icons but no stats. MetaTFT reads
the new client and publishes one file per season and language, with every
champion's stats and ability, every trait, item and augment, in the game's own
translation (Vietnamese included):

    https://data.metatft.com/lookups/TFTSet19_latest_vi_vn.json

Texts carry tags instead of numbers: ``<TFTCurveTable row="Damage"/>`` reads a
row of the unit's curve table (one value per star level, or per breakpoint),
``<TFTAttribute attributeID="..."/>`` a value the file already worked out.
They are filled in here, and the file is turned into Community Dragon's shape
so the rest of the code (stat sheets, names in the patch notes) reads it as it
reads the older seasons.
"""

from __future__ import annotations

import re

from .tft_db import _num

LOOKUPS = "https://data.metatft.com/lookups"

# Stat icons in the texts, as words (the same words tft_db uses for older seasons).
ICONS = {
    "icon.ap": "SMPT",
    "icon.ad": "SMCK",
    "icon.health": "Máu",
    "icon.as": "Tốc đánh",
    "icon.armor": "Giáp",
    "icon.mr": "Kháng phép",
    "icon.mana": "Năng lượng",
    "icon.manaregen": "Hồi năng lượng",
    "icon.critchance": "Chí mạng",
    "icon.critdmg": "Sát thương chí mạng",
    "icon.damageamp": "Khuếch đại sát thương",
    "icon.omnivamp": "Hút máu toàn phần",
    "icon.dura": "Chống chịu",
    "icon.coin": "Vàng",
}
TAG = re.compile(r"<\s*(TFTCurveTable|TFTAttribute|img)\b([^>]*?)/?>", re.I)
ATTR = re.compile(r"([\w-]+)\s*=\s*\"([^\"]*)\"")
STARS = (1, 2, 3)


def url(base: str, set_number: int, locale: str) -> str:
    return f"{base.rstrip('/')}/TFTSet{set_number}_latest_{locale.lower()}.json"


def has_set(raw, set_number: int) -> bool:
    if not isinstance(raw, dict) or not raw.get("units"):
        return False
    meta = raw.get("_metadata") or {}
    return str(meta.get("set") or "") == f"TFTSet{set_number}"


def step(curve: dict | None, row: str | None, column: int = 1, linear: bool = False):
    """A curve table row at ``column`` (star level or breakpoint). Rows are
    keyed curves. A champion's (per star level) hold a key's value up to the
    next key: [[1, 2], [3, 30]] reads 2/2/30, as 5-cost 3-star values are
    (Sona stuns 2/2/30 seconds). A trait's (``linear``, per breakpoint) run
    in straight lines between keys: [[0, 0], [2, 0.4]] reads 0.2 at the first
    breakpoint (Hitmaker, Arcanist, Encore would do nothing there otherwise)."""
    if not curve or not row:
        return None
    points = curve.get(row)
    if points is None:
        lowered = row.strip().lower()
        points = next((v for k, v in curve.items() if str(k).strip().lower() == lowered), None)
    if not isinstance(points, list):
        return None
    keys = sorted(
        (float(p[0]), float(p[1]))
        for p in points
        if isinstance(p, list) and len(p) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in p)
    )
    if not keys:
        return None
    if column <= keys[0][0]:
        return keys[0][1]
    for (x0, y0), (x1, y1) in zip(keys, keys[1:]):
        if x0 <= column < x1:
            return y0 + (y1 - y0) * (column - x0) / (x1 - x0) if linear else y0
    return keys[-1][1]


def _formatted(value: float, fmt: str | None, precision: str | None) -> tuple[float, bool]:
    fmt = (fmt or "").strip().lower()
    if fmt in ("percent", "p"):
        return value * 100, True
    if fmt in ("percentminusone", "minus1"):
        return (value - 1) * 100, True
    if fmt == "invertedpercent":
        return (1 - value) * 100, True
    return value, False


def _joined(values: list) -> str:
    texts = [_num(v) for v in values if isinstance(v, (int, float))]
    if not texts:
        return "?"
    return texts[0] if len(set(texts)) == 1 else "/".join(texts)


def _icon_words(icon: str | None) -> str:
    words = [ICONS.get(part.strip().lower(), "") for part in (icon or "").split(",")]
    return "+".join(w for w in words if w)


def _scaling(calc: dict | None) -> set[str]:
    return {t.get("scaling") for t in (calc or {}).get("terms") or [] if isinstance(t, dict) and t.get("type") == "scaled"}


def render(text: str | None, entry: dict, per_star: bool = False, extra: dict | None = None, linear: bool = False) -> str:
    """``text`` with its tags replaced by numbers (game markup otherwise kept,
    for tft_db.clean). ``per_star``: a champion's text, whose curve rows read
    "1★/2★/3★"; elsewhere a row reads at its ``column`` (a trait breakpoint,
    ``linear``: see step) or 1."""
    if not text:
        return ""
    curves = [c for c in (extra, entry.get("curveValues"), entry.get("curveTable")) if isinstance(c, dict)]
    ability = entry.get("ability") if isinstance(entry.get("ability"), dict) else {}
    values = {**(entry.get("attributeValues") or {}), **(ability.get("attributeValues") or {})}
    calcs = {**(entry.get("attributeCalcs") or {}), **(ability.get("attributeCalcs") or {})}

    def lookup(row: str | None, column: int):
        for curve in curves:
            found = step(curve, row, column, linear)
            if found is not None:
                return found
        return None

    def sub(match: re.Match) -> str:
        kind = match[1].lower()
        attrs = {k.lower(): v for k, v in ATTR.findall(match[2])}
        if kind == "img":
            words = _icon_words(attrs.get("id"))
            return "★" if (attrs.get("id") or "").lower() == "icon.star" else (f" {words} " if words else "")
        rest = match.string[match.end():]
        icon = _icon_words(attrs.get("icon"))
        if kind == "tftcurvetable":
            columns = [int(attrs["column"])] if str(attrs.get("column", "")).isdigit() else (STARS if per_star else (1,))
            raw = [lookup(attrs.get("row"), c) for c in columns]
            if all(v is None for v in raw) and attrs.get("fallbackrow"):
                raw = [lookup(attrs["fallbackrow"], c) for c in columns]
            if all(v is None for v in raw):
                return "?"
            pairs = [_formatted(v, attrs.get("format"), attrs.get("precision")) for v in raw if v is not None]
            percent = pairs[0][1]
            text = _joined([v for v, _ in pairs])
        else:
            key = attrs.get("attributeid") or ""
            numbers = values.get(key)
            if not key or re.search(r"\.Stack\d*$", key, re.I) or not isinstance(numbers, list):
                return "?"  # a counter only shown in a game: tft_db.clean drops it
            numbers = [n for n in numbers if isinstance(n, (int, float))][: len(STARS)]
            if not numbers:
                return "?"
            parts = _split(calcs.get(key))
            if parts:  # "70/105/5000% SMCK + 10/15/999 SMPT" rather than their sum
                return parts
            fmt = attrs.get("format")
            if not fmt and 0 < numbers[0] < 1:
                fmt = "percent"
            pairs = [_formatted(n, fmt, attrs.get("precision")) for n in numbers]
            percent = pairs[0][1]
            text = _joined([v for v, _ in pairs])
            if not percent and "AttackDamage" in _scaling(calcs.get(key)):
                percent = True  # "120/180/270% SMCK": a share of Attack Damage
        if percent and not rest.lstrip().startswith("%"):
            text += "%"
        return f"{text} ({icon})" if icon else text

    # A variant shown only while a condition is not met (EDM's "inactive" text) is dropped.
    text = re.sub(r"<TFTConditionalStyle\b[^>]*(?<![A-Za-z])activeStyle=\"hide\"[^>]*>.*?</>", "", text, flags=re.S | re.I)
    # "<img id="icon.AD"/><img id="icon.AP"/>" reads "SMCK+SMPT".
    text = re.sub(
        r"(?:<img\s+id=\"[\w.]+\"\s*/?>\s*){2,}",
        lambda m: f'<img id="{",".join(re.findall(r"id=\"([\w.]+)\"", m[0]))}"/> ',
        text,
    )
    out = TAG.sub(sub, text)
    out = re.sub(r"\{[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+\}", "", out)  # unresolved game keys
    return out.replace("\r\n", "\n").replace("\r", "\n")


SCALINGS = {"AttackDamage": ("SMCK", True), "AbilityPower": ("SMPT", False)}


def _split(calc: dict | None) -> str | None:
    """A value scaling with both Attack Damage and Ability Power, term by term."""
    terms = [t for t in (calc or {}).get("terms") or [] if isinstance(t, dict)]
    scaled = [t for t in terms if t.get("type") == "scaled" and t.get("scaling") in SCALINGS]
    if len(scaled) < 2 or len(scaled) != len(terms) or any(t.get("op") != "add" for t in terms):
        return None
    out = []
    for term in scaled:
        word, percent = SCALINGS[term["scaling"]]
        numbers = [n for n in term.get("coefficient") or [] if isinstance(n, (int, float))][: len(STARS)]
        if not numbers:
            return None
        out.append(f"{_joined(numbers)}{'%' if percent else ''} {word}")
    return " + ".join(out)


def _label(desc: str) -> str:
    return re.sub(r"<[^>]+>", "", desc.split(":", 1)[0]).strip()


def _stats_line(entry: dict) -> list[dict]:
    """An item's stat line ("<TFTCurveTable row="Health" icon="icon.Health" type="stat"/>") as stats."""
    stats = []
    for match in TAG.finditer(entry.get("statLine") or ""):
        attrs = {k.lower(): v for k, v in ATTR.findall(match[2])}
        label = _icon_words(attrs.get("icon"))
        if match[1].lower() != "tftcurvetable" or not label:
            continue
        value = step(entry.get("curveValues"), attrs.get("row")) if entry.get("curveValues") else None
        if value is None:
            value = step(entry.get("curveTable"), attrs.get("row"))
        if not value:
            continue
        number, percent = _formatted(value, attrs.get("format"), attrs.get("precision"))
        stats.append({"label": label[0].upper() + label[1:], "value": f"{_num(number)}{'%' if percent else ''}"})
    return stats


def item_kind(raw: dict) -> str:
    """completed, component, radiant, artifact, emblem, support, mechanic or consumable, from the item's tags."""
    tags = {str(t).lower() for t in [*(raw.get("tags") or []), *(raw.get("itemTags") or [])]}

    def tagged(*names):
        return any(t == n or t.startswith(n + ".") for t in tags for n in names)

    if tagged("radiant", "item.equippable.item.radiant", "item.equippable.consumable.radiant"):
        return "radiant"
    if tagged("artifact", "item.equippable.item.artifact"):
        return "artifact"
    if tagged("emblem", "item.equippable.item.emblem"):
        return "emblem"
    if tagged("item.equippable.item.support"):
        return "support"
    if tagged("component", "item.equippable.item.component"):
        return "component"
    if tagged("consumable", "item.equippable.consumable"):
        return "consumable"
    if len(raw.get("composition") or []) == 2:
        return "completed"
    return "mechanic"


TIERS = {"silver": 1, "gold": 2, "prismatic": 3}


def to_game_data(raw: dict, set_number: int, icons: dict | None = None, set_name: str | None = None) -> dict:
    """MetaTFT's file in Community Dragon's shape, texts filled in.

    ``icons``: {apiName: image URL}, from Data Dragon (whose ids are the same):
    MetaTFT names textures, not files."""
    icons = icons or {}

    def icon(entry: dict, *fallbacks):
        return icons.get(entry.get("apiName")) or next((f for f in fallbacks if f), None)

    champions = []
    for unit in raw.get("units") or []:
        if not isinstance(unit, dict) or not unit.get("shopUnit") or not unit.get("name") or not unit.get("traits"):
            continue
        ability = unit.get("ability") or {}
        variables = []
        for row in ability.get("footer") or []:
            if not isinstance(row, dict) or row.get("show") is False or not row.get("desc"):
                continue
            if ":" not in row["desc"]:
                continue
            text = render(row["desc"].split(":", 1)[1].split(" = ")[0], unit, per_star=True, extra=row.get("curveValues"))
            value = " ".join(re.sub(r"<[^>]+>", "", text).split())
            if _label(row["desc"]) and re.search(r"\d", value):
                variables.append({"name": _label(row["desc"]), "text": value})
        champions.append(
            {
                "apiName": unit["apiName"],
                "name": unit["name"],
                "en": unit.get("en_name"),
                "cost": unit.get("cost"),
                "traits": [t for t in unit.get("traits") or [] if isinstance(t, str)],
                "role": unit.get("role"),
                "squareIcon": icon(unit),
                "tileIcon": icon(unit),
                "stats": unit.get("stats") or {},
                "ability": {"name": ability.get("name"), "desc": render(ability.get("desc"), unit, per_star=True), "icon": None, "variables": [], "rows": variables},
            }
        )
    traits = []
    for trait in raw.get("traits") or []:
        if not isinstance(trait, dict) or not trait.get("name"):
            continue
        # A breakpoint of 0 units is a stub of the game's ("Placeholder so validation lets me…").
        effects = [e for e in trait.get("effects") or [] if isinstance(e, dict) and (e.get("minUnits") or 0) > 0 and "placeholder" not in str(e.get("desc") or "").lower()]
        rows = [f"<row>{render(e.get('desc'), trait, linear=True)}</row>" for e in effects if e.get("desc")]
        traits.append(
            {
                "apiName": trait["apiName"],
                "name": trait["name"],
                "en": trait.get("en_name"),
                "icon": icon(trait),
                "desc": render(trait.get("desc"), trait, linear=True) + "".join(rows),
                "effects": [{"minUnits": e.get("minUnits"), "maxUnits": e.get("maxUnits"), "style": e.get("style"), "variables": {}} for e in effects if e.get("desc")],
            }
        )
    items = []
    seen: set[str] = set()
    # "armory_items": consumables handed out as rewards (stat boosters, Ionic Spark's gifts...).
    for item in [*(raw.get("items") or []), *(raw.get("armory_items") or [])]:
        if not isinstance(item, dict) or not item.get("name") or not item.get("apiName") or item["apiName"] in seen:
            continue
        seen.add(item["apiName"])
        items.append(
            {
                "apiName": item["apiName"],
                "name": item["name"],
                "en": item.get("en_name"),
                "icon": icon(item, f"https://cdn.metatft.com/file/metatft/items/{item['apiName'].lower()}.png"),
                "desc": render(item.get("desc"), item),
                "stats": _stats_line(item),
                "composition": [c for c in item.get("composition") or [] if isinstance(c, str)],
                "associatedTraits": [],
                "unique": bool(item.get("unique")),
                "effects": {},
                "kind": item_kind(item),
            }
        )
    augments = []
    for aug in raw.get("augments") or []:
        if not isinstance(aug, dict) or not aug.get("name") or not aug.get("apiName"):
            continue
        rounds = [r for r in aug.get("rounds") or [] if r in ("2-1", "3-2", "4-2")]
        augments.append(
            {
                "apiName": aug["apiName"],
                "name": aug["name"],
                "en": aug.get("en_name"),
                # MetaTFT names an augment's picture after its texture.
                "icon": icon(aug, f"https://cdn.metatft.com/file/metatft/augments/{aug['icon'].lower()}.png" if aug.get("icon") else None),
                "desc": render(aug.get("desc"), aug),
                "effects": {},
                "augment": True,
                "tier": TIERS.get(str(aug.get("rarity") or "").lower()),
                # No round: an augment another one turns into, or only handed out.
                "stages": rounds,
                "pool": bool(rounds),
            }
        )
    return {
        "setData": [
            {
                "number": set_number,
                "name": set_name,
                "champions": champions,
                "traits": traits,
                "items": [i["apiName"] for i in items],
                "augments": [a["apiName"] for a in augments],
                "source": "MetaTFT",
                "release": (raw.get("_metadata") or {}).get("release"),
            }
        ],
        "items": items + augments,
    }


def icons_from(game_data: dict | None) -> dict:
    """{apiName: icon URL} of game data in Community Dragon's shape (Data Dragon's)."""
    out = {}
    if not isinstance(game_data, dict):
        return out
    for entry in game_data.get("setData") or []:
        for kind in ("champions", "traits"):
            for e in entry.get(kind) or []:
                if isinstance(e, dict) and e.get("apiName"):
                    out[e["apiName"]] = e.get("squareIcon") or e.get("tileIcon") or e.get("icon")
    for e in game_data.get("items") or []:
        if isinstance(e, dict) and e.get("apiName") and e.get("icon"):
            out[e["apiName"]] = e["icon"]
    return {k: v for k, v in out.items() if v}
