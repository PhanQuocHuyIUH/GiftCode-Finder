"""Teamfight Tactics patch notes: every buff, nerf and change, patch by patch.

Riot posts each patch's notes as an article. This module lists those articles,
reads each one and turns its bullet points into structured changes::

    {"subject": "Ahri", "stat": "Mana", "before": "0/60", "after": "0/50",
     "dir": "buff", "kind": "champions", ...}

``dir`` is worked out from the numbers (lower mana or cooldown is a buff,
higher damage is a buff) unless the heading already says "Buffs"/"Nerfs".
Names of champions, traits, items and augments (and their icons) come from
Community Dragon, so a line like "Ahri Mana: 0/60 ⇒ 0/50" knows that "Ahri"
is the champion and "Mana" the stat.

The history lives in ``data/tft.json``: articles are read once, so earlier
patches stay on the site after Riot's listing drops them.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import yaml
from bs4 import BeautifulSoup, NavigableString, Tag

from .config import ConfigError
from .fetch import Fetcher

# Bump when parsing changes: every patch still listed by Riot is then read again.
PARSER_VERSION = 7
KINDS = ("champions", "traits", "items", "augments", "mechanics", "modes", "fixes", "other")
DIRS = ("buff", "nerf", "adjust", "new", "removed", "fix")

ARROW = re.compile(r"\s*(?:⇒|=>|→|->|➔|➜|⟶|⮕|»)\s*")
NUMBER = re.compile(r"-?\d+(?:[.,]\d+)*")
VERSION_IN_TITLE = re.compile(r"(?<![\d.])(\d{1,2})\.(\d{1,2})([a-z])?(?![\d.])", re.I)
VERSION_IN_URL = re.compile(r"(?:patch|cap-nhat|phien-ban|ban)-(\d{1,2})-(\d{1,2})([a-z])?(?=-|/|$)", re.I)
NOT_NOTES = re.compile(r"preview|xem trước|xem-truoc|rundown|tóm tắt trước|teaser", re.I)
TIER = re.compile(
    r"^(?:tier|bậc|cấp|tướng|champions?|units?)\s*\d\b|^\d\s*[-–]?\s*(?:cost|vàng|gold|tiền)\b|^\d\s*★|^[1-5]\s*$",
    re.I,
)
# A ", " that starts another "Stat: old ⇒ new" in the same bullet.
MULTI_SPLIT = re.compile(r"[,;]\s+(?=[^,;⇒>]{2,60}:\s*[^⇒]{1,60}?(?:⇒|=>|→|->))")
MIDPATCH_HEAD = re.compile(r"giữa phiên bản|mid-?patch|b-?patch|bản vá nhanh|hotfix|cập nhật phiên bản \d+\.\d+[a-z]\b|\b\d+\.\d+[b-z]\b", re.I)
HOTFIX_LETTER = re.compile(r"\b\d+\.\d+([b-z])\b", re.I)
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
DATE_HEAD = re.compile(
    r"^(?:ngày|day|date)?\s*\d{1,2}\s*/\s*\d{1,2}(?:\s*/\s*\d{2,4})?$|^(?:ngày|day)\s+\d"
    r"|^(?:" + "|".join(MONTHS) + r")\s+\d{1,2}(?:st|nd|rd|th)?$",  # "DECEMBER 8TH" in the English notes
    re.I,
)
HIGHLIGHTS = re.compile(r"highlight|tiêu điểm|điểm nhấn", re.I)
BUFF_HEAD = re.compile(r"\bbuffs?\b|tăng sức mạnh|được tăng|tăng cường", re.I)
NERF_HEAD = re.compile(r"\bnerfs?\b|giảm sức mạnh|bị giảm|suy yếu", re.I)
NEW_LINE = re.compile(r"^(?:new|mới|thêm mới|bổ sung)\b[:\s!]|^(?:new|mới)\s*[-–:]", re.I)
REMOVED_LINE = re.compile(r"\b(?:removed|disabled|no longer|loại bỏ|gỡ bỏ|xóa bỏ|xoá bỏ|bị loại|vô hiệu|không còn)\b", re.I)
# For these stats a smaller number is better for whoever owns them.
LOWER_IS_BETTER = re.compile(
    r"\bmana\b|năng lượng|cooldown|hồi chiêu|cast time|thời gian (?:niệm|tung|vận)|\bdelay\b|độ trễ|"
    r"lockout|\bcosts?\b|\bprice\b|\bgiá\b|chi phí|reroll|\bxp\b|kinh nghiệm cần|"
    r"wind-?up|channel(?:ing)? time",
    re.I,
)
# ...unless it is something given back: "Mana Refund", "Starting Mana", "Hồi năng lượng".
MORE_IS_BETTER = re.compile(
    r"refund|regen|restor|gain|grant|start(?:ing)?|reduction|giảm|hồi(?! chiêu)|hoàn|nhận|khởi đầu|ban đầu|gold|vàng",
    re.I,
)

# Which section a heading opens. Checked in this order; English and Vietnamese.
SECTION_KINDS = [
    ("fixes", r"\bbugs?\b|sửa lỗi|lỗi\b"),
    ("mechanics", r"hệ thống|\bsystems?\b"),
    ("augments", r"augment|lõi|nâng cấp|anomal|dị biến"),
    ("traits", r"trait|tộc|(?<!\w)hệ(?!\w)|origin|\bclass"),
    ("items", r"\bitems?\b|trang bị|emblem|(?<!\w)ấn(?!\w)|artifact|tạo tác|radiant|ánh sáng|component|mảnh ghép"),
    ("champions", r"champion|\bunits?\b|tướng|đơn vị|tier \d|\d-cost"),
    ("modes", r"double up|hyper roll|tranh tài|siêu tốc|chế độ|\bmodes?\b|ranked|xếp hạng|revival|tái hiện|tocker"),
    (
        "mechanics",
        r"mechanic|gameplay|cơ chế|lối chơi|econom|kinh tế|portal|cổng|encounter|"
        r"big change|large change|small change|thay đổi lớn|thay đổi nhỏ|player damage|sát thương người chơi|loot|"
        r"chiến lợi phẩm|carousel|vòng quay|odds|tỉ lệ|tỷ lệ|shop|cửa hàng|pve|creep|quái",
    ),
]
SECTION_KINDS = [(kind, re.compile(pattern, re.I)) for kind, pattern in SECTION_KINDS]
# Sections about skins, videos and such: no balance changes to show.
SKIP_SECTIONS = re.compile(
    r"vật phẩm trang trí|trang phục|cosmetic|skins?\b|phim ngắn|cinematic|teaser|video|lịch trình phát triển|roadmap|"
    r"cấu hình|\bspecs?\b|bài viết liên quan|related articles|riot client|đăng nhập qr|gói đặt mua|pre-?order|"
    r"\bpass\b|chapter|thông báo đtcl|bản đồ sao|star map|tàng thư|linh thú|little legend|chưởng lực|ghi chú hiệu năng|"
    r"performance note",
    re.I,
)
# "VẬT PHẨM TRANG TRÍ ĐẠI NGÀN KỲ BÍ" in a set's first patch names the set.
SET_NAME_HEAD = re.compile(
    r"^(?:phim ngắn|vật phẩm trang trí|lịch trình phát triển|teaser (?:&|và) video lịch trình phát triển)\s+(?P<vi>.+)$"
    r"|^(?P<en>.+?)\s+(?:cinematic|cosmetics)$",
    re.I,
)
NOT_SET_NAME = re.compile(r"chuyển đổi|khả dụng|được|sẽ|transferred|available|vault", re.I)


@dataclass
class TftConfig:
    listings: list[str]
    max_patches: int = 40
    names_url: str | None = None
    asset_base: str = "https://raw.communitydragon.org/latest/game/"
    # Riot's Data Dragon: names and icons of a season Community Dragon lacks (set 19 on).
    ddragon: str | None = "https://ddragon.leagueoflegends.com"
    # League of Legends Wiki (MediaWiki API): stats, abilities and traits of a season
    # only Data Dragon has (it has no stats).
    lolwiki: str | None = "https://wiki.leagueoflegends.com/en-us/api.php"
    # MetaTFT's game data (https://www.metatft.com/tables): stats, abilities, traits,
    # items and augments of a season Community Dragon lacks, in Vietnamese.
    metatft: str | None = "https://data.metatft.com/lookups"
    sets: dict = field(default_factory=dict)
    min_version: str | None = None
    db_locale: str = "vi_vn"


def load_tft_config(path: str | Path) -> TftConfig | None:
    path = Path(path)
    if not path.exists():
        return None
    try:
        raw = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("tft") or {}
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"Không đọc được {path}: {exc}") from exc
    listings = raw.get("listings") or []
    if not listings or not all(isinstance(u, str) and u.startswith("http") for u in listings):
        raise ConfigError(f"{path}: 'tft.listings' phải là danh sách link trang patch notes")
    return TftConfig(
        listings=listings,
        max_patches=int(raw.get("max_patches", 40)),
        names_url=raw.get("names_url"),
        asset_base=raw.get("asset_base") or TftConfig.asset_base,
        ddragon=raw["ddragon"] if "ddragon" in raw else TftConfig.ddragon,
        lolwiki=raw["lolwiki"] if "lolwiki" in raw else TftConfig.lolwiki,
        metatft=raw["metatft"] if "metatft" in raw else TftConfig.metatft,
        sets={str(k): str(v) for k, v in (raw.get("sets") or {}).items()},
        min_version=str(raw["min_version"]) if raw.get("min_version") else None,
        db_locale=str(raw.get("db_locale") or "vi_vn"),
    )


# --- Listing ----------------------------------------------------------------


@dataclass
class Article:
    url: str
    title: str
    version: str
    published_at: str | None = None
    image: str | None = None
    locale: str | None = None


def version_of(title: str, url: str) -> str | None:
    match = VERSION_IN_TITLE.search(title or "")
    if not match:
        match = VERSION_IN_URL.search(urlparse(url).path)
    if not match:
        return None
    major, minor, letter = match.groups()
    return f"{int(major)}.{int(minor)}{(letter or '').lower()}"


def version_key(version: str) -> tuple:
    match = re.match(r"(\d+)\.(\d+)([a-z]?)", version)
    return (int(match[1]), int(match[2]), match[3]) if match else (0, 0, version)


def _walk_json(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk_json(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_json(child)


def _next_data(soup: BeautifulSoup):
    tag = soup.find("script", id="__NEXT_DATA__")
    if not tag or not tag.string:
        return None
    try:
        return json.loads(tag.string)
    except ValueError:
        return None


def _json_url(node: dict) -> str | None:
    action = node.get("action")
    if isinstance(action, dict):
        payload = action.get("payload")
        if isinstance(payload, dict) and isinstance(payload.get("url"), str):
            return payload["url"]
    for key in ("url", "href", "link"):
        value = node.get(key)
        if isinstance(value, str):
            return value
        if isinstance(value, dict) and isinstance(value.get("url"), str):
            return value["url"]
    return None


def _json_image(node: dict) -> str | None:
    for key in ("media", "image", "banner", "thumbnail"):
        value = node.get(key)
        if isinstance(value, dict) and isinstance(value.get("url"), str):
            return value["url"]
        if isinstance(value, str) and value.startswith("http"):
            return value
    return None


def _is_notes(title: str, url: str) -> bool:
    text = f"{title} {url}"
    if NOT_NOTES.search(text):
        return False
    return bool(re.search(r"patch|cập nhật|cap-nhat|phiên bản|phien-ban|notes|ghi chú", text, re.I))


def _locale(url: str) -> str | None:
    match = re.match(r"/([a-z]{2}-[a-z]{2})/", urlparse(url).path)
    return match[1] if match else None


def parse_listing(html: str, base_url: str) -> list[Article]:
    """Patch note articles linked from a Riot news page, newest first."""
    soup = BeautifulSoup(html, "html.parser")
    found: dict[str, Article] = {}

    def add(url, title, date=None, image=None):
        if not url or not title:
            return
        url = urljoin(base_url, url)
        title = " ".join(str(title).split())
        version = version_of(title, url)
        if not version or not _is_notes(title, url):
            return
        old = found.get(version)
        if old is None:
            found[version] = Article(url, title, version, date, image, _locale(url))
        elif old.url != url and date and old.published_at and date[:10] > old.published_at[:10]:
            # Riot reused a number ("13.6" in 2023 and in 2025): keep the newer article.
            found[version] = Article(url, title, version, date, image or old.image, _locale(url))
        elif old.url == url:
            old.published_at = old.published_at or date
            old.image = old.image or image

    data = _next_data(soup)
    if data is not None:
        for node in _walk_json(data):
            title = node.get("title")
            if isinstance(title, str):
                add(_json_url(node), title, node.get("publishedAt") or node.get("date"), _json_image(node))
    for link in soup.find_all("a", href=True):
        heading = link.find(["h2", "h3", "h4"]) or link.find(attrs={"data-testid": re.compile("title")})
        title = heading.get_text(" ", strip=True) if heading else link.get("aria-label") or link.get_text(" ", strip=True)
        stamp = link.find("time")
        image = link.find("img")
        add(
            link["href"],
            title,
            stamp.get("datetime") if stamp else None,
            (image.get("src") or image.get("data-src")) if image else None,
        )
    return sorted(found.values(), key=lambda a: version_key(a.version), reverse=True)


# --- Names and icons (Community Dragon) --------------------------------------


@dataclass
class Names:
    """Known names, longest first, so "Kai'Sa" wins over "Kai"."""

    entries: list[tuple[str, str, str | None]] = field(default_factory=list)  # (lower name, kind, icon)
    display: dict[str, str] = field(default_factory=dict)

    def match(self, text: str):
        """The known name ``text`` starts with: (name, kind, icon, rest)."""
        low = text.lower()
        for name, kind, icon in self.entries:
            if low.startswith(name) and (len(low) == len(name) or not low[len(name)].isalnum()):
                return self.display[name], kind, icon, text[len(name):].strip(" :,–-")
        return None

    def find(self, text: str):
        low = text.lower().strip(" :")
        bare = re.sub(r"\s*\([^)]*\)$", "", low)
        for name, kind, icon in self.entries:
            if low == name or bare == name:
                return (self.display[name] if low == name else text.strip(" :")), kind, icon
        return None


def _asset(path: str | None, base: str) -> str | None:
    if not path or not isinstance(path, str):
        return None
    if path.strip().startswith("http"):  # Data Dragon's file names are case-sensitive
        return path.strip()
    path = path.strip().lower()
    path = re.sub(r"\.(tex|dds)$", ".png", path)
    return base + path.lstrip("/")


def build_names(data: dict, set_number: int | None, base: str) -> Names:
    names = Names()
    seen: dict[str, tuple[str, str | None]] = {}

    def add(name, kind, icon):
        if not isinstance(name, str):
            return
        clean = " ".join(re.sub(r"<[^>]+>", "", name).split())
        low = clean.lower()
        if len(low) < 2 or low in seen:
            return
        seen[low] = (kind, _asset(icon, base))
        names.display[low] = clean

    sets = data.get("setData") or []
    if isinstance(data.get("sets"), dict):
        sets = sets + list(data["sets"].values())
    numbers = [s.get("number") for s in sets if isinstance(s, dict) and isinstance(s.get("number"), int)]
    wanted = set_number if set_number in numbers else (max(numbers) if numbers else None)
    for entry in sets:
        if not isinstance(entry, dict) or entry.get("number") != wanted:
            continue
        for champ in entry.get("champions") or []:
            if isinstance(champ, dict) and (champ.get("traits") or champ.get("ddragon")):
                add(champ.get("name"), "champions", champ.get("squareIcon") or champ.get("tileIcon") or champ.get("icon"))
        for trait in entry.get("traits") or []:
            if isinstance(trait, dict):
                add(trait.get("name"), "traits", trait.get("icon"))
    for item in data.get("items") or []:
        if not isinstance(item, dict):
            continue
        api = str(item.get("apiName") or "")
        icon = str(item.get("icon", "")).lower()
        kind = "augments" if "augment" in api.lower() or "/augments/" in icon or "/tft-augment/" in icon else "items"
        add(item.get("name"), kind, item.get("icon"))
    names.entries = sorted(((low, kind, icon) for low, (kind, icon) in seen.items()), key=lambda e: -len(e[0]))
    return names


# --- Article ----------------------------------------------------------------


@dataclass
class _Section:
    title: str
    kind: str
    mid: bool = False  # a mid-patch update ("B-patch") added after the patch went live
    notes: list[str] = field(default_factory=list)
    changes: list[dict] = field(default_factory=list)


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if isinstance(node, Tag) else " ".join(str(node).split())


def _own_text(li: Tag) -> str:
    """Text of ``li`` without its nested lists."""
    parts = []
    for child in li.children:
        if isinstance(child, Tag) and child.name in ("ul", "ol"):
            continue
        parts.append(child.get_text(" ", strip=True) if isinstance(child, Tag) else str(child))
    return " ".join(" ".join(parts).split())


def _numbers(text: str) -> list[float]:
    values = []
    for raw in NUMBER.findall(text):
        # "1.000" (Vietnamese) and "1,000" (English) are thousands; "0,5" and "0.5" are halves.
        if re.fullmatch(r"-?\d{1,3}(?:[.,]\d{3})+", raw):
            raw = re.sub(r"[.,]", "", raw)
        values.append(float(raw.replace(",", ".")))
    return values


def direction(stat: str, before: str, after: str) -> str:
    """"buff", "nerf" or "adjust" from the numbers on each side of the arrow."""
    old, new = _numbers(before), _numbers(after)
    if not old or not new:
        return "adjust"
    if len(old) == len(new):
        ups = sum(n > o for o, n in zip(old, new))
        downs = sum(n < o for o, n in zip(old, new))
        if ups and downs:
            return "adjust"
        trend = 1 if ups else -1 if downs else 0
    else:
        trend = (sum(new) / len(new) > sum(old) / len(old)) - (sum(new) / len(new) < sum(old) / len(old))
    if trend == 0:
        return "adjust"
    if LOWER_IS_BETTER.search(stat or "") and not MORE_IS_BETTER.search(stat or ""):
        trend = -trend
    return "buff" if trend > 0 else "nerf"


def _day_month(text: str | None) -> str | None:
    match = re.search(r"(\d{1,2})\s*/\s*(\d{1,2})", text or "")
    if match:
        return f"{int(match[1]):02d}/{int(match[2]):02d}"
    match = re.search(r"(" + "|".join(MONTHS) + r")\s+(\d{1,2})", text or "", re.I)
    return f"{int(match[2]):02d}/{MONTHS.index(match[1].lower()) + 1:02d}" if match else None


def hotfixes(changes: list[dict], version: str, published: str | None) -> list[dict]:
    """Name the mid-patch updates "18.5b", "18.5c"... by date and tag their changes.

    A change carries ``mid`` (a date "22/10", a letter "b" or "?"); this turns
    it into ``hotfix`` (the letter) and returns one entry per update, oldest first.
    """
    keys = []
    for change in changes:
        key = change.get("mid")
        if key and key not in keys:
            keys.append(key)
    year = int(published[:4]) if published else None
    month = int(published[5:7]) if published else None

    def when(key):
        match = re.fullmatch(r"(\d{2})/(\d{2})", key)
        if not match or not year:
            return None
        day, mon = int(match[1]), int(match[2])
        return f"{year + (1 if month and mon < month - 6 else 0):04d}-{mon:02d}-{day:02d}"

    dated = sorted(keys, key=lambda k: (when(k) or "9999", keys.index(k)))
    out, used = [], set()
    next_letter = ord("b")
    for key in dated:
        if re.fullmatch(r"[b-z]", key):
            letter = key
        else:
            while chr(next_letter) in used or chr(next_letter) in keys:
                next_letter += 1
            letter = chr(next_letter)
            next_letter += 1
        used.add(letter)
        mine = [c for c in changes if c.get("mid") == key]
        for change in mine:
            change["hotfix"] = letter
            change.pop("mid", None)
        out.append({
            "id": letter,
            "label": f"{version}{letter}",
            "date": when(key),
            "count": len(mine),
            "counts": {d: sum(1 for c in mine if c["dir"] == d) for d in DIRS},
        })
    return sorted(out, key=lambda h: h["id"])


HEADINGS = {
    "mid-patch updates": "Cập nhật giữa phiên bản",
    "traits": "Tộc/Hệ",
    "augments": "Nâng cấp",
    "items": "Trang bị",
    "bug fixes": "Sửa lỗi",
    "balance changes": "Thay đổi cân bằng",
    "known issues": "Sự cố đã biết",
    "systems": "Hệ thống",
    "system changes": "Thay đổi về hệ thống",
    "large changes": "Thay đổi lớn",
    "small changes": "Thay đổi nhỏ",
    "units": "Tướng",
    "champions": "Tướng",
}


def _heading_vi(text: str | None) -> str | None:
    """"2-COST UNITS" -> "Tướng 2 vàng", "BUG FIXES" -> "Sửa lỗi"; others as they are."""
    if not text:
        return text
    low = " ".join(text.lower().split())
    m = re.fullmatch(r"(\d)\s*-?\s*cost\s*(\+)?\s*(?:units|champions)", low)
    if m:
        return f"Tướng {m[1]} vàng" + (" trở lên" if m[2] else "")
    if low in HEADINGS:
        return HEADINGS[low]
    date = _day_month(text) if DATE_HEAD.search(text.strip()) else None
    return date or text


def _name_map(config, set_number: int, src: str | None, dst: str | None, cache: dict, fetcher, result) -> dict[str, str]:
    """{name in ``src``: name in ``dst``} of the season's champions, traits,
    items and augments, matched by their game id (Data Dragon or Community Dragon)."""
    if not src or not dst:
        return {}
    out = {}
    try:
        quiet = lambda *_: None
        a, _ = _game_data(config, src.replace("-", "_"), set_number, cache, fetcher, quiet, result, "")
        b, _ = _game_data(config, dst.replace("-", "_"), set_number, cache, fetcher, quiet, result, "")
    except Exception:
        return {}
    if not a or not b:
        return {}

    def ids(data):
        found = {}
        for entry in data.get("setData") or []:
            if entry.get("number") == set_number:
                for e in [*(entry.get("champions") or []), *(entry.get("traits") or [])]:
                    if isinstance(e, dict) and e.get("apiName") and e.get("name"):
                        found[e["apiName"]] = e["name"]
        for e in data.get("items") or []:
            if isinstance(e, dict) and e.get("apiName") and e.get("name"):
                found.setdefault(e["apiName"], e["name"])
        return found

    there = ids(b)
    for api, name in ids(a).items():
        if api in there and name != there[api]:
            out.setdefault(name, there[api])
    return out


def _term(stat: str, terms: dict[str, str], keep: str = "") -> str | None:
    """A stat name in Riot's Vietnamese: exact, or "Synthwave Shield Amount" as
    the Vietnamese of "Shield Amount" after "Synthwave", a name Riot's
    Vietnamese notes (``keep``, their text) leave in English."""
    low = " ".join(stat.lower().split())
    if low in terms:
        return terms[low]
    words = stat.split()
    for k in range(1, len(words)):
        head, tail = words[:k], " ".join(words[k:]).lower()
        name = " ".join(head)
        if tail in terms and keep and re.search(rf"(?<!\w){re.escape(name.lower())}(?!\w)", keep):
            return f"{terms[tail]} {' '.join(head)}"
    return None


def localize_changes(other: dict, patch: dict, names: dict[str, str], terms: dict[str, str] | None = None) -> dict[str, str]:
    """Put into ``patch``'s language what of ``other`` (the same patch in
    another language) Riot has in it: names of champions, traits, items and
    augments; stat names, matched line by line where both articles have the
    same change; headings and dates. Sentences stay as they are."""
    def key(c):
        return (c.get("before"), c.get("after"))

    mine = {}
    for s in patch.get("sections", []):
        for c in s["changes"]:
            if c.get("stat") and c.get("subject"):
                mine.setdefault((c["subject"], key(c)), c["stat"])
    stats: dict[str, str] = {}
    for s in other.get("sections", []):
        for c in s["changes"]:
            if c.get("stat") and c.get("subject") and not c.get("hotfix"):
                found = mine.get((names.get(c["subject"], c["subject"]), key(c)))
                if found and found.strip().lower() != c["stat"].strip().lower():
                    stats.setdefault(" ".join(c["stat"].lower().split()), found)
    terms = {**(terms or {}), **stats}
    keep = " ".join(
        " ".join(str(c.get(k) or "") for k in ("subject", "stat", "text", "group"))
        for s in patch.get("sections", []) if not s.get("locale") for c in s["changes"]
    ).lower()
    icons = other.get("icons") or {}
    for s in other.get("sections", []):
        s["title"] = _heading_vi(s.get("title"))
        for c in s["changes"]:
            if c.get("subject") in names:
                old = c["subject"]
                c["subject"] = names[old]
                if old in icons:
                    icons.setdefault(c["subject"], icons[old])
            if c.get("stat"):
                c["stat"] = _term(c["stat"], terms, keep) or c["stat"]
            if c.get("group"):
                c["group"] = _heading_vi(c["group"])
            if c.get("date"):
                c["date"] = _day_month(c["date"]) or c["date"]
    return stats


def merge_hotfixes(patch: dict, other: dict) -> list[str]:
    """Add to ``patch`` the mid-patch updates only ``other`` (the same patch in
    another language) has yet; returns their labels. Updates are matched by
    date, so "19.1c" of the English notes stays "19.1c" here."""
    have = {h.get("date") for h in patch.get("hotfixes", [])}
    known_ids = {h["id"] for h in patch.get("hotfixes", [])}
    extra = [h for h in other.get("hotfixes", []) if h.get("date") not in have and h["id"] not in known_ids]
    if not extra:
        return []
    ids = {h["id"] for h in extra}
    sections = []
    for section in other.get("sections", []):
        changes = [c for c in section["changes"] if c.get("hotfix") in ids]
        if changes:
            sections.append({**section, "changes": changes, "notes": section["notes"] if section.get("mid") else [], "locale": other.get("locale")})
    patch["sections"] = sections + patch["sections"]
    patch["hotfixes"] = sorted(patch.get("hotfixes", []) + [{**h, "locale": other.get("locale")} for h in extra], key=lambda h: h["id"])
    changes = [c for s in patch["sections"] for c in s["changes"]]
    patch["counts"] = {d: sum(1 for c in changes if c["dir"] == d) for d in DIRS}
    for name, icon in (other.get("icons") or {}).items():
        patch.setdefault("icons", {}).setdefault(name, icon)
    return [h["label"] for h in extra]


def kind_of(title: str) -> str | None:
    for name, pattern in SECTION_KINDS:
        if pattern.search(title):
            return name
    return None


class _Parser:
    def __init__(self, names: Names | None):
        self.names = names or Names()
        self.sections: list[_Section] = []
        self.section: _Section | None = None
        self.sub: str | None = None  # the h3/h4 above the current list
        self.highlights: str | None = None
        self.highlights_sure = False
        self.icons: dict[str, str] = {}
        self.titles: list[str] = []
        self.subkind: str | None = None  # set by a "Champions"/"Tướng" heading inside a section
        self.date: str | None = None  # "NGÀY 22/10": when a mid-patch change went live
        self.letter: str | None = None  # "15.1B" in a mid-patch heading

    # Sections and headings
    def open_section(self, title: str) -> None:
        self.titles.append(title)
        clean_title = title.strip(" :")
        # "CẬP NHẬT GIỮA PHIÊN BẢN", "CẬP NHẬT PHIÊN BẢN 15.1B", or a bare "NGÀY 20/08".
        mid = bool(MIDPATCH_HEAD.search(clean_title) or DATE_HEAD.search(clean_title))
        self.section = _Section(title, kind_of(title) or "other", mid=mid)
        self.sub = None
        self.subkind = None
        self.date = clean_title if DATE_HEAD.search(clean_title) else None
        letter = HOTFIX_LETTER.search(clean_title)
        self.letter = letter[1].lower() if letter else None
        if not SKIP_SECTIONS.search(title):
            self.sections.append(self.section)

    def current(self) -> _Section:
        if self.section is None:
            self.open_section("Tổng quan")
        return self.section

    # Changes
    def add(self, text: str, subject: str | None = None, group: str | None = None) -> None:
        text = " ".join(text.split())
        if len(text) < 3:
            return
        # "Damage: 700 ⇒ 1.000, Stun: 1,5 giây ⇒ 3 giây": one change per stat.
        if len(ARROW.findall(text)) > 1:
            parts = MULTI_SPLIT.split(text)
            if len(parts) > 1:
                for part in parts:
                    self.add(part, subject, group)
                return
        section = self.current()
        heading = " ".join(filter(None, (section.title, self.sub, group)))
        parts = ARROW.split(text, maxsplit=1)
        stat, before, after = "", "", ""
        if len(parts) == 2:
            left, after = parts
            if ":" in left:
                stat, before = left.rsplit(":", 1)
            else:
                before = left
            stat, before = stat.strip(), before.strip()
        base = self.subkind or section.kind
        kind = base
        icon = None
        generic = base in ("other", "mechanics", "modes")
        # "Ahri Mana" -> subject Ahri, stat Mana.
        if not subject and stat:
            match = self.names.match(stat)
            if match:
                subject, name_kind, icon, stat = match
                kind = name_kind if generic else kind
        if not subject and not stat and len(parts) == 1:
            match = self.names.match(text)
            if match and match[3]:
                subject, name_kind, icon = match[0], match[1], match[2]
                kind = name_kind if generic else kind
        if subject and icon is None:
            known = self.names.find(subject)
            if known:
                subject, name_kind, icon = known
                if generic:
                    kind = name_kind
        if subject and icon:
            self.icons[subject] = icon

        if base == "fixes":
            dir_ = "fix"
        elif NEW_LINE.search(text):
            dir_ = "new"
        elif len(parts) == 1 and REMOVED_LINE.search(text):
            dir_ = "removed"
        elif BUFF_HEAD.search(heading) and not NERF_HEAD.search(heading):
            dir_ = "buff"
        elif NERF_HEAD.search(heading) and not BUFF_HEAD.search(heading):
            dir_ = "nerf"
        elif len(parts) == 2:
            if kind == "champions" and re.fullmatch(r"(?i)cost|giá|giá tiền|bậc", stat):
                dir_ = "adjust"
            else:
                dir_ = direction(stat, before, after)
        else:
            dir_ = "adjust"
        change = {"subject": subject, "stat": stat or None, "before": before or None, "after": after or None,
                  "dir": dir_, "kind": kind}
        if not (before and after):
            change["text"] = text  # otherwise "stat: before ⇒ after" says it all
        if group:
            change["group"] = group
        if self.date:
            change["date"] = self.date.capitalize() if self.date.isupper() else self.date
        if section.mid:
            change["mid"] = self.letter or _day_month(self.date) or "?"
        section.changes.append(change)

    def li(self, li: Tag, subject: str | None, group: str | None) -> None:
        own = _own_text(li)
        nested = [n for n in li.find_all(["ul", "ol"], recursive=False)]
        if nested:
            label = own.strip(" :")
            inner_subject, inner_group = subject, group
            if ARROW.search(own):
                self.add(own, subject, group)
            elif TIER.search(label):
                inner_group = label
            elif label and subject and self.names.find(subject) and not self.names.find(label):
                # "Nidalee" > "Dạng SMCK" > changes: still Nidalee's, in her AD form.
                inner_group = " · ".join(filter(None, (group, label)))
            elif label:
                # "Caitlyn" over its changes: the label is what they are about.
                inner_subject = label
                if subject and subject != label:
                    inner_group = " · ".join(filter(None, (group, subject)))
            for lst in nested:
                self.items(lst.find_all("li", recursive=False), inner_subject, inner_group)
            return
        # "<strong>Ahri</strong>: Mana 0/60 ⇒ 0/50"
        strong = li.find(["strong", "b"], recursive=False)
        if not subject and strong and own.startswith(_text(strong)) and len(_text(strong)) < 40:
            head = _text(strong).strip(" :")
            rest = own[len(_text(strong)):].strip(" :")
            if rest and not ARROW.search(head) and self.names.find(head):
                subject = head
                own = rest if ARROW.search(rest) or ":" not in rest else rest
        self.add(own, subject, group)

    def list(self, node: Tag) -> None:
        subject, group = self._sub_context()
        self.items(node.find_all("li", recursive=False), subject, group)

    def items(self, items: list[Tag], subject: str | None, group: str | None) -> None:
        current, current_group = subject, group
        for i, li in enumerate(items):
            own = _own_text(li)
            nxt = items[i + 1] if i + 1 < len(items) else None
            # A flat list where a bare name ("Đổ Xúc Xắc") heads the lines after it.
            if (
                not li.find(["ul", "ol"], recursive=False)
                and not ARROW.search(own)
                and 0 < len(own) <= 40
                and not re.search(r"[.!?:]$|[.!?] ", own)
                and nxt is not None
                and ARROW.search(_own_text(nxt))
                and not nxt.find(["ul", "ol"], recursive=False)
            ):
                current = own
                current_group = " · ".join(filter(None, (group, subject))) or None
                continue
            self.li(li, current, current_group)

    def heading(self, text: str) -> None:
        text = (text or "").strip(" :")
        # "TƯỚNG", "TỘC/HỆ", "TRANG BỊ"...: a category inside the section, not a subject.
        if DATE_HEAD.search(text):  # "NGÀY 22/10" inside the mid-patch updates
            self.date = text
            if self.section is not None:
                self.section.mid = True
            self.sub = None
            self.subkind = None
            return
        kind = kind_of(text) if text and len(text) <= 40 else None
        # "Huyết Kiếm Ánh Sáng" is an item, not the "Ánh Sáng" (radiant) category:
        # a category starts with its word ("Trang Bị Ánh Sáng", "TƯỚNG: BẬC 2").
        words = text.split()
        if kind and not (kind_of(" ".join(words[:2])) or text.isupper() or ":" in text) and (len(words) > 2 or self.names.find(text)):
            kind = None
        if kind and not TIER.search(text):
            self.subkind = kind
            # "TƯỚNG: BẬC 2" -> champions, grouped as "Bậc 2".
            tail = text.split(":", 1)[1].strip() if ":" in text else ""
            self.sub = (tail.capitalize() if tail.isupper() else tail) or None
            return
        self.subkind = None
        self.sub = text or None

    def walk(self, node: Tag) -> None:
        for child in node.children:
            if isinstance(child, NavigableString):
                continue
            if not isinstance(child, Tag):
                continue
            name = child.name
            if name in ("script", "style", "noscript", "button", "svg"):
                continue
            if name in ("h1", "h2"):
                self.open_section(_text(child))
            elif name in ("h3", "h4", "h5", "h6"):
                self.heading(_text(child))
            elif name in ("ul", "ol"):
                self.list(child)
            elif name == "blockquote":
                note = _text(child)
                if note:
                    self.current().notes.append(note)
            elif name == "table":
                self.table(child)
            elif name == "img":
                self.image(child)
            elif name == "p":
                self.paragraph(child)
            else:
                self.walk(child)

    def _sub_context(self):
        if not self.sub:
            return None, None
        if TIER.search(self.sub) or BUFF_HEAD.search(self.sub) or NERF_HEAD.search(self.sub):
            return None, self.sub
        known = self.names.find(self.sub)
        if known:
            return known[0], None
        # Headings that name a single item/champion are rare; most are groups ("Tinh Linh").
        if self.subkind is None and len(self.sub) <= 30 and not self.sub.isupper() and len(self.sub.split()) <= 3:
            return self.sub, None
        return None, self.sub

    def paragraph(self, p: Tag) -> None:
        for img in p.find_all("img"):
            self.image(img)
        text = _text(p)
        if not text:
            return
        strong = p.find(["strong", "b"])
        nxt = p.find_next_sibling()
        if strong and _text(strong) == text and len(text) <= 60 and not ARROW.search(text):
            self.heading(text)
        # Since set 19 a champion or item is a plain "<p>Huyết Kiếm</p>" above its list.
        elif nxt is not None and nxt.name in ("ul", "ol") and len(text) <= 50 and ":" not in text and not ARROW.search(text) and not text.endswith((".", "!", "?", ")")):
            self.heading(text)
        elif ARROW.search(text):
            self.add(text, *self._sub_context())
        elif self.section is not None and len(text) > 30:
            self.current().notes.append(text)

    def table(self, table: Tag) -> None:
        for row in table.find_all("tr"):
            cells = [_text(c) for c in row.find_all(["td", "th"])]
            cells = [c for c in cells if c]
            if row.find("th") and not row.find("td"):
                continue
            if len(cells) >= 3 and not ARROW.search(" ".join(cells)):
                self.add(f"{cells[0]}: {cells[-2]} ⇒ {cells[-1]}")
            elif cells:
                self.add(": ".join(cells))

    def image(self, img: Tag) -> None:
        src = img.get("src") or img.get("data-src")
        if not src or not src.startswith("http"):
            return
        in_highlights = self.section is not None and HIGHLIGHTS.search(self.section.title)
        if in_highlights and not self.highlights_sure:
            self.highlights, self.highlights_sure = src, True
        elif not self.highlights:
            self.highlights = src


def _blades(soup: BeautifulSoup) -> Tag | None:
    """The article as Riot lays it out since set 19: one "blade" per section
    (its title in a ``bladeheader``) holding "character changes", each with
    an optional title and a rich-text body. Rebuilt as plain headings and
    bodies, the way older articles are written."""
    blades = soup.select("section[data-testid=CharacterChanges]")
    if not blades:
        return None
    out = BeautifulSoup("<div></div>", "html.parser")
    root = out.div
    intro = soup.select_one("section[data-testid=RichTextPatchNotesBlade] [data-testid=rich-text-html]")
    if intro is not None:
        root.append(BeautifulSoup(str(intro), "html.parser"))
    for blade in blades:
        header = blade.select_one("[data-testid=bladeheader]")
        h2 = out.new_tag("h2")
        h2.string = header.get_text(" ", strip=True) if header else ""
        root.append(h2)
        for change in blade.select(".character-change"):
            title = change.select_one("[data-testid=character-ability-title]")
            if title is not None and title.get_text(strip=True):
                h4 = out.new_tag("h4")
                h4.string = title.get_text(" ", strip=True)
                root.append(h4)
            body = change.select_one("[data-testid=character-change-body]")
            if body is not None:
                body = BeautifulSoup(str(body), "html.parser")
                # The blade is the section: its own "TRAITS", "BUG FIXES"... are headings inside it.
                for heading in body.find_all(["h1", "h2"]):
                    heading.name = "h3"
                root.append(body)
    return root if root.find("li") else None


def _container(soup: BeautifulSoup) -> Tag | None:
    blades = _blades(soup)
    if blades is not None:
        return blades
    for selector in ("#patch-notes-container", "[data-testid='rich-text-html']", "article", "main"):
        node = soup.select_one(selector)
        if node and node.find("li"):
            return node
    data = _next_data(soup)
    if data is not None:
        best = ""
        for node in _walk_json(data):
            for value in node.values():
                if isinstance(value, str) and value.count("<li") > best.count("<li"):
                    best = value
        if best.count("<li") >= 5:
            return BeautifulSoup(best, "html.parser")
    return soup.body


def _meta(soup: BeautifulSoup, *names: str) -> str | None:
    for name in names:
        tag = soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"name": name})
        if tag and tag.get("content"):
            return tag["content"]
    return None


def parse_article(html: str, article: Article, names: Names | None = None, sets: dict | None = None) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    container = _container(soup)
    if container is None:
        raise ValueError("không thấy nội dung bài viết")
    parser = _Parser(names)
    parser.walk(container)
    sections = [s for s in parser.sections if s.changes or s.notes]
    changes = [c for s in sections for c in s.changes]
    if len(changes) < 3:
        raise ValueError(f"chỉ đọc được {len(changes)} thay đổi, có thể trang đã đổi giao diện")
    published = article.published_at
    if not published:
        stamp = soup.find("time", attrs={"datetime": True})
        published = _meta(soup, "article:published_time") or (stamp["datetime"] if stamp else None)
        if not published and (data := _next_data(soup)) is not None:
            for node in _walk_json(data):
                if isinstance(node.get("publishedAt"), str):
                    published = node["publishedAt"]
                    break
    title = article.title or _meta(soup, "og:title") or article.version
    major = int(article.version.split(".")[0])
    guess = None
    for heading in parser.titles:
        match = SET_NAME_HEAD.match(heading.strip())
        if match and not NOT_SET_NAME.search(heading):
            name = (match["vi"] or match["en"]).strip()
            guess = name.title() if name.isupper() else name
            break
    counts = {d: sum(1 for c in changes if c["dir"] == d) for d in DIRS}
    fixes = hotfixes(changes, article.version, _iso(published))
    return {
        "version": article.version,
        "set": major,
        "set_name": (sets or {}).get(str(major)) or guess,
        "title": " ".join(title.split()),
        "url": article.url,
        "locale": article.locale,
        "published_at": _iso(published),
        "image": article.image or _meta(soup, "og:image"),
        "highlights": parser.highlights,
        "description": _meta(soup, "og:description", "description"),
        "counts": counts,
        "hotfixes": fixes,
        "icons": parser.icons,
        "sections": [
            {"title": s.title, "kind": s.kind, "mid": s.mid, "notes": s.notes, "changes": s.changes} for s in sections
        ],
    }


def _iso(value: str | None) -> str | None:
    if not value:
        return None
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


# --- History ----------------------------------------------------------------


def load_history(path: str | Path) -> dict:
    path = Path(path)
    if not path.exists():
        return {"updated_at": None, "patches": []}
    return json.loads(path.read_text(encoding="utf-8"))


@dataclass
class TftResult:
    history: dict
    new_versions: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    db_sets: list[int] = field(default_factory=list)
    checked_at: str | None = None


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def _stamp(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


def update_history(config: TftConfig, history: dict, fetcher: Fetcher, log=print, db_dir: str | Path | None = None) -> TftResult:
    """Read new patch notes into ``history``; errors are collected, not raised."""
    now = _now()
    result = TftResult(history=history, checked_at=_stamp(now))
    articles: dict[str, Article] = {}
    others: dict[str, list[Article]] = {}  # the same patch in the other listings' languages
    for url in config.listings:
        try:
            page = fetcher.fetch(url)
            found = parse_listing(page.text, page.url)
            log(f"  {url}: {len(found)} bài patch notes ({', '.join(a.version for a in found[:12])})")
        except Exception as exc:  # try the next listing
            result.errors.append(f"{url}: {exc}")
            log(f"  {url}: lỗi {exc}")
            continue
        for article in found:
            if config.min_version and version_key(article.version) < version_key(config.min_version):
                continue
            first = articles.setdefault(article.version, article)
            if first is not article and first.locale != article.locale:
                others.setdefault(article.version, []).append(article)
    if not articles:
        result.errors.append("không tìm thấy bài patch notes nào")
        return result

    known = {p["version"]: p for p in history.get("patches", [])}
    # The two newest: a late fix to the previous patch can land after a new one.
    recent = set(sorted(articles, key=version_key, reverse=True)[:2])
    reparse = history.get("parser") != PARSER_VERSION
    todo = []
    for version, article in sorted(articles.items(), key=lambda kv: version_key(kv[0]), reverse=True)[: config.max_patches]:
        stored = known.get(version)
        # The newest articles are read again every run (B-patches are added to them);
        # it is only parsed when its text changed.
        if stored is None or reparse or version in recent:
            todo.append(article)

    names_cache: dict = {}
    # Stat names in Riot's Vietnamese, learned by matching English and Vietnamese notes.
    terms_path = Path(db_dir).parent / "tft_terms.json" if db_dir else None
    try:
        terms = json.loads(terms_path.read_text(encoding="utf-8")) if terms_path else {}
    except (OSError, ValueError):
        terms = {}
    terms_new: dict[str, str] = {}
    changed = False
    parsed_any = False
    for article in todo:
        stored = known.get(article.version)
        try:
            html = fetcher.fetch(article.url).text
            digest = source_hash(html)
            # Riot adds mid-patch updates to the English notes days before the
            # translations: the newest patches read those too.
            alternates = []
            for other in others.get(article.version, []) if article.version in recent else []:
                try:
                    other_html = fetcher.fetch(other.url).text
                except Exception as exc:  # the main article is enough
                    log(f"  {article.version} ({other.locale}): lỗi {exc}")
                    continue
                alternates.append((other, other_html))
                digest += "+" + source_hash(other_html)
            if stored and not reparse and stored.get("source_hash") == digest:
                continue
            names = _names(config, article, names_cache, fetcher, log, result)
            patch = parse_article(html, article, names, config.sets)
            for other, other_html in alternates:
                try:
                    extra = parse_article(other_html, other, _names(config, other, names_cache, fetcher, log, result), config.sets)
                except Exception as exc:
                    log(f"  {article.version} ({other.locale}): lỗi {exc}")
                    continue
                set_number = int(article.version.split(".")[0])
                learned = localize_changes(extra, patch, _name_map(config, set_number, other.locale, article.locale, names_cache, fetcher, result), terms)
                terms_new.update({k: v for k, v in learned.items() if terms.get(k) != v})
                added = merge_hotfixes(patch, extra)
                if added:
                    log(f"  {article.version}: thêm {', '.join(added)} từ bài {other.locale} (bài {article.locale} chưa có)")
        except Exception as exc:
            result.errors.append(f"{article.version}: {exc}")
            log(f"  {article.version}: lỗi {exc}")
            continue
        patch["source_hash"] = digest
        parsed_any = True
        if stored and _same(stored, patch):
            if stored.get("source_hash") != digest:
                stored["source_hash"] = digest
                changed = True
            log(f"  {article.version}: không đổi")
            continue
        if stored is None:
            result.new_versions.append(article.version)
        known[article.version] = patch
        changed = True
        log(f"  {article.version}: {sum(len(s['changes']) for s in patch['sections'])} thay đổi {patch['counts']} — {article.url}")
        for section in patch["sections"]:
            log(f"      [{section['kind']}] {section['title']}: {len(section['changes'])}")

    if terms_path and terms_new:
        terms.update(terms_new)
        terms_path.write_text(json.dumps(dict(sorted(terms.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    patches = sorted(known.values(), key=lambda p: version_key(p["version"]), reverse=True)
    if config.min_version:
        patches = [p for p in patches if version_key(p["version"]) >= version_key(config.min_version)]
    patches = patches[: config.max_patches]
    if [p["version"] for p in patches] != [p["version"] for p in history.get("patches", [])]:
        changed = True
    for patch in patches:  # names from the config win over guessed ones
        if config.sets.get(str(patch.get("set"))):
            patch["set_name"] = config.sets[str(patch["set"])]
    history["patches"] = patches
    if reparse:  # an article that failed keeps its earlier reading
        history["parser"] = PARSER_VERSION
        changed = True
    if changed:
        history["updated_at"] = _stamp(now)
    if db_dir:
        from .tft_lolchess import guarded

        lolchess = guarded(lambda url: fetcher.fetch(url).text, log)
        _update_dbs(config, patches, db_dir, parsed_any, now, names_cache, fetcher, log, result, lolchess)
        _update_rewards(config, patches, db_dir, now, lolchess, log, result)
    return result


def _refresh_path(db_dir) -> Path:
    return Path(db_dir).parent / "tft_refresh.json"


def _due_today(db_dir, key: str, now: datetime) -> bool:
    """True on the first run of a (UTC) day for ``key``. Scheduled runs come
    hours apart, so a fixed hour of the day would be missed on some days."""
    try:
        done = json.loads(_refresh_path(db_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        done = {}
    return done.get(key) != now.date().isoformat()


def _mark_done(db_dir, key: str, now: datetime) -> None:
    path = _refresh_path(db_dir)
    try:
        done = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        done = {}
    done[key] = now.date().isoformat()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(done, sort_keys=True) + "\n", encoding="utf-8")


def _update_rewards(config, patches, db_dir, now, lolchess, log, result) -> None:
    """Loot tables (LoLCHESS.GG) next to the stat sheets: the newest season once
    a day, older ones when they have none yet."""
    from .tft_rewards import REWARDS_VERSION, build_rewards, save_rewards

    out_dir = Path(db_dir).parent / "tft_rewards"
    sets = sorted({p["set"] for p in patches}, reverse=True)
    daily = _due_today(db_dir, "rewards", now)
    refreshed = False
    for number in sets:
        path = out_dir / f"{number}.json"
        try:
            current = json.loads(path.read_text(encoding="utf-8")).get("version") == REWARDS_VERSION
        except (OSError, ValueError):
            current = False
        if current and not (number == sets[0] and daily):
            continue
        try:
            db = json.loads((Path(db_dir) / f"{number}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            db = None
        try:
            rewards = build_rewards(number, lolchess, db, log)
        except Exception as exc:  # the site keeps the tables it had
            result.errors.append(f"bảng phần thưởng mùa {number}: {exc}")
            log(f"  bảng phần thưởng mùa {number}: lỗi {exc}")
            continue
        if rewards is None and path.exists() and db:
            from .tft_rewards import repair

            try:  # keep the saved tables, named and linked with the current sheet
                saved = json.loads(path.read_text(encoding="utf-8"))
                if save_rewards(out_dir, repair(saved, db)):
                    log(f"  bảng phần thưởng mùa {number}: sửa tên/liên kết bảng đã lưu")
            except (OSError, ValueError):
                pass
        if rewards is None:
            kept = " (giữ bảng đã lưu)" if path.exists() else ""
            reason = "không đọc được LoLCHESS.GG" if lolchess.blocked() else "không có"
            log(f"  bảng phần thưởng mùa {number}: {reason}{kept}")
            continue
        written = save_rewards(out_dir, rewards)
        refreshed = refreshed or number == sets[0]
        linked = sum(1 for t in rewards["tables"] if t["links"])
        log(f"  bảng phần thưởng mùa {number}: {len(rewards['tables'])} bảng, {linked} gắn với lõi/tộc hệ{' (mới)' if written else ''}")
    if daily and refreshed:
        _mark_done(db_dir, "rewards", now)


def _update_dbs(config, patches, db_dir, parsed_any, now, cache, fetcher, log, result, lolchess=None) -> None:
    """Stat sheets of every season shown: rebuilt when a patch came in, a
    season has none yet, or once a day (the game data changes with hotfixes)."""
    from .tft_db import DB_VERSION, build_db, save_db
    from .tft_lolchess import guarded

    lolchess = lolchess or guarded(lambda url: fetcher.fetch(url).text, log)

    def outdated(number: int) -> bool:
        path = Path(db_dir) / f"{number}.json"
        try:
            return json.loads(path.read_text(encoding="utf-8")).get("version") != DB_VERSION
        except (OSError, ValueError):
            return True

    sets = sorted({p["set"] for p in patches}, reverse=True)
    missing = [s for s in sets if outdated(s)]
    daily = _due_today(db_dir, "sheets", now)
    if not (parsed_any or missing or daily) or not config.names_url:
        return
    for number in sets:
        data, base = _game_data(config, config.db_locale, number, cache, fetcher, log, result, "thông số tướng/trang bị")
        if data is None:
            return
        db = build_db(data, number, base)
        if db is None:
            log(f"  thông số mùa {number}: Community Dragon chưa có dữ liệu game của mùa này")
            continue
        if db.get("source") == "Data Dragon" and config.lolwiki:
            _fill_from_lolwiki(db, number, number == sets[0], config, cache, fetcher, log)
        if not _fill_from_lolchess(db, number, Path(db_dir) / f"{number}.json", lolchess, log):
            result.db_sets.append(number)
            continue
        written = save_db(db_dir, db)
        result.db_sets.append(number)
        log(
            f"  thông số mùa {number}: {len(db['champions'])} tướng, {len(db['traits'])} tộc/hệ, "
            f"{len(db['items'])} trang bị, {len(db['augments'])} nâng cấp{' (mới)' if written else ''}"
        )
    if result.db_sets:
        _mark_done(db_dir, "sheets", now)


def _fill_from_lolwiki(db: dict, number: int, newest: bool, config, cache: dict, fetcher: Fetcher, log) -> None:
    """Stats, abilities, traits and item texts of a Data Dragon sheet, from the
    League of Legends Wiki (in English; names matched through Data Dragon's
    English names). A failure leaves the sheet as it was."""
    from .tft_lolwiki import enrich, enrich_items, module, season

    try:
        key = ("lolwiki", config.lolwiki)
        if key not in cache:
            fetch = lambda url: fetcher.fetch(url, headers={"User-Agent": "GiftCodeFinder-bot/1.0"}).text
            cache[key] = {name: module(f"{name}/data", fetch, config.lolwiki) for name in ("TFTUnitData", "TFTTraitData", "TFTItemData")}
        modules = cache[key]
        english, _ = _game_data(config, "en_us", number, cache, fetcher, lambda *_: None, TftResult(history={}, checked_at=""), "")
        names: dict[str, str] = {}  # English name -> the sheet's (Vietnamese) name, by Data Dragon id
        mine = {e.get("apiName"): e.get("name") for e in [*db.get("traits", []), *db.get("items", []), *db.get("augments", [])] if isinstance(e, dict)}
        mine.update({t["id"]: t["name"] for t in db.get("traits", []) + db.get("items", []) if t.get("id")})
        if english:
            entry = next((s for s in english.get("setData") or [] if s.get("number") == number), {})
            for raw in [*(entry.get("traits") or []), *(english.get("items") or [])]:
                if raw.get("apiName") in mine and raw.get("name"):
                    names[raw["name"]] = mine[raw["apiName"]]
        counts = enrich(db, season(modules["TFTUnitData"], number), season(modules["TFTTraitData"], number), names)
        items = enrich_items(db, modules["TFTItemData"], "Current" if newest else str(number), names)
        log(f"  thông số mùa {number}: League of Legends Wiki bổ sung {counts['champions']} tướng, {counts['traits']} tộc/hệ, {items} trang bị")
    except Exception as exc:
        log(f"  thông số mùa {number}: không đọc được League of Legends Wiki ({exc})")


def _unknowns(db: dict) -> dict:
    """How many descriptions still have a "?" in them, per kind."""
    def desc(entry):
        return (entry.get("ability") or {}).get("desc") if "ability" in entry else entry.get("desc")
    return {kind: sum(1 for e in db.get(kind) or [] if "?" in (desc(e) or "")) for kind in ("champions", "augments", "items")}


def _fill_from_lolchess(db: dict, number: int, path: Path, fetch, log) -> bool:
    """Fill the numbers the game data leaves as "?" from LoLCHESS.GG. False when
    the site could not be read and the saved sheet already had them filled, so
    the fuller sheet is kept."""
    from .tft_lolchess import enrich, fetch_lists

    before = _unknowns(db)
    hint = None
    if db.get("champions"):
        hint = re.sub(r"^tft\d*_", "", str(db["champions"][0].get("id") or "").lower()) or None
    try:
        lists = fetch_lists(number, fetch, hint, log)
    except Exception as exc:
        log(f"  thông số mùa {number}: không đọc được LoLCHESS.GG ({exc})")
        lists = {}
    if not lists:
        try:
            if json.loads(path.read_text(encoding="utf-8")).get("filled_from"):
                log(f"  thông số mùa {number}: giữ bản đã bổ sung số liệu")
                return False
        except (OSError, ValueError):
            pass
        log(f"  thông số mùa {number}: còn thiếu số liệu {before}")
        return True
    counts = enrich(db, lists)
    sizes = {k: len(v) for k, v in lists.items()}
    log(f"  thông số mùa {number}: LoLCHESS.GG {sizes}, bổ sung {counts}, còn \"?\" {_unknowns(db)} (trước {before})")
    return True


def source_hash(html: str) -> str:
    """Fingerprint of an article's text, to skip re-parsing an unchanged one."""
    import hashlib

    container = _container(BeautifulSoup(html, "html.parser"))
    text = container.get_text(" ", strip=True) if container is not None else html
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def _same(a: dict, b: dict) -> bool:
    skip = {"fetched_at", "source_hash"}
    return {k: v for k, v in a.items() if k not in skip} == {k: v for k, v in b.items() if k not in skip}


def _names(config: TftConfig, article: Article, cache: dict, fetcher: Fetcher, log, result: TftResult) -> Names | None:
    """Names for the article's set, in the article's language."""
    if not config.names_url:
        return None
    lang = (article.locale or "en-us").replace("-", "_")
    set_number = int(article.version.split(".")[0])
    # Without data, the article is parsed without names rather than not at all.
    data, base = _game_data(config, lang, set_number, cache, fetcher, log, result, f"tên tướng/trang bị ({lang})")
    if data is None:
        return None
    key = (id(data), set_number)
    if key not in cache:
        cache[key] = build_names(data, set_number, base)
        counts: dict[str, int] = {}
        for _, kind, _ in cache[key].entries:
            counts[kind] = counts.get(kind, 0) + 1
        log(f"  tên mùa {set_number} ({lang}): {counts}")
    return cache[key]


def _game_data(config: TftConfig, locale: str, set_number: int, cache: dict, fetcher: Fetcher, log, result: TftResult, what: str):
    """(game data, asset base) holding ``set_number``, in Community Dragon's shape.

    Community Dragon's live data first. Since set 19 TFT runs on its own
    (Unreal) client that Community Dragon does not read, so a season it lacks
    comes from MetaTFT (the whole season, icons from Data Dragon), else from
    Riot's Data Dragon (names, icons, costs: no stats), else from Community
    Dragon's PBE data (a season on the test server before release)."""
    from .tft_db import has_set

    url = config.names_url.replace("{locale}", locale)
    tries = [("cdragon", url, config.asset_base, True)]
    if config.metatft:
        tries.append(("metatft", config.metatft, None, False))
    if config.ddragon:
        tries.append(("ddragon", config.ddragon, None, False))
    if "/latest/" in url:
        tries.append(("cdragon", url.replace("/latest/", "/pbe/"), config.asset_base.replace("/latest/", "/pbe/"), False))
    first = None
    for source, link, base, required in tries:
        key = (link, locale, set_number) if source in ("ddragon", "metatft") else link
        if key not in cache:
            try:
                if source == "metatft":
                    cache[key] = _metatft(config, link, locale, set_number, cache, fetcher)
                elif source == "ddragon":
                    cache[key] = _ddragon(link, locale, set_number, fetcher)
                else:
                    cache[key] = json.loads(fetcher.fetch(link).text)
            except Exception as exc:
                cache[key] = None
                log(f"  {link}: lỗi {exc}")
                if required:
                    result.errors.append(f"{what}: {exc}")
        data = cache[key]
        if data is None:
            continue
        if has_set(data, set_number):
            if not required and (key, "said") not in cache:
                cache[(key, "said")] = True
                where = {"ddragon": "Data Dragon của Riot", "metatft": "dữ liệu game của MetaTFT"}.get(source, "bản PBE của Community Dragon")
                log(f"  mùa {set_number} ({locale}): Community Dragon chưa có, dùng {where}")
            return data, base or config.asset_base
        if source == "cdragon":
            first = first or (data, base)
    return first or (None, config.asset_base)


def _metatft(config: TftConfig, base: str, locale: str, set_number: int, cache: dict, fetcher: Fetcher) -> dict | None:
    """MetaTFT's file of the season in Community Dragon's shape, or None when it
    has not the season. Icons come from Data Dragon (same ids)."""
    from .tft_metatft import has_set, icons_from, to_game_data, url

    raw = json.loads(fetcher.fetch(url(base, set_number, locale)).text)
    if not has_set(raw, set_number):
        return None
    icons: dict = {}
    if config.ddragon:
        key = (config.ddragon, locale, set_number)
        if key not in cache:
            try:
                cache[key] = _ddragon(config.ddragon, locale, set_number, fetcher)
            except Exception:  # icons only: the season is still read
                cache[key] = None
        icons = icons_from(cache[key])
    return to_game_data(raw, set_number, icons)


def _ddragon(base: str, locale: str, set_number: int, fetcher: Fetcher) -> dict | None:
    """Riot's Data Dragon (latest version) for one season, or None when it has not the season."""
    from .tft_db import from_ddragon

    base = base.rstrip("/")
    version = json.loads(fetcher.fetch(f"{base}/api/versions.json").text)[0]
    lang, _, region = locale.partition("_")
    loc = f"{lang.lower()}_{region.upper()}" if region else locale
    files = {}
    for kind in ("champion", "trait", "item", "augments"):
        files[kind] = json.loads(fetcher.fetch(f"{base}/cdn/{version}/data/{loc}/tft-{kind}.json").text)
    return from_ddragon(files, set_number, f"{base}/cdn/{version}/img/")


def save_history(path: str | Path, history: dict) -> bool:
    path = Path(path)
    text = json.dumps(history, ensure_ascii=False, indent=1) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True
