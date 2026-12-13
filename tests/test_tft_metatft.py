import json

from giftcode_finder.tft import TftConfig, _game_data
from giftcode_finder.tft_db import build_db
from giftcode_finder.tft_metatft import has_set, render, step, to_game_data, url

# A trimmed copy of https://data.metatft.com/lookups/TFTSet19_latest_vi_vn.json
RAW = {
    "_metadata": {"set": "TFTSet19", "release": "rls-19.1"},
    "units": [
        {
            "apiName": "DA_19_Ahri",
            "name": "Ahri",
            "cost": 4,
            "shopUnit": True,
            "traits": ["K/DA", "Biên Đạo"],
            "stats": {"hp": 850, "mana": 30, "initialMana": 0, "damage": 30, "armor": 40, "magicResist": 40, "attackSpeed": 0.8, "range": 4},
            "ability": {
                "name": "Thiêu Rụi Tất Cả",
                "desc": '<Bright>Nội Tại:</> Nhận <TFTCurveTable row="FoxFiresPerCast"/> ngọn lửa, mỗi ngọn gây <TFTAttribute style="colorMagic" icon="icon.AP" attributeID="TFTCalculationAttributes.MagicDamageCalc1"/> sát thương phép.\r\n\r\nThưởng Hiện Tại: <TFTAttribute attributeID="TFTCalculationAttributes.Stack1"/> Sức Mạnh Phép Thuật',
                "attributeValues": {"TFTCalculationAttributes.MagicDamageCalc1": [28, 42, 400, 680]},
                "footer": [
                    {"desc": 'Sát Thương: <TFTAttribute icon="Icon.AP" attributeID="TFTCalculationAttributes.MagicDamageCalc1"/>', "show": True},
                    {"desc": 'Sát Thương <img id="Icon.AP"/>', "show": True},
                ],
            },
            "curveValues": {"FoxFiresPerCast": [[1, 2], [2, 3], [3, 4], [4, 2]]},
        },
        {
            "apiName": "DA_AkaliKDA19",
            "name": "Akali",
            "cost": 5,
            "shopUnit": True,
            "traits": ["K/DA"],
            "stats": {"hp": 1200},
            "ability": {
                "name": "Sk8er Gurl",
                "desc": 'Gây <TFTAttribute icon="icon.AD,icon.AP" attributeID="TFTCalculationAttributes.PhysicalDamageCalc1"/> sát thương vật lý.',
                "attributeValues": {"TFTCalculationAttributes.PhysicalDamageCalc1": [80, 120, 5999, 12000]},
                "attributeCalcs": {
                    "TFTCalculationAttributes.PhysicalDamageCalc1": {
                        "terms": [
                            {"op": "add", "type": "scaled", "scaling": "AttackDamage", "coefficient": [70, 105, 5000, 10000]},
                            {"op": "add", "type": "scaled", "scaling": "AbilityPower", "coefficient": [10, 15, 999, 2000]},
                        ]
                    }
                },
            },
        },
        {"apiName": "DA_Akali_TrueDamage19", "name": "Akali", "cost": 5, "shopUnit": True, "traits": ["True Damage"], "stats": {}, "ability": {}},
        {"apiName": "TFT19_Elise", "name": "Elise", "cost": 1, "shopUnit": False, "traits": ["Ionic Spark"], "stats": {}},
    ],
    "traits": [
        {
            "apiName": "DA_Hitmaker19",
            "name": "Hitmaker",
            "desc": "Tướng Hitmaker nhận <TFTCurveTable row=\"BaseAD\" format=\"p\"/> Sức Mạnh Công Kích.",
            "effects": [
                {"minUnits": 0, "desc": "Placeholder so validation lets me chuck it in"},
                {"minUnits": 2, "maxUnits": 3, "style": 1, "desc": '(2) <TFTCurveTable row="NumHitmakers" column="1"/> Tai To, <TFTCurveTable row="BonusAD" format="percent" icon="icon.AD" column="1"/>'},
                {"minUnits": 4, "maxUnits": 25, "style": 4, "desc": '(4) <TFTCurveTable row="NumHitmakers" column="2"/> Tai To, <TFTCurveTable row="BonusAD" format="percent" icon="icon.AD" column="2"/>'},
            ],
            "curveValues": {"BaseAD": [[0, 0], [1, 0.12]], "NumHitmakers": [[0, 0], [2, 2]], "BonusAD": [[0, 0], [2, 0.4]]},
        },
        {"apiName": "DA_Pentakill19", "name": "Pentakill", "desc": 'Nhận <TFTCurveTable row="ADAP" format="p"/> <img id="icon.AD"/><img id="icon.AP"/>.', "effects": [], "curveValues": {"ADAP": [[1, 0.15]]}},
    ],
    "items": [
        {"apiName": "DA_Component_BFSword", "name": "Kiếm B.F.", "desc": "", "statLine": '<TFTCurveTable row="AD%" icon="icon.AD" format="percent" type="stat"/>', "tags": ["Component"], "composition": [], "curveValues": {"AD%": [[1, 0.1]]}},
        {"apiName": "DA_Component_RecurveBow", "name": "Cung Gỗ", "desc": "", "statLine": '<TFTCurveTable row="AS" icon="icon.AS" format="percentMinusOne" type="stat"/>', "tags": ["Component"], "composition": [], "curveValues": {"AS": [[1, 1.1]]}},
        {
            "apiName": "DA_GiantSlayer",
            "name": "Diệt Khổng Lồ",
            "desc": 'Nhận thêm <TFTCurveTable row="Amp" format="percent"/> Khuếch Đại Sát Thương.',
            "statLine": "",
            "tags": ["Item.Equippable.Item.Craftable"],
            "composition": ["DA_Component_RecurveBow", "DA_Component_BFSword"],
            "curveValues": {"Amp": [[1, 0.15]]},
        },
        {"apiName": "DA_GiantSlayer_Radiant", "name": "Diệt Khổng Lồ Ánh Sáng", "desc": "", "tags": ["Radiant"], "composition": []},
        {"apiName": "DA_ChaliceOfPower", "name": "Cốc Sức Mạnh", "desc": "", "tags": ["Item.Equippable.Item.Support"], "composition": []},
    ],
    "augments": [
        {"apiName": "DA_AdvancedLoan", "name": "Vay Tạm Ứng", "desc": 'Nhận <TFTCurveTable row="Gold"/> Vàng.', "rarity": "Gold", "rounds": ["2-1"], "curveValues": {"Gold": [[1, 24]]}},
        {"apiName": "DA_Tiered2", "name": "Mô Hình, Cấp 2", "desc": "Cấp 2.", "rarity": "Silver", "rounds": []},
        {"apiName": "DA_Box", "name": "Hộp Mù", "desc": "Bạc.", "rarity": "Silver", "rounds": ["3-2", "4-2"]},
        {"apiName": "DA_Box_Prismatic", "name": "Hộp Mù", "desc": "Kim cương.", "rarity": "Prismatic", "rounds": ["4-2"]},
    ],
}
ICONS = {"DA_19_Ahri": "https://ddragon.leagueoflegends.com/cdn/x/img/tft-champion/DA_19_Ahri.png"}


def test_curve_rows_read_like_the_game():
    curve = {"N": [[0, 0], [2, 2]], "Stun": [[1, 2], [3, 30], [4, 30]], "One": [[1, 8]]}
    # A champion's row holds a value up to the next key (5-cost 3-star values)...
    assert [step(curve, "Stun", s) for s in (1, 2, 3)] == [2, 2, 30]
    # ...a trait's runs straight between keys.
    assert step(curve, "N", 1, linear=True) == 1 and step(curve, "N", 1) == 0
    assert step(curve, "one", 3) == 8  # one key: the same everywhere, rows found case-insensitively
    assert step(curve, "Missing", 1) is None


def test_texts_get_their_numbers():
    unit = RAW["units"][0]
    text = render(unit["ability"]["desc"], unit, per_star=True)
    assert "Nhận 2/3/4 ngọn lửa" in text
    assert "gây 28/42/400 (SMPT) sát thương phép" in text
    assert "Thưởng Hiện Tại: ?" in text  # an in-game counter: tft_db.clean drops the line
    akali = RAW["units"][1]
    assert "Gây 70/105/5000% SMCK + 10/15/999 SMPT sát thương" in render(akali["ability"]["desc"], akali, per_star=True)
    trait = RAW["traits"][1]
    assert " ".join(render(trait["desc"], trait).split()) == "Nhận 15% SMCK+SMPT ."


def test_a_season_becomes_a_stat_sheet():
    assert has_set(RAW, 19) and not has_set(RAW, 18)
    assert url("https://data.metatft.com/lookups/", 19, "vi_VN") == "https://data.metatft.com/lookups/TFTSet19_latest_vi_vn.json"
    db = build_db(to_game_data(RAW, 19, ICONS), 19, "https://raw.communitydragon.org/latest/game/")
    assert db["source"] == "MetaTFT"

    champs = {c["id"]: c for c in db["champions"]}
    assert set(champs) == {"DA_19_Ahri", "DA_AkaliKDA19", "DA_Akali_TrueDamage19"}  # shop units only
    ahri = champs["DA_19_Ahri"]
    assert ahri["icon"] == ICONS["DA_19_Ahri"] and ahri["stats"]["hp"] == 850
    assert ahri["ability"]["desc"].startswith("Nội Tại: Nhận 2/3/4 ngọn lửa")
    assert "Thưởng Hiện Tại" not in ahri["ability"]["desc"]
    assert ahri["ability"]["variables"] == [{"name": "Sát Thương", "value": "28/42/400 (SMPT)"}]
    # Two Akali: told apart, so each opens its own sheet.
    assert champs["DA_AkaliKDA19"]["name"] == "Akali (K/DA)"
    assert champs["DA_Akali_TrueDamage19"]["name"] == "Akali (True Damage)"

    hitmaker = next(t for t in db["traits"] if t["name"] == "Hitmaker")
    assert hitmaker["desc"] == "Tướng Hitmaker nhận 12% Sức Mạnh Công Kích."
    assert [(b["min"], b["text"]) for b in hitmaker["breakpoints"]] == [(2, "(2) 1 Tai To, 20% (SMCK)"), (4, "(4) 2 Tai To, 40% (SMCK)")]

    items = {i["name"]: i for i in db["items"]}
    assert items["Kiếm B.F."]["kind"] == "component" and items["Kiếm B.F."]["stats"] == [{"label": "SMCK", "value": "10%"}]
    assert items["Cung Gỗ"]["stats"] == [{"label": "Tốc đánh", "value": "10%"}]
    slayer = items["Diệt Khổng Lồ"]
    assert slayer["kind"] == "completed" and slayer["from"] == ["Cung Gỗ", "Kiếm B.F."]
    assert slayer["desc"] == "Nhận thêm 15% Khuếch Đại Sát Thương."
    assert items["Diệt Khổng Lồ Ánh Sáng"]["kind"] == "radiant" and items["Cốc Sức Mạnh"]["kind"] == "support"

    augs = {(a["name"], a["tier"]): a for a in db["augments"]}
    loan = augs[("Vay Tạm Ứng", 2)]
    assert loan["pool"] is True and loan["stages"] == ["2-1"] and loan["desc"] == "Nhận 24 Vàng."
    assert augs[("Mô Hình, Cấp 2", 1)]["pool"] is False  # no round: not offered
    assert augs[("Hộp Mù", 1)]["stages"] == ["3-2", "4-2"] and augs[("Hộp Mù", 3)]["stages"] == ["4-2"]


class _Response:
    def __init__(self, text):
        self.text = text


class _Fetcher:
    def __init__(self, pages):
        self.pages = pages
        self.urls = []

    def fetch(self, link, **_):
        self.urls.append(link)
        if link not in self.pages:
            raise RuntimeError(f"404 {link}")
        return _Response(self.pages[link])


def test_a_season_community_dragon_lacks_comes_from_metatft_before_data_dragon():
    cdragon = {"setData": [{"number": 18, "champions": [{"apiName": "TFT18_A", "name": "A", "traits": ["X"], "cost": 1}]}], "items": []}
    fetcher = _Fetcher(
        {
            "https://raw.communitydragon.org/latest/cdragon/tft/vi_vn.json": json.dumps(cdragon),
            "https://data.metatft.com/lookups/TFTSet19_latest_vi_vn.json": json.dumps(RAW),
        }
    )
    config = TftConfig(listings=["https://x"], names_url="https://raw.communitydragon.org/latest/cdragon/tft/{locale}.json", ddragon=None)
    logs = []
    data, _ = _game_data(config, "vi_vn", 19, {}, fetcher, logs.append, None, "")
    assert data["setData"][0]["source"] == "MetaTFT"
    assert any("MetaTFT" in line for line in logs)
    # A season Community Dragon has is still read from it.
    data, _ = _game_data(config, "vi_vn", 18, {}, fetcher, logs.append, None, "")
    assert data is cdragon or data["setData"][0]["number"] == 18
