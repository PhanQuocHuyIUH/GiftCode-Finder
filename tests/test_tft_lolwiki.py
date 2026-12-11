from giftcode_finder.tft_lolwiki import clean, enrich, enrich_items, parse_lua_table, season

UNITS = """-- <pre>
return {
  ["Akali"] = {
      [18] = { ["hp"] = 650, ["origin"] = {"Old"}, ["class"] = {""} },
      [19] = {
        ["tier"] = 5,
        ["origin"] = {"K/DA"},
        ["class"] = {""},
        ["abilityname"] = "Sk8er Gurl",
        ["active"] = "Deal ({{as|{{ap|70|105|5000}}% {{tiptft|AD|{{as|AD}}}}}}) {{as|physical damage}}.<br>'''Bold''' end.",
        ["hp"] = 1200, ["mana"] = 45, ["startmana"] = 0, ["ad"] = 60, ["as"] = 0.85,
        ["range"] = 1, ["arm"] = 60, ["mr"] = 60, ["role"] = "Attack Assassin",
      },
  },
  ["Akali True Damage"] = { [19] = { ["hp"] = 1000, ["origin"] = {"True Damage"}, ["class"] = {"Rapidfire"} } },
}
"""
TRAITS = """return { ["K/DA"] = { [19] = { ["synergy"] = "K/DA sings.<br>[[File:x.png|20px]] (3{{sl|1}}) POP/STARS: {{as|8% less Mana}}.<br>(5{{sl|1}}) DRUM: Shield." } } }"""


def test_lua_tables():
    data = parse_lua_table(UNITS)
    assert data["Akali"][18]["hp"] == 650 and data["Akali"][19]["as"] == 0.85
    assert data["Akali"][19]["origin"] == ["K/DA"]
    assert parse_lua_table("return { 1, 2, x = 'a\\'b', [\"k\"] = true, n = nil }") == {1: 1, 2: 2, "x": "a'b", "k": True, "n": None}
    assert clean("Deal {{as|{{ap|70|105|5000}}% AD}}") == "Deal 70/105/5000% AD"


def test_a_data_dragon_sheet_gets_stats_traits_and_items():
    units = season(parse_lua_table(UNITS), 19)
    traits = season(parse_lua_table(TRAITS), 19)
    db = {
        "champions": [
            {"id": "DA_AkaliKDA19", "name": "Akali", "stats": {}, "traits": []},
            {"id": "DA_Akali_TrueDamage19", "name": "Akali", "stats": {}, "traits": []},
        ],
        "traits": [{"id": "DA_KDA19", "name": "K/DA", "desc": "", "breakpoints": []}],
        "items": [{"id": "DA_BT", "name": "Huyết Kiếm", "desc": "", "stats": [], "from": []}],
    }
    assert enrich(db, units, traits, {"Rapidfire": "Tốc Chiến"}) == {"champions": 2, "traits": 1}
    kda, true_damage = db["champions"]
    assert kda["stats"]["hp"] == 1200 and kda["traits"] == ["K/DA"] and kda["ability"]["desc"] == "Deal (70/105/5000% AD) physical damage.\nBold end."
    assert true_damage["stats"]["hp"] == 1000 and true_damage["traits"] == ["True Damage", "Tốc Chiến"]
    trait = db["traits"][0]
    assert trait["desc"] == "K/DA sings." and [b["min"] for b in trait["breakpoints"]] == [3, 5]
    assert trait["breakpoints"][0]["text"] == "POP/STARS: 8% less Mana."
    items = {"Bloodthirster": {"Current": {"stats": {"ad": 15, "mr": 20}, "pass": "Shield {{as|25%}}.", "recipe": ["B. F. Sword", "Negatron Cloak"]}}}
    names = {"Bloodthirster": "Huyết Kiếm", "B.F. Sword": "Kiếm B.F.", "Negatron Cloak": "Áo Choàng Bạc"}
    assert enrich_items(db, items, "Current", names) == 1
    bt = db["items"][0]
    assert bt["desc"] == "Shield 25%." and bt["from"] == ["Kiếm B.F.", "Áo Choàng Bạc"]
    assert bt["stats"] == [{"label": "SMCK", "value": "15%"}, {"label": "Kháng phép", "value": "20"}]
