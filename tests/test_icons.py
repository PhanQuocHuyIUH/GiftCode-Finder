import io
import json

from PIL import Image

from giftcode_finder.icons import is_icon, localize


def png(size=(300, 200)):
    out = io.BytesIO()
    Image.new("RGB", size, (30, 120, 220)).save(out, "PNG")
    return out.getvalue()


def test_pictures_are_served_by_the_site(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    good = "https://raw.communitydragon.org/latest/game/assets/a.png"
    wiki = "https://static.wikia.nocookie.net/neo/images/a/ab/X_Thumb.png/revision/latest/scale-to-width-down/96?cb=1"
    broken = "https://raw.communitydragon.org/latest/game/assets/missing.png"
    other = "https://teamfighttactics.leagueoflegends.com/vi-vn/news/patch-19-1/"  # a link, not a picture
    (site / "tft.json").write_text(json.dumps({"icons": {"Ahri": good, "X": broken}, "url": other}), encoding="utf-8")
    (site / "neo.json").write_text(json.dumps({"monsters": [{"img": wiki}, {"img": good}]}), encoding="utf-8")
    asked = []

    def get(url):
        asked.append(url)
        if url == broken:
            raise OSError("404")
        return png()

    counts = localize(site, tmp_path / "cache", get=get, workers=2, log=lambda *_: None)
    assert counts == {"icons": 3, "local": 2, "failed": 1}
    tft = json.loads((site / "tft.json").read_text(encoding="utf-8"))
    assert tft["icons"]["Ahri"].startswith("icons/") and tft["icons"]["X"] == broken and tft["url"] == other
    neo = json.loads((site / "neo.json").read_text(encoding="utf-8"))
    assert neo["monsters"][1]["img"] == tft["icons"]["Ahri"]  # one file for one picture
    with Image.open(site / tft["icons"]["Ahri"]) as image:
        assert image.format == "WEBP" and max(image.size) == 96
    # The next run takes them from the cache.
    asked.clear()
    localize(site, tmp_path / "cache", get=get, workers=2, log=lambda *_: None)
    assert asked == [broken]


def test_only_pictures_on_known_hosts():
    assert is_icon("https://raw.communitydragon.org/latest/x.png")
    assert not is_icon("https://example.com/x.png")
    assert not is_icon("https://raw.communitydragon.org/latest/cdragon/tft/vi_vn.json")


def test_pictures_in_the_page_itself_too(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    url = "https://raw.communitydragon.org/latest/game/assets/b.png"
    (site / "index.html").write_text(f'<script id="gcf-data" type="application/json">{{"movers": [{{"icon": "{url}"}}]}}</script>', encoding="utf-8")
    counts = localize(site, tmp_path / "cache", get=lambda u: png(), workers=1, log=lambda *_: None)
    assert counts["local"] == 1
    assert url not in (site / "index.html").read_text(encoding="utf-8") and "icons/" in (site / "index.html").read_text(encoding="utf-8")
