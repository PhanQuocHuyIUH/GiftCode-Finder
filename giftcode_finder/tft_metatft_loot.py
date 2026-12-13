"""Loot tables of a TFT season from MetaTFT's game data, in place of LoLCHESS.GG.

MetaTFT publishes the game's own drop tables next to the season's lookups:

    https://data.metatft.com/lookups/latest_TFTSet19_tables.json   (tables, language-neutral)
    https://data.metatft.com/lookups/TFTSet19_latest_vi_vn.json    (names, Vietnamese)

A table is a tree. A node gives its children all at once ("All", and every
"loot" bundle), picks one of them by weight, or repeats a pick ``count``
times; leaves are items, champions, gold or a random pick of a kind ("a
random completed item"). Read the way MetaTFT's own page reads them: each
child of a group's table is a row with its chance, flattened into what the
player gets. The result has the shape of ``tft_rewards`` (LoLCHESS.GG), so
the page shows it the same way.
"""

from __future__ import annotations

import re

from .tft_rewards import REWARDS_VERSION

LOOKUPS = "https://data.metatft.com/lookups"
PAGE = "https://www.metatft.com/tables"
ICON = "https://cdn.dak.gg/tft/images2/tft/guide/rewards/"
ORB_ICON = "https://cdn.dak.gg/tft/images2/rewards/icons/ico-pve-orb-{}.png"

# Rewards of a kind (a random pick the game names by a table), as words and a picture.
GENERIC = {
    "GOLD": ("Vàng", "ico-gold.png"),
    "COMPONENT": ("Trang Bị Thành Phần ngẫu nhiên", "ico-random-loot.png"),
    "COMPLETED": ("Trang Bị Hoàn Chỉnh ngẫu nhiên", "ico-random-completed-item.png"),
    "ARTIFACT": ("Trang Bị Tạo Tác ngẫu nhiên", "ico-artifact.png"),
    "RADIANT": ("Trang Bị Ánh Sáng ngẫu nhiên", "ico-radiant-item.png"),
    "TACTICIANS": ("Trang Bị Chiến Thuật Gia ngẫu nhiên", "ico-random-tacticians-item.png"),
    "EMBLEM": ("Ấn ngẫu nhiên", "ico-random-emblem.png"),
    "SPATPAN": ("Xẻng Vàng hoặc Chảo Vàng", None),
    "CHAMPION": ("Tướng ngẫu nhiên", None),
    "LOWCOST": ("Tướng giá thấp ngẫu nhiên", None),
    "REROLL": ("Lượt đổi miễn phí", "ico-reroll.png"),
    "TINYDUP": ("Máy Sao Chép Tướng Tí Hon", "ico-tiny-champion-duplicater.png"),
    "UPGRADEALL": ("Mọi trang bị đang có hóa Ánh Sáng", "ico-radiant-conversion-all.png"),
    "XP": ("Kinh nghiệm", "ico-exp.png"),
    "SPARKLARGE": ("Quà lớn Ionic Spark ngẫu nhiên", None),
}
# Game tables that mean one of the kinds above (MetaTFT's own list, set 19).
BY_API = {
    "DA_GoldCoinPayload": "GOLD", "DA_GoldCoin": "GOLD", "DA_GoldTable": "GOLD",
    "DA_GoldCoin_SpawnNearSource": "GOLD", "DT_GoldTable_SpawnNearSource": "GOLD",
    "DA_ItemComponentOrb": "COMPONENT", "DA_Components": "COMPONENT", "DA_TwistedFate19_Tier4ComponentOrb": "COMPONENT",
    "DT_Shared_ItemsTable": "COMPLETED", "DA_18_ItemsTable": "COMPLETED", "DA_CompletedItems": "COMPLETED",
    "DA_Artifacts": "ARTIFACT", "DA_Radiants": "RADIANT",
    "DT_19_ChampionsTable": "CHAMPION", "DT_Shared_ChampionsTable": "CHAMPION",
    "DT_19_ThreeCostTable": "COST3", "DT_19_FourCostTable": "COST4", "DT_19_FiveCostTable": "COST5",
    "DT_Glitterbomb19_4CostChampionPool": "COST4",
    "DA_Consumable_TinyChampionDuplicator": "TINYDUP",
    "DA_OneShopRerollPayload": "REROLL", "DA_OneShopRerollTable": "REROLL",
    "DT_Glitterbomb19_RandomEmblem": "EMBLEM",
    "DA_Glitterbomb19_LowCostChampions": "LOWCOST", "DT_Glitterbomb19_LowCostChampionPool": "LOWCOST",
    "DA_Glitterbomb19_UpgradeAllToRadiant": "UPGRADEALL",
}
TAGS = [
    ("Item.Equippable.Consumable.IonicSparkBoost.Large", "SPARKLARGE"),
    ("Item.Equippable.Item.Radiant", "RADIANT"),
    ("Item.Equippable.Item.Tacticians", "TACTICIANS"),
    ("Item.Equippable.Item.Artifact", "ARTIFACT"),
    ("Item.Equippable.Item.Emblem", "EMBLEM"),
    ("Item.Equippable.Item.Component.SpatOrPan", "SPATPAN"),
    ("Item.Equippable.Item.Component", "COMPONENT"),
    ("Item.Equippable.Item.Craftable", "COMPLETED"),
]
ORBS = {"silver": "Ngọc Bạc", "blue": "Ngọc Xanh", "gold": "Ngọc Vàng", "prism": "Ngọc Kim Cương"}
# Pictures for rewards the sheets have none for.
ICONS = {
    "DA_AnvilComponent": "ico-anvil-component.png", "DA_AnvilCompletedItems": "ico-anvil-completed.png",
    "DA_AnvilArtifact": "ico-anvil-artifact.png", "DA_Reforger": "ico-reforger.png",
    "DA_Consumable_ChampionDuplicator": "ico-champion-duplicater.png",
    "DA_Consumable_LesserChampionDuplicator": "ico-lesser-champion-duplicater.png",
    "TFT_Consumable_ChampionDuplicator_I": "ico-tiny-champion-duplicater.png",
    "DA_Consumable_ItemRemover": "ico-item-remover.png", "DA_Consumable_GoldenItemRemover": "ico-golden-item-remover.png",
    "DA_MasterworkUpgrade": "ico-masterwork-upgrade.png", "DA_LuckyItemChest": "ico-lucky-item-chest.png",
    "DA_RadiantLuckyItemChest": "ico-radiant-lucky-item-chest.png", "TFT_GoldenEgg": "ico-golden-egg.png",
}


def tables_url(base: str, set_number: int) -> str:
    return f"{base.rstrip('/')}/latest_TFTSet{set_number}_tables.json"


def names_from(lookup: dict, db: dict | None) -> dict:
    """{apiName: {"name", "icon", "kind", "cost"}} of everything a table can give."""
    out: dict[str, dict] = {}
    for kind, key in (("champions", "units"), ("items", "items"), ("items", "armory_items"), ("augments", "augments"), ("traits", "traits")):
        for e in lookup.get(key) or []:
            if isinstance(e, dict) and e.get("apiName") and e.get("name"):
                out.setdefault(e["apiName"], {"name": e["name"], "kind": kind, "cost": e.get("cost") if kind == "champions" else None})
    extras = lookup.get("extras") or {}
    for key in ("armoryKeys", "loot"):
        for e in extras.get(key) or []:
            if isinstance(e, dict) and e.get("apiName") and e.get("name"):
                out.setdefault(e["apiName"], {"name": re.sub(r"<[^>]+>", "", e["name"]), "kind": "items", "cost": None})
    for kind in ("champions", "items", "augments", "traits"):  # the sheet's icons and names win
        for e in (db or {}).get(kind) or []:
            if e.get("id"):
                entry = out.setdefault(e["id"], {"kind": kind, "cost": e.get("cost")})
                entry["name"] = e.get("name") or entry.get("name")
                entry["icon"] = e.get("icon")
    return out


class Reader:
    def __init__(self, tables: dict, names: dict):
        self.loot = tables.get("lootTables") or {}
        self.names = names
        self.trait = None  # the trait a "champion of the trait" filter means, per table
        # Any table by name: the shared ones first, then every category's.
        self.by_api: dict[str, dict] = {}
        for category, entries in self.loot.items():
            if category == "shared" or not isinstance(entries, dict):
                continue
            for api, node in entries.items():
                if isinstance(node, dict):
                    self.by_api.setdefault(api, node)

    def children(self, node: dict) -> list:
        if "contents" in node and node["contents"] is not None:
            return [c for c in node["contents"] if isinstance(c, dict)]
        shared = (self.loot.get("shared") or {}).get(node.get("apiName"))
        if isinstance(shared, list):
            return [c for c in shared if isinstance(c, dict)]
        other = self.by_api.get(node.get("apiName"))
        if other is not None and other is not node and other.get("contents"):
            return [c for c in other["contents"] if isinstance(c, dict)]
        return []

    def kind_of(self, node: dict) -> str | None:
        """The generic kind a leaf is, or None."""
        api = str(node.get("apiName") or "")
        costs = sorted({c for f in node.get("filters") or [] if isinstance(f, dict) for c in f.get("costs") or []} | set(node.get("costs") or []))
        if len(costs) == 1:
            return f"COST{costs[0]}"
        if api in BY_API:
            return BY_API[api]
        match = re.search(r"(\d)Cost(?:Champion|Unit)s?$", api, re.I)
        if match:
            return f"COST{match[1]}"
        tags = [t for f in node.get("filters") or [] if isinstance(f, dict) for t in f.get("requiredTags") or []]
        for tag, kind in TAGS:
            if tag in tags:
                return kind
        return None

    def leaf(self, node: dict, count: float) -> dict:
        api = str(node.get("apiName") or "")
        kind = self.kind_of(node)
        known = self.names.get(api) or next((self.names[a] for a in (api + "18", api + "19") if a in self.names), None)
        spelled = re.search(r"(One|Two|Three|Four|Five)Cost", api)
        if kind is None and not known and spelled:
            kind = "COST" + str(["One", "Two", "Three", "Four", "Five"].index(spelled[1]) + 1)
        if kind is None and known:
            icon = known.get("icon") or (ICON + ICONS[api] if api in ICONS else None)
            return {"key": api, "name": known["name"], "count": count, "icon": icon, "kind": known["kind"], "cost": known.get("cost")}
        orb = re.search(r"(silver|blue|gold|prism)orb", api, re.I)
        if kind is None and orb:
            color = orb[1].lower()
            return {"key": api, "name": ORBS[color], "count": count, "icon": ORB_ICON.format({"prism": "prismatic"}.get(color, color)), "kind": "items"}
        unit = re.search(r"(\d)cost\d*(?:_(\d)star)?$", api, re.I)
        if kind is None and unit:  # "DA_ReunionShow_2cost_2star": a champion of that cost and star level
            stars = f" {unit[2]}★" if unit[2] else ""
            return {"key": f"COST{unit[1]}{stars}", "name": f"Tướng {unit[1]} vàng{stars}", "count": count, "icon": f"{ICON}ico-{unit[1]}cost-unit.png", "kind": None}
        if kind and kind.startswith("COST"):
            cost = kind[4:]
            of_trait = any(isinstance(f, dict) and f.get("type") == "TFTActorDataHasTraitDataTableFilter" for f in node.get("filters") or [])
            word = f"Tướng {self.trait} {cost} vàng" if of_trait and self.trait else f"Tướng {cost} vàng"
            return {"key": kind + (self.trait or "" if of_trait else ""), "name": word, "count": count, "icon": f"{ICON}ico-{cost}cost-unit.png", "kind": None}
        if kind:
            name, icon = GENERIC[kind]
            return {"key": kind, "name": name, "count": count, "icon": f"{ICON}{icon}" if icon else None, "kind": None}
        words = re.sub(r"^(?:DA|DT|TFT)\d*_|_?(?:LootTable|LootData|Loot|Table)$", "", api)
        words = re.sub(r"(?<=[a-z])(?=[A-Z])|_", " ", words).strip()
        return {"key": api, "name": words or api, "count": count, "icon": None, "kind": None, "unnamed": True}

    def flatten(self, node: dict, mult: float = 1.0, depth: int = 0, top: bool = False) -> list[dict]:
        """What ``node`` gives, as leaves with counts."""
        times = (node.get("pickCount") or node.get("count") or 1) * mult
        api = node.get("apiName")
        kind = self.kind_of(node)
        if not top and kind and kind.startswith("COST") and node.get("strategy") == "Repeat" and node.get("count") in (3, 9) and not node.get("pickCount"):
            # The same champion 3 or 9 times: one champion at 2 or 3 stars.
            leaf = self.leaf(node, mult)
            stars = "2★" if node["count"] == 3 else "3★"
            return [dict(leaf, name=f"{leaf['name']} {stars}", key=f"{leaf['key']}{stars}")]
        if not top and (kind or (api in self.names and api not in self.by_api)):
            return [self.leaf(node, times)]
        kids = self.children(node) if depth <= 8 else []
        if not kids or node.get("dynamic"):
            return [self.leaf(node, times)]
        bundle = top or node.get("type") == "loot" or node.get("strategy") == "All" or node.get("specificDrops")
        if not bundle and all(k.get("weight") is None and k.get("chance") is None for k in kids) and any(BY_API.get(k.get("apiName")) == "GOLD" for k in kids):
            bundle = True  # "Bùa + 5 vàng": a reward with its gold, not one of the two
        if not bundle and len(kids) > 1:
            # One of several: named by what it picks among ("Ấn A / Ấn B / …").
            picks = [self.leaf(k, 1) if self.kind_of(k) or k.get("apiName") in self.names else None for k in kids]
            names = [p["name"] for p in picks if p]
            same = {k.get("pickCount") or k.get("count") or 1 for k in kids}
            each = same.pop() if len(same) == 1 else 1
            if len(names) == len(kids) and len(set(names)) == 1:
                return [dict(picks[0], count=times * each)]
            label = " / ".join(dict.fromkeys(names)) if names and len(names) <= 4 else "Một phần thưởng ngẫu nhiên"
            return [{"key": api, "name": f"1 trong: {label}" if names and len(names) <= 4 else label, "count": times * each, "icon": f"{ICON}ico-random-loot.png", "kind": None}]
        out: list[dict] = []
        for kid in kids:
            out += self.flatten(kid, times, depth + 1)
        return out

    def items(self, leaves: list[dict]) -> list[dict]:
        """Leaves merged: gold summed, the same reward counted once."""
        gold = sum(l["count"] for l in leaves if l["key"] == "GOLD")
        merged: dict[str, dict] = {}
        for l in leaves:
            if l["key"] == "GOLD":
                continue
            current = merged.get(l["name"])
            if current:
                current["count"] += l["count"]
            else:
                merged[l["name"]] = dict(l)
        out = []
        for l in merged.values():
            count = round(l.pop("count"), 2)
            item = {"key": l["key"], "name": l["name"], "qty": int(count) if count == int(count) and count > 1 else None, "icon": l.get("icon")}
            if l.get("kind"):
                item["kind"] = l["kind"]
            if l.get("cost"):
                item["cost"] = l["cost"]
            out.append(item)
        if gold:
            g = round(gold, 2)
            out.append({"key": "Gold", "name": f"{int(g) if g == int(g) else g} Vàng", "qty": None, "icon": f"{ICON}ico-gold.png"})
        return out

    def rows(self, node: dict, mode: str = "auto") -> list[dict]:
        """A group's rows: each child with its chance (``pick``), or all of it at once (``bundle``)."""
        kids = [k for k in self.children(node) if not k.get("weightUnset")]
        if mode == "auto":
            # A pick: children carry a chance, or each is a whole option ("...A", "...B": tables
            # given in full). Otherwise a bundle (a "loot" drop) or a table of equal picks.
            options = len(kids) > 1 and all(k.get("type") == "table" and not self.kind_of(k) and k.get("apiName") not in self.names for k in kids)
            if any(k.get("chance") is not None for k in kids) or options:
                mode = "pick"
            elif node.get("type") == "loot" or len(kids) <= 1:
                mode = "bundle"
            else:
                mode = "pick"
        if mode == "bundle":
            return [{"chance": None, "items": self.items(self.flatten(node, top=True))}]
        known = sum(k.get("chance") or 0 for k in kids)
        missing = [k for k in kids if k.get("chance") is None]
        rows = []
        for kid in kids:
            chance = kid.get("chance")
            if chance is None:
                chance = max(0.0, 1 - known) if len(missing) == 1 and known else (1 / len(kids) if not known else None)
            whole = kid.get("type") == "loot" and not self.kind_of(kid) and kid.get("apiName") not in self.names
            leaves = self.flatten(kid, top=whole)
            rows.append({"chance": _pct(chance), "items": self.items(leaves)})
        return [r for r in rows if r["items"]]


def _pct(value) -> str | None:
    if value is None:
        return None
    pct = round(value * 1000) / 10
    return f"{pct:g}%"


def _stage(api: str) -> int:
    match = re.search(r"Stage(\d+)", api)
    return int(match[1]) if match else 0


def build_rewards(set_number: int, tables: dict, lookup: dict, db: dict | None) -> dict | None:
    """Every loot table MetaTFT has for the season, grouped by what gives it."""
    names = names_from(lookup, db)
    reader = Reader(tables, names)
    loot = reader.loot
    mechanics = tables.get("mechanics") or {}
    out: list[dict] = []

    def subject(api: str | None, fallback: str) -> tuple[str, str | None, str | None]:
        for kind in ("traits", "augments", "items", "champions"):
            for e in (db or {}).get(kind) or []:
                if api and e.get("id") == api:
                    desc = (e.get("ability") or {}).get("desc") if kind == "champions" else e.get("desc")
                    return e["name"], e.get("icon"), desc
        return fallback, None, None

    def add(slug: str, api: str | None, fallback: str, groups: list[dict], links: list[str] | None = None):
        groups = [g for g in groups if g["rows"]]
        if not groups:
            return
        title, icon, desc = subject(api, fallback)
        out.append(
            {
                "slug": slug,
                "title": title,
                "icon": icon,
                "updated": None,
                "desc": desc,
                "url": PAGE,
                "groups": groups,
                "links": links if links is not None else ([title] if api else []),
            }
        )

    def group(title: str, node: dict | None, mode: str = "auto", columns: str = "Tỉ lệ") -> dict:
        rows = reader.rows(node, mode) if node else []
        return {"title": title, "note": None, "rows": rows, "columns": [columns], "labelled": True}

    def cat(name: str) -> dict:
        return loot.get(name) or {}

    # Trait and augment ladders: a counter's milestones, each paying a table.
    ladders = mechanics.get("cashoutLadders") or {}
    for key, unit, slug in (("eightBit", "điểm", "8-bit"), ("hyperpop", "Phấn Khích", "hyperpop"), ("trueDamage", "Hào Nhoáng", "true-damage")):
        ladder = ladders.get(key) or {}
        groups = []
        for tier in sorted(ladder.get("tiers") or [], key=lambda t: t.get("from") or 0):
            node = reader.by_api.get(tier.get("loot")) or cat(tier.get("lootCategory")).get(tier.get("lootTable"))
            start = f"{tier.get('from'):,}".replace(",", ".") if isinstance(tier.get("from"), int) else str(tier.get("from"))
            title = f"{start} {unit}" + (f" (đổi được {tier['goldValue']} giá trị)" if key == "trueDamage" and tier.get("goldValue") else "")
            g = group(title, node)
            bonus = cat(tier.get("lootCategory")).get(tier.get("bonusLootTable")) if tier.get("bonusLootTable") else None
            if bonus:
                g["rows"] += [dict(r, chance=r["chance"] or "thêm") for r in reader.rows(bonus)]
            groups.append(g)
        add(slug, ladder.get("trait"), key, groups)

    # By stage: "...Stage2", "...Stage3"...
    def staged(category: str, pattern: str, label=lambda n: f"Giai đoạn {n}", mode: str = "auto") -> list[dict]:
        keys = sorted((k for k in cat(category) if re.search(pattern, k)), key=lambda k: (_stage(k), k))
        return [group(label(_stage(k)) if callable(label) else label, cat(category)[k], mode) for k in keys]

    reader.trait = "Collab"
    add("collab", "DA_Collab19", "Collab", staged("collabCashouts", r"CashoutStage\d+$"))
    reader.trait = None
    for api, pattern in (("DA_CheatCodeGold", r"^DT_CheatCodeGoldLoot_Stage\d+$"), ("DA_CheatCodePrismatic", r"^DT_CheatCodePrismaticLoot_Stage\d+$")):
        add(api.lower(), api, "Mã Gian Lận", staged("cheatCode", pattern))
    magic = cat("magicRoll")

    def roll_label(key: str) -> str:
        which = re.search(r"Reward(\d)", key)
        name = "Giải bí mật" if "Secret" in key else "Giải độc đắc nhỏ" if "SmallJackpot" in key else "Giải độc đắc" if "Jackpot" in key else f"Phần thưởng {which[1]}" if which else key
        return (f"Giai đoạn {_stage(key)} · " if _stage(key) else "") + name

    for api, prefix in (("DA_ExpectedUnexpectedness", "DT_ExpectedUnexpectedness"), ("DA_MagicRoll", "DT_MagicRoll"), ("DA_SlightlyMagicRoll", "DT_SlightlyMagic")):
        keys = sorted((k for k in magic if k.startswith(prefix)), key=lambda k: (_stage(k), "Jackpot" in k or "Secret" in k, k))
        add(api.lower(), api, api, [group(roll_label(k), magic[k]) for k in keys])
    add("unearthed-treasure", "DA_Oceansong19_EconAugment", "Kho Báu Được Khai Quật",
        [group(f"Giai đoạn {_stage(k)}" + (" (đặc biệt)" if k.endswith("_Special") else ""), v)
         for k, v in sorted(cat("unearthedTreasure").items(), key=lambda kv: (_stage(kv[0]), kv[0]))])
    boosters = cat("boosterPacks")
    for api, key in (("DA_BoosterPack", "DT_BoosterPack_LootDistribution"), ("DA_BoosterPackPlus", "DT_BoosterPackPlus_LootDistribution"), ("DA_BoosterPackPlusPlus", "DT_BoosterPackPlusPlus_LootDistribution")):
        add(api.lower(), api, "Gói Tăng Cường", [group("Mỗi gói", boosters.get(key))])
    add("booster-box", "DA_BoosterBox", "Hộp Tăng Cường", staged("boosterPacks", r"^DT_BoosterBox_Stage\d+_LootDistribution$"))
    chaos = cat("callToChaos")
    add("call-to-chaos", "DA_CallToChaos", "Triệu Gọi Hỗn Mang",
        [group(f"Kết quả {k[-1]}" if re.search(r"Loot[A-E]$", k) else ("Trứng" if k.endswith("Egg") else f"Trang bị Người Đá {k[-1]}"), v, "bundle")
         for k, v in chaos.items()])
    reunion = cat("reunionShow")
    add("reunion-show", "DA_ReunionShowI", "Chương Trình Đoàn Tụ", [group("Chương Trình Đoàn Tụ", reunion.get("DT_ReunionTour_Silver_LootDistribution"))])
    add("reunion-show-ii", "DA_ReunionShowII", "Chương Trình Đoàn Tụ II", [group("Chương Trình Đoàn Tụ II", reunion.get("DT_ReunionShow_Gold_LootDistribution"))])
    warpath = cat("warpath")
    add("warpath", "DA_Warpath", "Đường Ra Trận", [group("Khi chọn", warpath.get("DT_Warpath_InitialLoot"), "bundle"), group("Khi hoàn thành", warpath.get("DT_Warpath_FinalLoot"), "bundle")])
    add("expedition", "DA_Expedition", "Cuộc Viễn Chinh", [group("Phần thưởng", cat("expedition").get("DT_Expedition"), "bundle")])
    add("stats-on-stats", "DA_StatsOnStats", "Bội Thu Chỉ Số", [group("Mỗi lần nhận", cat("statsOnStats").get("DT_StatsOnStats"), "pick")])
    for key, node in cat("prismaticTours").items():
        add(key.lower(), key.replace("DT_", "DA_", 1), key, [group("Nhận ngay", node, "bundle")])
    high = cat("renegadeHighRolling")
    add("high-rolling", "DA_Renegade19_HighRolling", "Đặt Cược Rủi Ro",
        [group(f"Tướng {re.search(r'Champion(\d)', k)[1]} vàng" if "Champion" in k else "Trang bị", high[k]) for k in sorted(high) if k.endswith("Pool")])
    ladder_keys = sorted(cat("traitLadder"), key=lambda k: int(re.sub(r"\D", "", k) or 0))
    add("trait-ladder", "DA_TraitLadder", "Thứ Hạng Tộc Hệ", [group("Mốc " + re.sub(r"\D", "", k), cat("traitLadder")[k]) for k in ladder_keys])
    add("seraphine", "DA_Seraphine19_IndieTrait", "Indie",
        [group("Lần 1 (Tân Binh)", cat("seraphineGifts").get("DT_Seraphine19_SpecialLootTable_FirstReward"), "bundle"),
         group("Lần 2 (Siêu Sao)", cat("seraphineGifts").get("DT_Seraphine19_SpecialLootTable_SecondReward_Container"), "bundle")])
    tf = cat("twistedFate")
    hands = [(k, v) for k, v in tf.items() if "HandLoot" in k]
    add("twisted-fate", "DA_TwistedFate19", "Twisted Fate",
        [group("Bộ Ba", tf.get("DT_TwistedFate19_3OfAKindLoot")), group("Tứ Quý (Hộp Bí Ẩn)", tf.get("DT_TwistedFate19_4OfAKindLoot")),
         group("Ngũ Quý (Hộp Bí Ẩn Hoàng Gia)", tf.get("DT_TwistedFate19_5OfAKindLoot")), group("Ngũ Quý lần sau", tf.get("DT_TwistedFate19_5OfAKindRepeatLoot"))]
        + [group("Bài đặc biệt: " + {"FireStarted": "Bốc Lửa", "RoyalFlush": "Thùng Phá Sảnh"}.get(k.rsplit("_", 1)[-1], reader.leaf(v, 1)["name"]), v, "bundle") for k, v in hands],
        links=["Tango"])
    spark = cat("ionicSparkGifts")
    add("ionic-spark", "DA_IonicSpark19", "Ionic Spark",
        [group(f"Bộ quà {k[-1]}", spark[k], "pick") for k in sorted(spark) if re.search(r"RewardTable\d$", k)])
    orbs = cat("orbs")
    orb_groups = []
    for color, label in (("Silver", "Ngọc Bạc"), ("Blue", "Ngọc Xanh"), ("Gold", "Ngọc Vàng")):
        for key in sorted(k for k in orbs if k.startswith(f"DA_{color}Orb_Stage")):
            stages = re.search(r"Stage([\d+]+)", key)[1]
            span = f"{stages[0]}+" if stages.endswith("+") else "-".join(stages)
            orb_groups.append(group(f"{label} (giai đoạn {span})", orbs[key]))
    if "DA_ItemAnvilComponentOrb" in orbs:
        orb_groups.append(group("Ngọc Xanh (gói trang bị)", orbs["DA_ItemAnvilComponentOrb"]))
    prisms = [orbs[k] for k in sorted(orbs) if k.startswith("DA_PrismOrb_")]
    if prisms:
        rows = [{"chance": f"Loại {n}", "items": reader.items(reader.flatten(node, top=True))} for n, node in enumerate(prisms, start=1)]
        orb_groups.append({"title": "Ngọc Kim Cương (ra ngẫu nhiên 1 loại, nhận cả gói)", "note": None, "rows": rows, "columns": ["Loại"], "labelled": True})
    add("orbs", None, "Ngọc PvE (lính & quái)", orb_groups)
    # Beat Drop: first a quality by chance, then a reward of that quality.
    beat = []
    for node in cat("beatDrop").values():
        for kid in reader.children(node):
            quality = "Cao cấp" if "High" in str(kid.get("apiName")) else "Thường"
            beat.append(group(f"Phần thưởng {quality.lower()} ({_pct(kid.get('chance'))})", reader.by_api.get(kid.get("apiName")) or kid))
    add("beat-drop", None, "Beat Drop", beat)
    encounters = cat("encounters")
    add("encounters", None, "Sự kiện mở màn", [group({"ItemForge": "Lò Rèn", "RadiantItemEncounter": "Trang Bị Ánh Sáng", "Salvager": "Máy Tái Chế"}.get(k.split("_")[-1], k.split("_")[-1]), v, "bundle") for k, v in encounters.items()])

    if not out:
        return None
    release = (tables.get("_metadata") or {}).get("release")
    return {"version": REWARDS_VERSION, "set": set_number, "source": "MetaTFT", "url": PAGE, "release": release, "tables": out}
