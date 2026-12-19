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


def test_watch_notes_when_warroom_catches_up_and_lag_measures_it(tmp_path):
    from datetime import datetime, timezone

    from giftcode_finder.neo_manual import lag, watch

    config = tmp_path / "neo.yaml"
    config.write_text(
        "neo:\n  eggs:\n    - name: Festival Egg Noelith\n      start: 2099-12-18 03:00\n      until: 2099-12-28 03:00\n      monsters: [Noelith, Cryoseraph]\n",
        encoding="utf-8",
    )
    manual = tmp_path / "neo_manual.json"
    manual.write_text(json.dumps({"monsters": [{"name": "Cryoseraph", "spellings": ["Cyroseraph"], "no": 3114}]}), encoding="utf-8")
    seen = tmp_path / "neo_seen.json"
    topics = {"topics": [
        {"id": 1, "title": "Noelith (Poll and Discussion)", "created_at": "2099-12-18T03:13:00Z"},
        {"id": 2, "title": "Cyroseraph poll and discussion", "created_at": "2099-12-18T06:39:00Z"},
        {"id": 3, "title": "Hotaru (Poll and Discussion)", "created_at": "2099-12-10T03:13:00Z"},
    ]}
    game = {"records": [{"name": "Hotaru", "index": 3105, "lineKey": "Fly", "stars": 7}, {"name": "Glimwyrm", "index": 1, "lineKey": "Deep", "stars": 5}, {"name": "Thalazaar", "index": 2, "lineKey": "Deep", "stars": 7}],
            "featured": [{"mythic": "Deep", "end": "2099-12-21T03:00:00Z"}]}

    def get(url):
        if "monsters.json" in url:
            return json.dumps(game["records"])
        if "featured.json" in url:
            return json.dumps({"eggs": game["featured"]})
        return json.dumps(topics)

    def at(day, hour):
        return datetime(2099, 12, day, hour, tzinfo=timezone.utc)

    quiet = lambda *_: None
    assert watch(get, seen, config, manual, now=at(18, 10), log=quiet)
    data = json.loads(seen.read_text(encoding="utf-8"))
    # Out with the banner at 03:00, before its forum topic; Hotaru was in WarRoom already.
    assert data["monsters"] == {
        "Noelith": {"released": "2099-12-18T03:00:00Z", "topic": "https://www.neomonstersforum.com/t/1/1", "warroom": None, "missing_at": "2099-12-18T10:00:00Z"},
        "Cyroseraph": {"released": "2099-12-18T03:00:00Z", "topic": "https://www.neomonstersforum.com/t/2/1", "warroom": None, "missing_at": "2099-12-18T10:00:00Z"},
    }
    assert data["eggs"] == {"Noelith": {"start": "2099-12-18T03:00:00Z", "end": "2099-12-28T03:00:00Z", "warroom": None, "missing_at": "2099-12-18T10:00:00Z"}}
    assert data["listed"] == {"Thalazaar": "2099-12-21T03:00:00Z"}  # the line by its final form
    watch(get, seen, config, manual, now=at(18, 11), log=quiet)  # still missing: the last look without it moves on

    # WarRoom adds both monsters (Cryoseraph under the game's number) and the banner; Thalazaar's ends.
    game["records"] += [{"name": "Noelith", "index": 3111, "lineKey": "Xmas", "stars": 7}, {"name": "Cryo Seraph", "index": 3114, "lineKey": "Seraph", "stars": 6}]
    game["featured"] = [{"mythic": "Xmas", "end": "2099-12-28T03:00:00Z"}]
    assert watch(get, seen, config, manual, now=at(19, 1), log=quiet)
    data = json.loads(seen.read_text(encoding="utf-8"))
    assert data["monsters"]["Noelith"]["warroom"] == data["monsters"]["Cyroseraph"]["warroom"] == data["eggs"]["Noelith"]["warroom"] == "2099-12-19T01:00:00Z"
    assert data["ended"] == ["2099-12-21T03:00:00Z"]

    # A banner WarRoom newly lists, its start unknown: guessed as when the last one ended.
    game["featured"] += [{"mythic": "Fly", "end": "2099-12-30T03:00:00Z"}]
    watch(get, seen, config, manual, now=at(22, 5), log=quiet)
    assert json.loads(seen.read_text(encoding="utf-8"))["eggs"]["Hotaru"] == {"start": None, "start_guess": "2099-12-21T03:00:00Z", "end": "2099-12-30T03:00:00Z", "warroom": "2099-12-22T05:00:00Z"}

    rows = {(r["kind"], r["name"]): r for r in lag(seen, now=at(23, 0), log=quiet)}
    # Added between the look at 11:00 (8 h after the start) and the one at 01:00 next day (22 h): within a day.
    assert (rows["monster", "Noelith"]["after"], rows["monster", "Noelith"]["hours"], rows["monster", "Noelith"]["ok"]) == (8.0, 22.0, True)
    # Seen at the first look that had it, with no look before: 26 h at most, so not surely late.
    assert (rows["banner", "Hotaru"]["after"], rows["banner", "Hotaru"]["hours"], rows["banner", "Hotaru"]["ok"], rows["banner", "Hotaru"]["guess"]) == (None, 26.0, None, True)
    assert rows["banner", "Noelith"]["limit"] == 24.0  # a 10-day banner: a day is the stricter limit
