import json

from giftcode_finder.neo_manual import _close, check, topic_monster


def test_topic_titles_name_the_monster():
    assert topic_monster("Noelith (Poll and Discussion)") == "Noelith"
    assert topic_monster("Cyroseraph poll and discussion🥶") == "Cyroseraph"
    assert topic_monster("Adamithia: Poll and Discussion") == "Adamithia"
    assert topic_monster("Rockoji, a new rockoid/moji (Poll and Discussion)") == "Rockoji"
    assert topic_monster("New G.D. Soda (poll and discussion)") == "G.D. Soda"
    assert topic_monster("Gd strawberry (another step towards gf like trend) . Poll and discussion") == "Gd strawberry"


def test_names_a_typo_apart_are_one_monster():
    assert _close("Cyroseraph", "Cryoseraph")
    assert _close("Gd strawberry", "G.D. Strawberry")
    assert not _close("Noelith", "Drearlith")


def test_check_says_what_to_type_in_and_what_to_delete(tmp_path):
    manual = tmp_path / "neo_manual.json"
    manual.write_text(json.dumps({"monsters": [{"name": "Noelith", "no": 3111}, {"name": "Cryoseraph", "spellings": ["Cyroseraph"], "no": 3114}]}), encoding="utf-8")
    data = tmp_path / "neo.json"
    data.write_text(json.dumps({"monsters": [{"name": "Cryoseraph", "tier": {"pvp": "A"}}]}), encoding="utf-8")
    topics = {"topics": [
        {"id": 3, "title": "Newmon (Poll and Discussion)", "created_at": "2099-01-03T00:00:00Z"},
        {"id": 2, "title": "Cyroseraph poll and discussion", "created_at": "2099-01-02T00:00:00Z"},
        {"id": 1, "title": "Old (Poll and Discussion)", "created_at": "2001-01-01T00:00:00Z"},
    ]}

    def get(url):
        if "monsters.json" in url:  # WarRoom has Noelith now, under its number
            return json.dumps([{"name": "Noelith", "index": 3111}, {"name": "Hotaru", "index": 3105}])
        return json.dumps(topics)

    report = check(get, manual, data, days=30, log=lambda *_: None)
    assert report["entries"] == [
        {"name": "Noelith", "status": "xoá được: WarRoom đã có", "tier": "tier list chưa xếp"},
        {"name": "Cryoseraph", "status": "vẫn cần", "tier": "tier list đã xếp"},
    ]
    assert [(t["name"], t["status"]) for t in report["topics"]] == [("Newmon", "CHƯA CÓ: cần nhập tay"), ("Cyroseraph", "đã nhập tay")]
