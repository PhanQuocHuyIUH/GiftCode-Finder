import json

from giftcode_finder.neo import (
    NeoConfig,
    _skill_titles,
    build,
    clean,
    parse_dex,
    parse_monster,
    parse_skill,
    parse_tiers,
    skill_key,
    template,
    update,
)

NIGHTLORD = """{{Monsterbox
|image = Nightlord.png
|element = Shadow
|number = 833
|stars = 6
|cost = 13
|loc_type1 = Ultra-Evolve
|loc_desc1a = Nighthorse
|askill1 = Gigablight
|askill2 = Timestrike
|askill3 = Ultradusk (All)
|pskill1 = Poison Revenge
|sskill = Timestrike All
|stat_ihp = 1155
|stat_mhp = 3,868
|stat_ispd = 34
|stat_mspd = 68
|initform = Ponyus
|2ndform = Nighthorse
|finalform = Nightlord
}}
----
-- [[User:Someone|Someone]] 22:32, October 16, 2016 (UTC)"""

# Older pages close the template on the same line and use lower-case elements.
MANTIS = "{{Monsterbox\n|number = 9\n|element = water\n|stars = 4.5\n|askill1 = Gigawave(all)\n|finalform = Mantisamurai\n|initform=Mantisword|2ndform=Mantislayer}}"

SKILL = """{{MoveBox
|seconds         = Passive
|description     = When {{CT|this monster is killed|green}}, it {{CT|poisons|blue}} [[:Category:Holy|Holy]] foes.<br>Once.
|strong          = [[Hold Ground]]
|weak            =
}}
[[Category:Moves]]"""


def test_template_and_clean():
    box = template(MANTIS, "Monsterbox")
    assert box["initform"] == "Mantisword" and box["2ndform"] == "Mantislayer"
    assert clean("{{CT|1 enemy|green}} and [[Foo|bar]] '''x''' {{Unknown|y}}") == "1 enemy and bar x"


def test_monster_page():
    m = parse_monster("Nightlord", NIGHTLORD)
    assert (m["no"], m["element"], m["stars"], m["rarity"], m["cost"]) == (833, "Shadow", "6", "Legendary", 13)
    assert m["skills"] == {"active": ["Gigablight", "Timestrike", "Ultradusk (All)"], "passive": ["Poison Revenge"], "secret": "Timestrike All"}
    assert m["stats"] == {"hp": [1155, 3868], "spd": [34, 68]}
    assert m["evo"] == ["Ponyus", "Nighthorse", "Nightlord"]
    assert m["from"] == [{"type": "Ultra-Evolve", "desc": ["Nighthorse"]}]
    old = parse_monster("Mantisword", MANTIS)
    assert old["element"] == "Water" and old["rarity"] == "Super Epic" and old["evo"] == ["Mantisword", "Mantislayer", "Mantisamurai"]


def test_skill_page_and_names():
    s = parse_skill(SKILL)
    assert s["passive"] and s["desc"] == "When this monster is killed, it poisons Holy foes.\nOnce." and s["strong"] == "Hold Ground"
    assert skill_key("Gigawave(all)") == skill_key("Gigawave  (All)") == "gigawave (all)"
    assert "Gigawave (All)" in _skill_titles("gigawave (all)")
    assert "LINK Double Poison Eater" in _skill_titles("link double poison eater")


def test_dex_page():
    text = "{{MonsterDex\n|1=Momo (7 Star)\n|2=Mojicore\n|3=\n}}"
    assert parse_dex("MonsterDex/3001-3100", text) == [(3001, "Momo (7 Star)"), (3002, "Mojicore")]


def lightbox(name, url="https://cdn.test/x.png"):
    return f'<a class="lightbox" href="{url}" title="{name}"><img src="{url}" alt="{name}"></a>'


TIER_POSTS = [
    {"username": "Killer", "cooked": "<p>Notes</p>"},
    {
        "username": "Killer",
        "cooked": "<h2>PvE tier list</h2><details><summary>Mythics</summary><h2>S+</h2><p>"
        + lightbox("Jingwei")
        + "</p><h2>A</h2><p>"
        + lightbox("Kamiwyrm (s)")
        + "</p></details>",
    },
    {"username": "Killer", "cooked": "<h2>PvP tier list</h2><details><summary>Legendaries</summary><h2>S</h2><p>" + lightbox("Garden Fairy Lily") + "</p></details>"},
    {"username": "Someone", "cooked": "<h2>PvP tier list</h2><details><summary>Mythics</summary><h2>F</h2><p>" + lightbox("Jingwei") + "</p></details>"},
]


def test_tier_list_posts():
    tiers, images = parse_tiers(TIER_POSTS)
    assert tiers == {"pve": {"Mythic": {"S+": ["Jingwei"], "A": ["Kamiwyrm (s)"]}}, "pvp": {"Legendary": {"S": ["Garden Fairy Lily"]}}}
    assert images["jingwei"] == "https://cdn.test/x.png"


class FakeSite:
    """The wiki API and the forum, answering from small fixtures."""

    def __init__(self):
        self.pages = {"Nightlord": NIGHTLORD, "Gardenfairy Lily": NIGHTLORD.replace("833", "900").replace("Shadow", "Holy").replace("image = Nightlord.png", "image = Lily.png"), "Poison Revenge": SKILL}

    def __call__(self, url):
        from urllib.parse import parse_qs, urlparse

        u = urlparse(url)
        if "forum.test" in url:
            if url.endswith("/t/1.json"):
                return json.dumps({"title": "Tier list", "post_stream": {"stream": [1, 2, 3], "posts": [dict(p, id=i + 1, post_number=i + 1, updated_at="2026-11-30T00:00:00Z") for i, p in enumerate(TIER_POSTS[:3])]}})
            raise AssertionError(url)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if q.get("list") == "embeddedin":
            return json.dumps({"query": {"embeddedin": [{"title": "Nightlord"}, {"title": "Gardenfairy Lily"}]}})
        if q.get("list") == "allimages":
            return json.dumps({"query": {"allimages": [{"name": "Nightlord_Thumb.png"}, {"name": "Garden_Fairy_Lily.png"}]}})
        if q.get("list") == "allpages":
            return json.dumps({"query": {"allpages": [{"title": "MonsterDex/801-900"}]}})
        if q.get("prop") == "imageinfo":
            pages = [{"title": t, "imageinfo": [{"thumburl": f"https://img.test/{t}"}]} for t in q["titles"].split("|") if "Nightlord" in t or "Garden_Fairy" in t]
            return json.dumps({"query": {"pages": pages}})
        if q.get("prop") == "revisions":
            text = dict(self.pages, **{"MonsterDex/801-900": "{{MonsterDex\n|33=Nightlord\n|50=Jingwei (5 Star)\n}}"})
            pages = [{"title": t, "revisions": [{"slots": {"main": {"content": text[t]}}}]} for t in q["titles"].split("|") if t in text]
            return json.dumps({"query": {"pages": pages}})
        raise AssertionError(url)


def test_build_and_update(tmp_path):
    config = NeoConfig(api="https://wiki.test/api.php", wiki="https://wiki.test/wiki/", tier_topic="https://forum.test/t/1")
    data = build(config, FakeSite(), log=lambda *_: None)
    names = [m["name"] for m in data["monsters"]]
    assert names == ["Gardenfairy Lily", "Jingwei (5 Star)", "Nightlord"]
    night = data["monsters"][2]
    assert night["no"] == 833 and night["page"] and night["img"] == "https://img.test/File:Nightlord Thumb.png"
    jing = data["monsters"][1]
    # No wiki page: rarity and picture come from the tier list, ranks to every star form.
    assert jing["rarity"] == "Mythic" and jing["tier"] == {"pve": "S+"} and jing["img"] == "https://cdn.test/x.png" and not jing["page"]
    assert data["monsters"][0]["tier"] == {"pvp": "S"}  # "Garden Fairy Lily" in the tier list
    # No "Gardenfairy Lily Thumb.png": the wiki's "Garden_Fairy_Lily.png" is the same name spelled otherwise.
    assert data["monsters"][0]["img"] == "https://img.test/File:Garden_Fairy_Lily.png"
    assert data["skills"]["poison revenge"]["passive"]
    assert data["tiers"]["images"] == {"kamiwyrm (s)": "https://cdn.test/x.png"}

    path = tmp_path / "neo.json"
    first = update(config, path, FakeSite(), log=lambda *_: None)
    assert first.changed and not first.errors
    again = update(config, path, FakeSite(), log=lambda *_: None)
    assert not again.changed and again.data["updated_at"] == first.data["updated_at"]


def test_a_broken_site_keeps_the_saved_data(tmp_path):
    path = tmp_path / "neo.json"
    path.write_text(json.dumps({"monsters": [{"name": "Old"}], "updated_at": "x"}), encoding="utf-8")

    def down(url):
        raise OSError("HTTP 503")

    result = update(NeoConfig(), path, down, log=lambda *_: None)
    assert result.errors and result.data["monsters"] == [{"name": "Old"}]
    assert json.loads(path.read_text(encoding="utf-8"))["updated_at"] == "x"


def test_warroom_fills_what_the_wiki_lacks():
    from giftcode_finder.neo import _attach_warroom

    records = {
        "Airangel02": {"id": "Airangel02", "archetype": "FastAngelDude.2", "index": 3093, "name": "Voltariel", "element": "Air", "cost": 8, "stars": 7.08, "stats": {"HP": 2463, "Attack": 3990, "Defense": 2315, "Speed": 1161}, "shiny": False, "skinOf": None, "revivedOf": None},
        "Airangel02s": {"id": "Airangel02s", "index": 3093, "name": "Voltariel", "element": "Air", "cost": 8, "stars": 7.08, "stats": {}, "shiny": True, "skinOf": None, "revivedOf": None},
        "Darkpegasus04": {"id": "Darkpegasus04", "index": 833, "name": "Nightlord", "element": "Death", "cost": 15, "stars": 8.47, "stats": {"HP": 3867, "Attack": 5720, "Defense": 3360, "Speed": 816}, "shiny": False, "skinOf": None, "revivedOf": None},
    }
    files = {
        "https://wr.test/data/game/monsters.json": records,
        "https://wr.test/data/game/elements.json": {"Air": "Storm", "Death": "Shadow"},
        "https://wr.test/data/game/skill_texts.en.json": {
            "FastAngelDude.2": [
                {"kind": "active", "name": "Vigor Countershock", "text": "Deals medium damage to 2 enemies.", "tu": 100},
                {"kind": "passive", "name": "Stun Converter", "text": "Seconds reset to 0."},
                {"kind": "secret", "name": "Big One", "text": "Once.", "tu": 50, "uses": 1},
            ]
        },
        "https://wr.test/data/game/rarities.json": [{"level": 7, "min": 9, "name": "Mythic"}, {"level": 6, "min": 8, "name": "Legendary"}, {"level": 5, "min": 7.3, "name": "Super Epic"}, {"level": 4, "min": 6.7, "name": "Epic"}],
    }
    voltariel = {"name": "Voltariel", "no": 3093, "skills": {}, "stats": {}, "evo": [], "from": []}
    nightlord = {"name": "Nightlord", "no": 833, "element": "Shadow", "rarity": "Legendary", "cost": 13, "stats": {"hp": [1155, 3868]}}
    archetypes = {}
    icons, added = _attach_warroom([voltariel, nightlord], "https://wr.test/", lambda url: json.dumps(files[url]), log=lambda *_: None, archetypes=archetypes)
    assert [m["name"] for m in added] == ["Voltariel (Shiny)"]  # a game record no wiki entry claims
    assert voltariel["arch"] == "FastAngelDude.2" and voltariel["skills"] == {"active": ["Vigor Countershock"], "passive": ["Stun Converter"], "secret": "Big One"}
    assert archetypes["FastAngelDude.2"][2] == {"kind": "secret", "name": "Big One", "text": "Once.", "time": 50, "uses": 1}
    assert icons[id(voltariel)] == "https://wr.test/assets/icons/game/Airangel02.png"
    assert (voltariel["element"], voltariel["cost"], voltariel["_rarity"]) == ("Storm", 8, "Epic")
    assert voltariel["stats"] == {"hp": [None, 2463], "atk": [None, 3990], "def": [None, 2315], "spd": [None, 97]} and voltariel["stats_from"] == "WarRoom"
    # The wiki's stats stay; element and cost are the game's.
    assert nightlord["cost"] == 15 and nightlord["stats"] == {"hp": [1155, 3868]} and "stats_from" not in nightlord


def test_warroom_matches_by_name_when_the_wiki_number_slips():
    from giftcode_finder.neo import _attach_warroom

    def rec(id_, index, name, **extra):
        return {"id": id_, "archetype": f"{id_}.0", "index": index, "name": name, "element": "Earth", "cost": 5, "stars": 5.0, "stats": {"HP": 1, "Attack": 1, "Defense": 1, "Speed": 12}, "shiny": False, "skinOf": None, "revivedOf": None, "lineKey": id_, "type": "Plant", **extra}

    records = [
        rec("Vine01", 2044, "Vineye"),
        rec("Vine02", 2045, "Vineglare"),
        rec("Loch01", 710, "Loch"),
        rec("Lochur01", 1249, "Loch", shiny=True, element="Death"),
        rec("Gummy03", 3058, "G.D. Lemon", factions=["Gummydragon", "Shiny"], toggleCost=13),
        rec("New01", 3101, "Hotaru"),
    ]
    files = {
        "https://wr.test/data/game/monsters.json": {r["id"]: r for r in records},
        "https://wr.test/data/game/elements.json": {"Earth": "Earth", "Death": "Shadow"},
        "https://wr.test/data/game/skill_texts.en.json": {f"{r['id']}.0": [{"kind": "active", "name": f"{r['id']} hit", "text": "Hits.", "tu": 100}] for r in records},
        "https://wr.test/data/game/rarities.json": [{"level": 4, "min": 4, "name": "Epic"}],
        "https://wr.test/data/game/types.json": {"Plant": "Plant"},
        "https://wr.test/data/game/factions.json": {"Gummydragon": "Gummydragon"},
        "https://wr.test/data/pvp_season.json": {"lists": {"limited": {"lines": ["Gummy03"], "max": 1}}},
        "https://wr.test/data/tiers.json": {"Gummy03": {"roles": ["pve:Combo", "pvp:Others"], "hpBoost": "A"}},
    }
    # The wiki's dex has Vineye at Vineglare's number and Vineglare one before.
    vineye = {"name": "Vineye", "no": 2045, "element": "Fire", "stats": {}}
    vineglare = {"name": "Vineglare", "no": 2044, "stats": {}}
    shiny = {"name": "Loch/Shiny", "no": 1249, "element": "Water", "stats": {}}
    loch = {"name": "Loch", "no": 710, "stats": {}}
    lemon = {"name": "Gummydragon Lemon", "no": 3058, "stats": {}}
    icons, added = _attach_warroom([vineye, vineglare, shiny, loch, lemon], "https://wr.test", lambda url: json.dumps(files[url]), log=lambda *_: None)
    assert (vineye["no"], vineye["arch"], vineye["element"]) == (2044, "Vine01.0", "Earth")
    assert (vineglare["no"], vineglare["arch"]) == (2045, "Vine02.0")
    assert (shiny["arch"], shiny["element"], loch["arch"]) == ("Lochur01.0", "Shadow", "Loch01.0")
    # One line: the shiny copy is marked as such, the plain Loch is its final form.
    assert (loch["line"], loch.get("final"), loch["stage"]) == ("Loch01", True, 1)
    assert (shiny["line"], shiny["variant"], shiny.get("final")) == ("Lochur01", "shiny", None)
    assert (lemon["arch"], lemon["faction"], lemon["secret_cost"], lemon["pvp_limit"], lemon["type"]) == ("Gummy03.0", ["Gummydragon"], 13, 1, ["Plant"])
    assert lemon["_extras"] == {"final": True, "roles": ["pve:Combo", "pvp:Others"], "hp_boost": "A", "form2": None}
    assert "_extras" not in vineye
    # The newest monster, not in the wiki yet, is added from the game's data.
    assert [(m["name"], m["no"], m["arch"]) for m in added] == [("Hotaru", 3101, "New01.0")]
    assert icons[id(added[0])] == "https://wr.test/assets/icons/game/New01.png"


def test_offers_are_judged_by_the_tier_list():
    from giftcode_finder.neo import fetch_eggs, judge, manual_packs

    mythic = {"name": "Selene (7 Star)", "rarity": "Mythic", "tier": {"pve": "S+", "pvp": "C"}, "line": "Moon", "final": True}
    early = {"name": "Selene (5 Star)", "rarity": "Mythic", "tier": {"pve": "S+", "pvp": "C"}, "line": "Moon"}
    legend = {"name": "Doomhoof", "rarity": "Legendary", "tier": {"pve": "E", "pvp": "S"}, "line": "Hoof", "final": True}
    new = {"name": "Hotaru (7 Star)", "rarity": "Mythic", "line": "Fly", "final": True}
    monsters = [mythic, early, legend, new]
    assert judge([mythic, legend], "pve") == {"verdict": "buy", "best": "Selene (7 Star)", "tier": "S+", "good": 1}
    # In PvP the mythic is a C: the S legendary only makes the egg worth a look.
    assert judge([mythic, legend], "pvp") == {"verdict": "consider", "best": "Doomhoof", "tier": "S", "good": 1}
    # A bundle gives all of its monsters: 3 worth a team slot make it worth buying.
    se = [{"name": f"SE {i}", "rarity": "Super Epic", "tier": {"pvp": "S+"}} for i in range(2)]
    assert judge([legend, *se], "pvp")["verdict"] == "consider"
    assert judge([legend, *se], "pvp", bundle=True) == {"verdict": "buy", "best": "Doomhoof", "tier": "S", "good": 3}
    assert judge([legend], "pvp")["verdict"] == "consider"
    assert judge([new], "pvp") == {"verdict": "unranked"}

    featured = {"eggs": [
        {"end": "2999-01-01T03:00:00Z", "mythic": "Moon", "others": ["Hoof"]},
        {"end": "2000-01-01T03:00:00Z", "mythic": "Fly", "others": []},  # over
        {"end": "2999-01-01T03:00:00Z", "mythic": "Gone", "others": []},  # not in the data
    ]}
    eggs = fetch_eggs("https://wr.test/", lambda url: json.dumps(featured), monsters)
    assert [(e["kind"], e["monsters"], e["until"], e["pve"]["verdict"]) for e in eggs] == [("egg", ["Selene (7 Star)", "Doomhoof"], "2999-01-01T03:00:00Z", "buy")]

    packs = manual_packs(
        [
            {"name": "Gói Hotaru", "price": "120 gem", "monsters": ["Hotaru", "Doomhoof"], "note": "kèm vàng"},
            {"name": "Gói cũ", "until": "2000-01-01 03:00", "monsters": ["Selene"]},
        ],
        monsters,
    )
    # "Hotaru" is the mythic's final form; the old pack is gone.
    assert [(p["title"], p["monsters"], p["price"], p["note"], p["pvp"]["verdict"]) for p in packs] == [("Gói Hotaru", ["Hotaru (7 Star)", "Doomhoof"], "120 gem", "kèm vàng", "consider")]
    # "Searguard" is Searguard, not its shiny copy listed first.
    shiny = {"name": "Searguard (Shiny)", "rarity": "Super Epic"}
    plain = {"name": "Searguard", "rarity": "Super Epic", "final": True}
    assert manual_packs([{"name": "x", "monsters": ["Searguard"]}], [shiny, plain])[0]["monsters"] == ["Searguard"]


def test_an_offer_counts_a_mythic_by_its_one_copy():
    from giftcode_finder.neo import judge

    def myth(name, tier, form2=None):
        return {"name": name, "rarity": "Mythic", "tier": {"pvp": tier}, **({"form2": form2} if form2 else {})}

    # 2nd form about as good as awakened: the list's own rank.
    assert judge([myth("Hotaru", "S", 1)], "pvp") == {"verdict": "buy", "best": "Hotaru", "tier": "S", "good": 1, "form2": 1}
    # Usable but a little lower: one rank down (S- -> A).
    assert judge([myth("Maeve", "S-", 2)], "pvp")["verdict"] == "consider"
    assert judge([myth("Maeve", "S+", 2)], "pvp")["verdict"] == "buy"
    assert judge([myth("Maeve", "B", 2)], "pvp")["verdict"] == "skip"  # C with one copy
    # Weak until awakened (4 copies): worth a look only if strong awakened, and never a team slot.
    assert judge([myth("Emberelle", "S+", 3)], "pvp") == {"verdict": "consider", "best": "Emberelle", "tier": "S+", "good": 0, "form2": 3}
    assert judge([myth("Daji", "A", 3)], "pvp")["verdict"] == "skip"
    # A bundle's own good monsters still make it worth buying.
    legends = [{"name": f"L{i}", "rarity": "Legendary", "tier": {"pvp": "S"}} for i in range(3)]
    assert judge([myth("Emberelle", "S+", 3), *legends], "pvp", bundle=True)["verdict"] == "buy"
    # Not rated for its 2nd form: by its rank, as before.
    assert judge([myth("Noelith", "S")], "pvp") == {"verdict": "buy", "best": "Noelith", "tier": "S", "good": 1}


def test_tier_names_the_list_writes_its_own_way():
    from giftcode_finder.neo import _attach_tiers

    names = ["Celestial Novadrake", "Gummy Dragon Coffee", "Elfin Dragon Gronn", "Lilithia", "Rhinoel", "Nobody Here"]
    lists = {"pvp": {"Legendary": {"S": names}}}
    monsters = [{"name": n} for n in ("Novadrake", "G.D. Coffee", "E.D. Grønn", "Lilitha (7 star)", "Lilitha (6 star)", "Rhinoël", "Celestial")]
    links = {}
    images = _attach_tiers(monsters, lists, {"nobody here": "https://img/x.png"}, links)
    assert links["celestial novadrake"] == "Novadrake" and links["lilithia"] == "Lilitha (7 star)" and "nobody here" not in links
    assert all(m.get("tier") == {"pvp": "S"} for m in monsters[:6])
    assert "tier" not in monsters[6]  # a faction name alone is no monster
    assert images == {"nobody here": "https://img/x.png"}


def test_the_hp_boost_list_is_not_read_as_pvp_ranks():
    from giftcode_finder.neo import parse_tiers

    def post(n, html):
        return {"post_number": n, "username": "kd", "cooked": html}

    img = lambda name: f'<a class="lightbox" href="https://img/{name}.png" title="{name}"></a>'
    posts = [
        post(1, f"<h2>PvP tier list</h2><details><summary>Mythics</summary><h2>D</h2>{img('Jingwei')}</details>"),
        post(2, f"<h2>Mythic monster second forms</h2><details><summary>Tier 1</summary>{img('Jingwei')}</details>"),
        post(3, f"<h2>HP Boost tier list</h2><details><summary>Mythics</summary><h2>S</h2>{img('Jingwei')}</details>"),
    ]
    lists, _ = parse_tiers(posts)
    assert lists == {"pvp": {"Mythic": {"D": ["Jingwei"]}}}


def test_tier_list_quirks():
    from giftcode_finder.neo import _attach_tiers, judge

    lists = {
        "pvp": {
            "Mythic": {"S": ["Pandora"], "B": ["Pandora"]},  # twice: B, and S with a paid item
            "Legendary": {"A": ["Stormoth"]},
            "Super Epic": {"S-": ["Sharkrex (s - holy)"], "A": ["Sharkrex"], "C": ["Sharkrex (s - fire)"]},
        }
    }
    pandora, moth = {"name": "Pandora (7 Star)", "rarity": "Mythic"}, {"name": "Stormoth (7 star)", "rarity": "Mythic"}
    shark, holy = {"name": "Sharkrex", "rarity": "Super Epic"}, {"name": "Sharkrex (Holy)", "rarity": "Super Epic"}
    _attach_tiers([pandora, moth, shark, holy], lists, {})
    assert pandora["tier"] == {"pvp": "B"}
    assert shark["tier"] == {"pvp": "A", "pvp_secret": "C"} and holy["tier"] == {"pvp": "S-"}
    # The list ranks the moth among Legendaries: an A there is worth a look, not a Mythic's A.
    assert moth["tier_group"] == "Legendary" and judge([moth], "pvp")["verdict"] == "skip"


def test_one_monster_spelled_two_ways_and_faction_versions():
    from giftcode_finder.neo import _attach_tiers

    lists = {
        "pve": {"Legendary": {"A": ["Magmamund"], "S-": ["Celestial Utopion"]}},
        "pvp": {"Legendary": {"S-": ["Magmagund"], "A": ["Utopion (s)"], "B": ["Celestial Utopion"]}},
    }
    magma = {"name": "Magmagund", "rarity": "Legendary"}
    utopion = {"name": "Utopion", "rarity": "Legendary"}
    celestial = {"name": "Utopion (Shiny)", "rarity": "Legendary", "faction": ["Celestial"]}
    _attach_tiers([magma, utopion, celestial], lists, {})
    assert magma["tier"] == {"pvp": "S-", "pve": "A"}
    assert utopion["tier"] == {"pvp_secret": "A"}
    assert celestial["tier"] == {"pvp_secret": "A", "pve": "S-", "pvp": "B"}


def test_skill_needs_reads_partners_from_the_game_texts():
    from giftcode_finder.neo import skill_needs

    def rec(id_, name, line, **extra):
        return {"id": id_, "name": name, "lineKey": line, "factions": [], "shiny": False, "skinOf": None, "revivedOf": None, **extra}

    records = [
        rec("Gd1", "G.D. Lemon", "Gummy", factions=["Gummydragon"]),
        rec("Van1", "Vanillawhelp", "Vanilla"),
        rec("Rock1", "Rockoid", "Rockoid"),
        rec("Toad1", "Demontoad", "Toad"),
    ]
    texts = {
        "Gummy.1": [
            {"kind": "active", "name": "G.D. Potent Sleep", "text": "Sleeps 1 enemy. Usable only if 1+ allied Vanillawhelp is on the field."},
            {"kind": "active", "name": "Gummy Siege", "text": "Sacrifices the user. Usable only if the total number of Gummy Dragon and Vanillawhelp on your field is 3 or more."},
            {"kind": "passive", "name": "Summon Prototype 3.0", "text": "When this monster enters, it adds 1 Vanillawhelp next in line of your reinforcements."},
        ],
        "Rocky.0": [{"kind": "active", "name": "Stone Reinforcements", "text": "Summons 2 Rockoids to the end of the team. Usable only if at least 1 Earth monster is on the field."}],
        "Toad.1": [{"kind": "active", "name": "LINK 250 Megabomb", "text": "Deals 250 damage to all enemies."}],
    }
    needs = skill_needs(records, texts, {"Gummydragon": "Gummydragon"})
    assert ["line", "Vanilla", "required", "G.D. Potent Sleep"] in needs["Gummy.1"]
    assert ["faction", "Gummydragon", "required", "Gummy Siege"] in needs["Gummy.1"]
    assert ["makes", "Vanilla", "", "Summon Prototype 3.0"] in needs["Gummy.1"]  # it brings its own
    # Its own summons are no partner; the Earth monster it asks for is.
    assert needs["Rocky.0"] == [["element", "Earth", "required", "Stone Reinforcements"], ["makes", "Rockoid", "", "Stone Reinforcements"]]
    assert needs["Toad.1"] == [["element", "same", "required", "LINK 250 Megabomb"]]


def test_tier_list_combos():
    from giftcode_finder.neo import parse_combos

    html = "<details><summary>Combo explanation</summary><p>Demontoad - with Novadrake<br>Armadiator - with Botanic+Gryphking (good for auto-play)<br>Oberon - with exile/Ammityrant to remove after kills<br>Fluffydra &amp; Snowhulk - sacrifice to kill enemy</p></details>"
    assert parse_combos([{"username": "kd", "cooked": html}]) == [
        {"monster": "Demontoad", "with": ["Novadrake"], "note": ""},
        {"monster": "Armadiator", "with": ["Botanic", "Gryphking"], "note": "good for auto-play"},
        {"monster": "Oberon", "with": ["Ammityrant"], "note": ""},
    ]


def test_hand_typed_monsters_fill_in_until_the_game_data_has_them(tmp_path):
    from giftcode_finder.neo import add_manual, load_manual

    def rec(id_, name, line):
        return {"id": id_, "name": name, "lineKey": line, "factions": [], "shiny": False, "skinOf": None, "revivedOf": None}

    game = {"_records": [rec("Box1", "Boxjaw", "Boxjaw"), rec("Box2", "Boxchomp", "Boxchomp")], "_factions": {}}
    entry = {
        "name": "Cryoseraph",
        "spellings": ["Cyroseraph"],
        "no": 3114,
        "element": "Water",
        "rarity": "Legendary",
        "evo": ["Frostiel", "Glaciel", "Cryoseraph"],
        "stats": {"hp": [None, 4018]},
        "img": "neo-icons/cryoseraph.png",
        "skills": [
            {"kind": "active", "name": "Gift Exchange", "time": 42, "uses": 3, "text": "Sacrifices a token monster from your team to add 2 Boxjaws at random locations in the enemy team."},
            {"kind": "secret", "name": "LINK Abyssal Stealth", "time": 30, "text": "Applies permanent Stealth to the user for 300s."},
            {"kind": "passive", "name": "Frost Armor", "text": "If there is a friendly monster with Water element on the field except the user, this monster's defense is boosted by 100%."},
        ],
        "needs": [["element", "Water", "boost", "Frost Armor"]],
        "source": {"url": "https://www.neomonstersforum.com/t/66032/1", "date": "2026-12-18"},
    }
    path = tmp_path / "neo_manual.json"
    path.write_text(json.dumps({"note": "x", "monsters": [entry]}), encoding="utf-8")
    assert load_manual(path) == [entry]
    assert load_manual(tmp_path / "missing.json") == []

    # Not in the game's data yet: added, its bare MonsterDex row gives way.
    monsters = [{"name": "Cyroseraph", "no": 3114, "page": False, "skills": {}}, {"name": "Hotaru", "no": 3100, "arch": "H.0"}]
    archetypes = {}
    added = add_manual(monsters, [entry], archetypes, game, log=lambda *_: None)
    assert [m["name"] for m in monsters] == ["Hotaru", "Cryoseraph"]
    m = added[0]
    assert m["arch"] == "manual:Cryoseraph" and m["final"] and m["stage"] == 3 and m["line"] == m["arch"]
    assert m["skills"] == {"active": ["Gift Exchange"], "passive": ["Frost Armor"], "secret": "LINK Abyssal Stealth"}
    assert set(m["aliases"]) == {"Cyroseraph", "Frostiel", "Glaciel"}
    assert m["manual"]["source"]["url"].endswith("/66032/1") and m["img"] == "neo-icons/cryoseraph.png"
    assert archetypes["manual:Cryoseraph"][0] == {"kind": "active", "name": "Gift Exchange", "text": entry["skills"][0]["text"], "time": 42, "uses": 3}
    needs = game["synergy"]["manual:Cryoseraph"]
    assert ["makes", "Boxjaw", "", "Gift Exchange"] in needs  # read from the text
    assert ["element", "same", "required", "LINK Abyssal Stealth"] in needs
    assert ["element", "Water", "boost", "Frost Armor"] in needs  # typed in

    # Once the game's data has it (by any spelling, or by its number), the entry is left out.
    for have in ({"name": "Cyroseraph", "no": 3114, "arch": "Seraph.2"}, {"name": "Cryo Seraph", "no": 3114, "arch": "Seraph.2"}, {"name": "Cryoseraph", "no": 3114, "page": True}):
        monsters = [dict(have)]
        assert add_manual(monsters, [entry], {}, {}, log=lambda *_: None) == []
        assert monsters == [have]


def test_special_eggs_typed_in_until_warroom_lists_them():
    from giftcode_finder.neo import manual_eggs

    monsters = [
        {"name": "Selene (7 Star)", "rarity": "Mythic", "tier": {"pvp": "S"}, "line": "Moon", "final": True},
        {"name": "Noelith", "rarity": "Mythic", "line": "manual:Noelith", "final": True},
        {"name": "Doomhoof", "rarity": "Legendary", "tier": {"pvp": "S"}, "final": True},
    ]
    listed = [{"kind": "egg", "monsters": ["Selene (7 Star)", "Doomhoof"]}]  # WarRoom's
    eggs = [
        {"name": "Festival Egg Noelith", "monsters": ["Noelith", "Doomhoof"], "until": "2999-12-25 03:00", "note": "x"},
        {"monsters": ["Selene"], "until": "2999-12-25 03:00"},  # WarRoom has it
        {"monsters": ["Doomhoof"], "until": "2000-01-01 03:00"},  # over
    ]
    out = manual_eggs(eggs, monsters, listed)
    assert [(o["kind"], o["title"], o["monsters"], o["until"], o["note"], o["pvp"]["verdict"]) for o in out] == [
        ("egg", "Festival Egg Noelith", ["Noelith", "Doomhoof"], "2999-12-25T03:00:00Z", "x", "unranked")  # its Mythic is new
    ]


def test_monster_shop_entries_find_their_monster_and_verdict(tmp_path):
    from giftcode_finder.neo import shop_for_site

    monsters = [
        {"name": "Banedragon", "element": "Shadow", "rarity": "Legendary", "final": True, "line": "Bane", "tier": {"pvp": "S+"}},
        {"name": "Banedragon (Shiny)", "element": "Water", "rarity": "Legendary", "variant": "shiny", "line": "Bane", "tier": {"pvp": "S+"}},
        {"name": "Kamiwyrm", "element": "Water", "rarity": "Legendary", "final": True, "line": "Kami", "tier": {"pvp": "S"}},
        {"name": "Kamiwyrm/Shiny", "element": "Fire", "rarity": "Legendary", "variant": "shiny", "line": "Kami"},  # the list names only the monster
        {"name": "Abyssoldier Myst", "element": "Water", "rarity": "Super Epic", "final": True, "line": "Fish", "tier": {"pvp": "S+"}},
        {"name": "Lunartic", "element": "Storm", "rarity": "Legendary", "final": True, "line": "Moon", "tier": {"pvp": "C"}},
        {"name": "Melusine (6 Star)", "element": "Holy", "rarity": "Mythic", "line": "Mel", "tier": {"pvp": "S+"}},
        {"name": "Melusine (7 Star)", "element": "Holy", "rarity": "Mythic", "final": True, "line": "Mel", "tier": {"pvp": "S+"}},
        {"name": "Dreamoth (7 star)", "element": "Water", "rarity": "Mythic", "tier_group": "Legendary", "final": True, "line": "Moth", "tier": {"pvp": "F"}},
        {"name": "Dreamoth", "element": "Water", "rarity": "Legendary", "final": True, "line": "Moth", "tier": {"pvp": "F"}},
        {"name": "Diamondoid", "element": "Earth", "rarity": "Common", "final": True, "line": "Diamonoid"},
        {"name": "Grailing", "element": "Holy", "rarity": "Legendary", "line": "Grail"},
    ]
    shop = {"captured_at": "2026-12-24", "sections": [
        {"key": "limited", "title": "Limited Mythic", "items": [{"name": "Melusine", "element": "Holy", "price": 3, "ticket": "7★"}]},
        {"key": "legendary", "title": "Legendary", "items": [
            {"name": "Banedragon", "element": "Water", "price": 6, "ticket": "6★", "shop_only": True, "discount": "50%"},
            {"name": "Banedragon", "element": "Shadow", "price": 3, "ticket": "6★"},
            {"name": "Kamiwyrm", "element": "Fire", "price": 6, "ticket": "6★"},
            {"name": "C.S. Lunartic", "element": "Storm", "price": 3, "ticket": "6★"},
            {"name": "Dreamoth", "element": "Water", "price": 3, "ticket": "6★"},
        ]},
        {"key": "lower", "title": "Super Epic & Below", "items": [
            {"name": "A.S. Myst", "element": "Water", "price": 10, "ticket": "6★"},
            {"name": "Diamonoid", "element": "Earth", "price": 10, "ticket": "6★"},
            {"name": "Nobody", "element": "Fire", "price": 1, "ticket": "6★"},
        ]},
        {"key": "other", "title": "Other", "items": [{"name": "Grailing", "element": "Holy", "price": 10, "ticket": "6★"}], "extra": ["Ore of Vitality"]},
    ]}
    path = tmp_path / "neo_shop.json"
    path.write_text(json.dumps(shop), encoding="utf-8")
    out = shop_for_site(monsters, path)
    rows = {(s["key"], r["label"], r.get("element")): r for s in out["sections"] for r in s["items"]}
    # The Mythic's final form; a shop Mythic counts as awakened.
    assert rows["limited", "Melusine", "Holy"]["name"] == "Melusine (7 Star)" and rows["limited", "Melusine", "Holy"]["pvp"] == "buy"
    # Another element than the monster's own is its Shiny copy; the shop's own is the monster.
    assert (rows["legendary", "Banedragon", "Water"]["name"], rows["legendary", "Banedragon", "Water"]["shiny"]) == ("Banedragon (Shiny)", True)
    assert rows["legendary", "Banedragon", "Shadow"]["name"] == "Banedragon" and "shiny" not in rows["legendary", "Banedragon", "Shadow"]
    assert rows["legendary", "Banedragon", "Water"]["pvp"] == "buy" and rows["legendary", "Banedragon", "Water"]["discount"] == "50%"
    # A Shiny copy the list does not name is ranked as the monster.
    assert rows["legendary", "Kamiwyrm", "Fire"]["tier"] == {"pvp": "S"} and rows["legendary", "Kamiwyrm", "Fire"]["pvp"] == "consider"
    # The shop's short names: whole, or without the prefix; the whole name first ("Dreamoth", not its 7-star form).
    assert rows["legendary", "C.S. Lunartic", "Storm"]["name"] == "Lunartic" and rows["legendary", "C.S. Lunartic", "Storm"]["pvp"] == "skip"
    assert rows["legendary", "Dreamoth", "Water"]["name"] == "Dreamoth"
    assert rows["lower", "A.S. Myst", "Water"]["name"] == "Abyssoldier Myst" and rows["lower", "A.S. Myst", "Water"]["pvp"] == "buy"
    assert rows["lower", "Diamonoid", "Earth"]["name"] == "Diamondoid" and rows["lower", "Diamonoid", "Earth"]["pvp"] == "unranked"  # by its line
    assert "name" not in rows["lower", "Nobody", "Fire"] and "pvp" not in rows["lower", "Nobody", "Fire"]
    # Materials get no verdict; the section keeps its extra lines.
    assert "pvp" not in rows["other", "Grailing", "Holy"] and out["sections"][-1]["extra"] == ["Ore of Vitality"]
    assert out["captured_at"] == "2026-12-24"
    assert shop_for_site(monsters, tmp_path / "missing.json") is None
