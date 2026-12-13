from giftcode_finder.tft_metatft_loot import build_rewards

LOOKUP = {
    "units": [{"apiName": "DA_Qiyana19", "name": "Qiyana", "cost": 2}],
    "items": [{"apiName": "DA_Reforger", "name": "Búa Rèn"}, {"apiName": "DA_Consumable_ItemRemover", "name": "Nam Châm Ma Thuật"}],
    "armory_items": [{"apiName": "DA_Consumable_LesserChampionDuplicator", "name": "Máy Sao Chép Tướng Cỡ Nhỏ"}],
    "augments": [], "traits": [],
    "extras": {"armoryKeys": [{"apiName": "DA_AnvilComponent", "name": "Gói Trang Bị Thành Phần"}], "loot": []},
}
DB = {"traits": [
    {"id": "DA_MissFortune19_UniqueTrait", "name": "8-Bit", "icon": "8bit.png", "desc": "Điểm cao."},
    {"id": "DA_TrueDamage19", "name": "True Damage", "icon": "td.png", "desc": ""},
    {"id": "DA_Collab19", "name": "Collab", "icon": "c.png", "desc": ""},
]}
GOLD = lambda n: {"apiName": "DA_GoldCoin", "type": "loot", "strategy": "Normal", "count": 1, "pickCount": n, "ref": True}
CHAMP = lambda cost, trait=False: {"apiName": "DT_19_ChampionsTable", "type": "table", "strategy": "Normal", "count": 1, "ref": True,
                                   "filters": ([{"type": "TFTActorDataHasTraitDataTableFilter"}] if trait else []) + [{"type": "DF_ChampionDataOfCost_C", "costs": [cost]}]}
TABLES = {
    "_metadata": {"release": "rls-19.1.0.1.Set19.Shipping.pbe"},
    "mechanics": {"cashoutLadders": {
        "eightBit": {"trait": "DA_MissFortune19_UniqueTrait", "tiers": [{"tier": 2, "from": 80000, "loot": "DA_MF_Cashout2", "lootTable": "DT_MF_Cashout2", "lootCategory": "missFortuneCashouts"}]},
        "trueDamage": {"trait": "DA_TrueDamage19", "tiers": [{"tier": 0, "from": 0, "goldValue": 1, "loot": "DA_TD0_Loot", "lootTable": "DT_TD0", "lootCategory": "trueDamageCashouts"}]},
    }},
    "lootTables": {
        "shared": {
            "DA_GoldCoin": [{"apiName": "DA_GoldCoin", "type": "loot", "count": 1}],
            "DT_TD0A": [{"apiName": "DA_Consumable_ItemRemover", "type": "item", "strategy": "Normal", "count": 1}],
            "DT_TD0B": [{"apiName": "DA_Reforger", "type": "item", "strategy": "Normal", "count": 1}],
        },
        "missFortuneCashouts": {
            "DA_MF_Cashout2": {"apiName": "DA_MF_Cashout2", "type": "loot", "contents": [
                {"apiName": "DA_Consumable_LesserChampionDuplicator", "type": "item", "strategy": "Normal", "count": 1}, GOLD(4)]},
        },
        "trueDamageCashouts": {
            "DT_TD0": {"apiName": "DT_TD0", "type": "table", "contents": [
                {"apiName": "DT_TD0A", "type": "table", "strategy": "All", "count": 1, "ref": True},
                {"apiName": "DT_TD0B", "type": "table", "strategy": "All", "count": 1, "ref": True}]},
        },
        "collabCashouts": {
            "DT_Collab19_CashoutStage2": {"apiName": "DT_Collab19_CashoutStage2", "type": "table", "contents": [
                {"apiName": "DA_Collab19_CashoutStage2_1", "type": "loot", "chance": 0.4, "contents": [dict(CHAMP(1, True), strategy="Repeat", count=2)]},
                {"apiName": "DA_Collab19_CashoutStage2_2", "type": "loot", "chance": 0.6, "contents": [CHAMP(2, True), {"apiName": "DA_Qiyana19", "type": "champion", "count": 1}]}]},
        },
        "boosterPacks": {},
    },
}


def test_metatft_tables_read_like_the_game():
    rewards = build_rewards(19, TABLES, LOOKUP, DB)
    assert rewards["source"] == "MetaTFT" and rewards["release"].startswith("rls-19.1")
    tables = {t["slug"]: t for t in rewards["tables"]}

    eight = tables["8-bit"]
    assert eight["title"] == "8-Bit" and eight["icon"] == "8bit.png" and eight["links"] == ["8-Bit"]
    group = eight["groups"][0]
    assert group["title"] == "80.000 điểm"
    # A cashout gives everything in it, its gold summed.
    assert [(r["chance"], [i["name"] for i in r["items"]]) for r in group["rows"]] == [(None, ["Máy Sao Chép Tướng Cỡ Nhỏ", "4 Vàng"])]

    # Options "A"/"B" given in full: one of them, equally likely.
    td = tables["true-damage"]["groups"][0]
    assert [(r["chance"], r["items"][0]["name"]) for r in td["rows"]] == [("50%", "Nam Châm Ma Thuật"), ("50%", "Búa Rèn")]

    collab = tables["collab"]["groups"][0]
    assert collab["title"] == "Giai đoạn 2"
    rows = [(r["chance"], [((i.get("qty") or 1), i["name"]) for i in r["items"]]) for r in collab["rows"]]
    assert rows == [("40%", [(2, "Tướng Collab 1 vàng")]), ("60%", [(1, "Tướng Collab 2 vàng"), (1, "Qiyana")])]
