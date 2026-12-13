"""Loot tables of TFT augments and traits, from LoLCHESS.GG's reward tables.

Riot's game data has no loot tables, but the community tools publish them:
LoLCHESS.GG lists, per season, what Expedition, Warpath, Call to Chaos, The
Golden Egg, Coven... can give and how likely each outcome is. Each table is
read into::

    {"slug": "coven", "title": "Coven", "icon": ..., "updated": ..., "desc": ...,
     "groups": [{"title": "130 Essence", "note": ..., "rows": [
         {"chance": "25%", "items": [{"name": "Vàng", "qty": 6, "icon": ...}]}]}],
     "links": ["Tiên Hắc Ám"]}

``links`` are the names of this season's augments and traits the table is
about, so the page can show it next to them. Item names that the site leaves
as game ids ("DA_18_Elise") are turned into the champion's or item's name.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from .tft_lolchess import Blocked

BASE = "https://lolchess.gg"
REWARDS_VERSION = 4
SKIP = {"augment-exclusive", "augment-chance", "blackthorn"}  # lists and calculators, not loot
# Tables whose name differs from the game's internal id of what they are about.
ALIASES = {"crystal-gambit": "gemforce", "bounty-seeker": "draven", "riftbeast": "riftbeast", "coven": "coven"}
GAME_ID = re.compile(r"^(?:DA|TFT\d*)_[A-Za-z0-9_]+$")
# The page's own heading, not a table's name: set 19 pages give "Bảng phần thưởng Mùa 19".
GENERIC_TITLE = re.compile(r"^(?:bảng phần thưởng|rewards?|loot tables?)\b.*\d+$|\bTables?$", re.I)
# Tables named after no champion, trait or augment of the season.
TITLES = {
    "pve": "Vòng PvE (lính & quái)",
    "double-up": "Đấu Đôi",
    "gold-subscription": "Gói Đăng Ký Vàng (Illaoi)",
    "reroll-subscription": "Gói Đăng Ký Lượt Đổi (Teemo)",
    "beat-drop": "Beat Drop (Braum)",
    "scuttle-party": "Scuttle Party",
}


def index_url(set_number: int) -> str:
    return f"{BASE}/rewards/set{set_number}?hl=vi"


def table_url(set_number: int, slug: str) -> str:
    return f"{BASE}/rewards/set{set_number}/{slug}?hl=vi"


def list_tables(html: str, set_number: int) -> list[str]:
    """Slugs of the reward tables of a season, from any reward page's menu."""
    soup = BeautifulSoup(html, "html.parser")
    slugs = []
    for link in soup.find_all("a", href=True):
        match = re.fullmatch(rf"/rewards/set{set_number}/([a-z0-9-]+)", link["href"].split("?")[0])
        if match and match[1] not in slugs and match[1] not in SKIP:
            slugs.append(match[1])
    return slugs


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if isinstance(node, Tag) else ""


def _item(node: Tag, page_url: str) -> dict:
    img = node.find("img")
    qty = None
    label_parts = []
    for child in node.find_all(string=True):
        text = " ".join(str(child).split())
        if not text or child.parent.name == "style":
            continue
        match = re.fullmatch(r"x\s*(\d+)", text, re.I)
        if match and qty is None:
            qty = int(match[1])
        else:
            label_parts.append(text)
    return {
        "key": node.get("data-reward-key"),
        "name": " ".join(label_parts).strip() or node.get("data-reward-key") or "?",
        "qty": qty,
        "icon": urljoin(page_url, img["src"]) if img and img.get("src") else None,
    }


def parse_table(html: str, slug: str, page_url: str) -> dict | None:
    soup = BeautifulSoup(html, "html.parser")
    for style in soup.find_all("style"):
        style.decompose()
    box = soup.select_one(".RewardContainer")
    if box is None:
        # Older seasons: no container class; climb from the title to the block
        # that also holds the rewards.
        heads = [h for h in soup.select("h2.title, h3.title") if not re.search(r"\bTables?$", _text(h), re.I)]
        head = heads[0] if heads else None
        node = head
        while node is not None and not (node.select(".RewardItem") or node.find("table")):
            node = node.parent
        box = node
    if box is None:
        return None
    titles = [h for h in box.select("h2.title, h3.title") if not GENERIC_TITLE.search(_text(h))]
    title = titles[0] if titles else None
    head_img = title.find_previous("img") if title else None
    if head_img is not None and "locale-flags" in str(head_img.get("src")):
        head_img = None  # the language menu's flag, not the table's icon
    updated = box.select_one(".update-time, .updated-at")
    desc = " ".join(_text(p) for p in box.select(".description p")) or _text(box.select_one("p.description"))
    groups: list[dict] = []
    loose: list[dict] = []
    for table in box.find_all("table"):
        section = table.find_parent("section")
        header = section.find("header") if section else None
        note = header.find(attrs={"aria-label": True}) if header else None
        rows = []
        for tr in table.select("tbody tr"):
            cells = tr.find_all("td", recursive=False)
            items = [_item(n, page_url) for n in tr.select(".RewardItem")]
            # The first cell is the chance ("25%") or the condition ("Dice 9, 10, 11").
            lead = tr.select_one("td.probability") or (cells[0] if cells and not cells[0].select(".RewardItem") else None)
            if not items:
                text = " ".join(_text(c) for c in cells if c is not lead)
                if text:
                    items = [{"key": None, "name": text, "qty": None, "icon": None}]
            if items:
                rows.append({"chance": _text(lead) or None, "items": items})
        if rows:
            strong = header.find("strong") if header else None
            heads = [_text(th) for th in table.select("thead th")]
            group_title = _text(strong) or _text(header) or ""
            groups.append({"title": group_title, "note": note["aria-label"] if note else None, "rows": rows, "columns": heads[:1]})
    for section in box.find_all("section"):
        if section.find("table") is None and section.find_parent("section") is None and section.select(".RewardItem"):
            # A plain list of outcomes (Expedition): one row per section.
            chance = section.find(string=re.compile(r"^\s*\d+(?:[.,]\d+)?\s*%\s*$"))
            items = [_item(n, page_url) for n in section.select(".RewardItem")]
            loose.append({"chance": " ".join(chance.split()) if chance else None, "items": items})
    if not groups and not loose:
        # A list of choices (Primal blessings): one row per choice.
        for li in box.select("ul > li"):
            head = li.find(["h3", "h4", "strong"])
            if head is None:
                continue
            img = li.find("img")
            body = " ".join(_text(p) for p in li.find_all("p"))
            loose.append({"chance": None, "items": [{"key": None, "name": _text(head), "qty": None, "desc": body or None,
                                                     "icon": urljoin(page_url, img["src"]) if img and img.get("src") else None}]})
    if loose:
        groups.insert(0, {"title": "", "note": None, "rows": loose})
    if not groups:
        return None
    return {
        "slug": slug,
        "title": _text(title) or slug,
        "icon": urljoin(page_url, head_img["src"]) if head_img and head_img.get("src") else None,
        "updated": _text(updated).replace("Updated:", "").replace("Cập nhật:", "").strip() or None,
        "desc": desc or None,
        "url": page_url,
        "groups": groups,
    }


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def link_to_db(table: dict, db: dict | None) -> None:
    """Name the champions/items given as game ids, and find what the table is about."""
    if not db:
        table["links"] = []
        return
    by_id = {}
    for kind in ("champions", "items", "traits", "augments"):
        for entry in db.get(kind) or []:
            if entry.get("id"):
                by_id.setdefault(entry["id"].lower(), (kind, entry))
    for group in table["groups"]:
        for row in group["rows"]:
            for item in row["items"]:
                key = item["name"] if GAME_ID.match(item["name"]) else item.get("key") or ""
                hit = by_id.get(key.lower()) if GAME_ID.match(key) else None
                if hit:
                    kind, entry = hit
                    item["name"] = entry["name"]
                    item["kind"] = kind
                    if kind == "champions":
                        item["cost"] = entry.get("cost")
    slug = _norm(ALIASES.get(table["slug"], table["slug"]))
    links = []
    for kind in ("augments", "traits"):
        for entry in db.get(kind) or []:
            ident = _norm(re.sub(r"^(?:da|tft\d*)_(?:\d+_)?(?:augment_)?", "", str(entry.get("id") or "").lower())).rstrip("0123456789")
            named = slug in (_norm(entry.get("name")), _norm(entry.get("en")))  # "8-bit", "gufeng" (Gu Feng)
            if named or ident and (ident == slug or ident.startswith(slug) or slug.startswith(ident) and len(ident) > 4):
                if entry["name"] not in links:
                    links.append(entry["name"])
    table["links"] = links
    name_table(table, db)
    fill_milestones(table, db)
    split_pairs(table)
    relabel(table)


def fill_milestones(table: dict, db: dict | None) -> None:
    """Rows keyed by a score whose numbers the page left out (8-Bit: "Điểm"),
    from the trait's own list ("Điểm Cao: 50000 80000 …")."""
    traits = {t.get("name"): t for t in (db or {}).get("traits") or []}
    for group in table.get("groups") or []:
        head = (group.get("columns") or [""])[0]
        if not re.match(r"(?:điểm|score)", head or "", re.I) or any(r.get("chance") for r in group["rows"]):
            continue
        for name in table.get("links") or []:
            desc = str((traits.get(name) or {}).get("desc") or "")
            part = re.split(r"(?:điểm cao|high score)\s*:", desc, flags=re.I)
            numbers = re.findall(r"\d[\d.,]*", part[-1]) if len(part) > 1 else []
            if len(numbers) == len(group["rows"]):
                for row, number in zip(group["rows"], numbers):
                    value = int(re.sub(r"[.,]", "", number))
                    row["chance"] = f"{value:,}".replace(",", ".")
                group["title"] = group.get("title") or "Mốc điểm cao"
                break


def split_pairs(table: dict) -> None:
    """A row "gift + 5 gold, gift + 5 gold" (Ionic Spark: each gift comes with
    gold) becomes one row per gift."""
    for group in table.get("groups") or []:
        rows = []
        for row in group["rows"]:
            items = row["items"]
            gold = [i.get("key") == "Gold" for i in items]
            if len(items) >= 4 and len(items) % 2 == 0 and gold[1::2] == [True] * (len(items) // 2) and not any(gold[0::2]):
                rows += [{"chance": row["chance"], "items": items[i : i + 2]} for i in range(0, len(items), 2)]
            else:
                rows.append(row)
        group["rows"] = rows


def name_table(table: dict, db: dict | None) -> None:
    """A table whose page gave only the generic heading (or a flag for icon)
    gets the name of the champion, trait or augment it is about."""
    if table.get("icon") and "locale-flags" in table["icon"]:
        table["icon"] = None
    if table.get("title") and table["title"] != table["slug"] and not GENERIC_TITLE.search(table["title"]):
        return
    slug = _norm(table["slug"])
    for kind in ("traits", "champions", "augments"):
        for entry in (db or {}).get(kind) or []:
            if slug in (_norm(entry.get("name")), _norm(entry.get("en"))):
                table["title"] = re.sub(r"\s*\([^)]*\)$", "", entry["name"])
                table["icon"] = table.get("icon") or entry.get("icon")
                return
    table["title"] = TITLES.get(table["slug"]) or table["slug"].replace("-", " ").title()


def repair(rewards: dict, db: dict | None) -> dict:
    """Saved tables named and linked again with the season's current sheet
    (when LoLCHESS.GG cannot be read, the saved tables stay but get fixed)."""
    for table in rewards.get("tables") or []:
        link_to_db(table, db)
    return rewards


def build_rewards(set_number: int, fetch, db: dict | None, log=print) -> dict | None:
    """All loot tables of a season (``fetch(url) -> html``)."""
    slugs = []
    # The season index redirects to the newest season once a season is over;
    # any of the season's own tables carries the same menu.
    for url in (index_url(set_number), table_url(set_number, "expedition"), table_url(set_number, "callto-chaos")):
        try:
            slugs = list_tables(fetch(url), set_number)
        except Exception:
            continue
        if slugs:
            break
    tables = []
    for slug in slugs:
        url = table_url(set_number, slug)
        try:
            table = parse_table(fetch(url), slug, url)
        except Blocked:  # the site refuses this runner: no table will load
            return None
        except Exception as exc:  # one broken table must not lose the others
            log(f"    {slug}: lỗi {exc}")
            continue
        if table is None:
            continue
        link_to_db(table, db)
        tables.append(table)
    if not tables:
        return None
    return {"version": REWARDS_VERSION, "set": set_number, "source": "LoLCHESS.GG", "url": index_url(set_number), "tables": tables}


def save_rewards(directory: str | Path, rewards: dict) -> bool:
    directory = Path(directory)
    path = directory / f"{rewards['set']}.json"
    text = json.dumps(rewards, ensure_ascii=False, separators=(",", ":")) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    directory.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


def _text_item(name: str) -> dict:
    return {"key": None, "name": name, "qty": None, "icon": None}


def _values(row: dict) -> list[str]:
    return " ".join(i["name"] for i in row["items"]).split()


def relabel(table: dict) -> None:
    """Name the groups and rows of set 19 tables whose page lost its column
    names (LoLCHESS.GG keeps only the first): checked against the game's own
    loot tables (MetaTFT) and the traits' texts. Each fix applies only to the
    shape it was written for, once."""
    groups = table.get("groups") or []
    slug = table.get("slug")
    for group in groups:  # a random item reads as one
        for row in group["rows"]:
            for item in row["items"]:
                if item.get("key") == "COMPLETEDITEMS" and item["name"] == "Trang Bị Hoàn Chỉnh":
                    item["name"] = "Trang Bị Hoàn Chỉnh ngẫu nhiên"
    if not groups or any(g.get("labelled") for g in groups):
        return
    heads = [(g.get("columns") or [""])[0] for g in groups]

    def done(group, title=None):
        group["labelled"] = True
        if title:
            group["title"] = title

    if slug == "collab" and len(groups) == 4 and set(heads) == {"Tỉ lệ"}:
        for stage, group in enumerate(groups, start=2):
            done(group, f"Giai đoạn {stage}")
    elif slug == "twisted-fate" and heads[:1] == ["Twisted Fate TF"] and len(groups) == 6:
        first = groups[0]
        golds = [re.sub(r"\D", "", i["name"]) for i in first["rows"][0]["items"]][:3]
        first["rows"] = [{"chance": "1★/2★/3★", "items": [_text_item(f"{'/'.join(golds)} Vàng")]}]
        done(first, "Đơn hoặc Đôi")
        for group, title in zip(groups[1:5], ("Bộ Ba", "Tứ Quý (Hộp Bí Ẩn)", "Ngũ Quý (Hộp Bí Ẩn Hoàng Gia)", "Ngũ Quý lần sau")):
            done(group, title)
        for row in groups[5]["rows"]:
            row["chance"] = f"Ưu tiên {row['chance']}" if row.get("chance") and row["chance"].isdigit() else row.get("chance")
        done(groups[5], "Bài đặc biệt (xét theo thứ tự ưu tiên)")
    elif slug == "gufeng" and heads == ["Cấp độ"] and len(groups[0]["rows"]) == 3:
        labels = ("SMCK & SMPT", "Giáp & Kháng phép", "Máu (từ mốc 3)")
        rows = []
        for label, row in zip(labels, groups[0]["rows"]):
            values = _values(row)
            per = row.get("chance") or ""
            span = f" (cấp 2: {values[0]} → cấp {len(values) + 1}: {values[-1]})" if values else ""
            rows.append({"chance": label, "items": [_text_item(f"{per} × cấp người chơi{span}")]})
        groups[0]["rows"] = rows
        done(groups[0], "Chỉ số theo cấp độ người chơi")
    elif slug == "gold-subscription" and heads == ["Tỉ lệ"]:
        for row in groups[0]["rows"]:
            values = _values(row)
            if values and all(v.isdigit() for v in values):
                row["items"] = [_text_item(f"{'/'.join(values)} Vàng")]
        done(groups[0], "Vàng mỗi giai đoạn theo sao Illaoi (1★/2★/3★/4★)")
    elif slug == "smeech" and heads == ["Mốc phần thưởng"]:
        for n, row in enumerate(groups[0]["rows"], start=1):
            step = row.get("chance") or ""
            total = " ".join(i["name"] for i in row["items"])
            row["chance"] = f"Ấn thứ {n}"
            row["items"] = [_text_item(f"+{step} Nhịp (tổng {total})" if step != total else f"{total} Nhịp")]
        done(groups[0], "Số Nhịp cần cho mỗi Ấn")
    elif slug == "seraphine" and heads[:1] == ["Nâng cấp"] and len(groups[0]["rows"]) == 2:
        for row, label in zip(groups[0]["rows"], ("Tân Binh", "Siêu Sao")):
            row["chance"] = row.get("chance") or label
        done(groups[0], "Quà khi Seraphine nâng cấp")
    elif slug in ("reroll-subscription", "scuttle-party") and heads in (["Vòng"], ["Vòng đấu"]):
        for n, row in enumerate(groups[0]["rows"], start=1):
            row["chance"] = row.get("chance") or f"Lần {n}"
        done(groups[0], "Mỗi giai đoạn, tăng dần" if slug == "reroll-subscription" else "Theo từng vòng PvE")
    elif slug == "pve" and len(groups) == 2 and heads[1:] == ["Lượt quay"]:
        for row in groups[1]["rows"]:
            label, value = row.get("chance"), " ".join(i["name"] for i in row["items"])
            if label and re.fullmatch(r"[\d.,]+%", value):
                row["chance"], row["items"] = value, [_text_item(label)]
        done(groups[1], "Số lần ra thưởng cao")
        done(groups[0], "Phần thưởng PvE")
