import base64
import json

import pytest

from giftcode_finder import neo_teams


def test_warroom_links_and_modes():
    payload = {"v": 1, "n": "x", "s": [["Airangel04", 0], 0, ["Cowgirl04", 1]]}
    link = "https://neo-monsters-warroom.pages.dev/#squad=" + base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    assert neo_teams.decode_squad(link) == ["Airangel04", "Cowgirl04"]
    assert neo_teams.decode_squad("https://example.com/") == []
    post = {"cooked": f'<p>my team <a href="{link}">squad</a></p>'}
    assert neo_teams.post_squads(post) == [["Airangel04", "Cowgirl04"]]
    assert neo_teams.guess_mode("Used this in ranked", 3682) == "pvp"
    assert neo_teams.guess_mode("Best team for auto bond quest battles", 3682) == "pve"
    assert neo_teams.guess_mode("look at this", 42883) == "pvp"
    assert neo_teams.guess_mode("look at this", 3682) == ""


def test_post_images_are_full_size_links():
    cooked = '<a class="lightbox" href="/uploads/short-url/abc.jpeg?dl=1"><img src="x"></a><img class="emoji" src="e.png">'
    assert neo_teams.post_images({"cooked": cooked}) == ["https://www.neomonstersforum.com/uploads/short-url/abc.jpeg?dl=1"]


def _team_screen(colours):
    """A fake team screen: two rows of eight square portraits, a row of gold stars over each one's bottom edge."""
    Image = pytest.importorskip("PIL.Image")
    pytest.importorskip("numpy")
    from PIL import ImageDraw

    img = Image.new("RGB", (1100, 420), (20, 30, 60))
    draw = ImageDraw.Draw(img)
    for row, top in enumerate((40, 200)):
        for col in range(8):
            x = 60 + col * 117
            draw.rectangle((x, top, x + 89, top + 89), fill=colours[row * 8 + col])
            for star in range(5):
                sx = x + 8 + star * 15
                draw.rectangle((sx, top + 84, sx + 9, top + 94), fill=(250, 210, 40))
    return img


def test_the_grid_of_a_team_screen():
    img = _team_screen([(40 + i * 12, 200 - i * 8, 90 + (i * 37) % 150) for i in range(16)])
    boxes = neo_teams.find_grid(img)
    assert len(boxes) == 16
    first = boxes[0]
    assert abs(first[0] - 60) <= 4 and abs(first[1] - 40) <= 6 and abs((first[2] - first[0]) - 90) <= 4
    assert abs(boxes[8][1] - 200) <= 6
    # A picture without star rows (a battle, a menu) has no grid.
    from PIL import Image

    assert neo_teams.find_grid(Image.new("RGB", (800, 400), (120, 120, 120))) == []


def test_keep_a_checked_squad_and_show_it(tmp_path):
    cache = tmp_path / "cache"
    cache.mkdir()
    scan = [
        {
            "id": "3682-5762-0",
            "url": "https://www.neomonstersforum.com/t/3682/5762",
            "topic": "Team building help",
            "author": "NML_SMIL",
            "date": "2026-12-15",
            "mode": "pvp",
            "text": "Pvp teams i used",
            "from": "screenshot",
            "slots": [{"gid": f"G{i}", "sim": 0.9, "alts": []} for i in range(15)] + [{"gid": "X", "sim": 0.4, "alts": [], "empty": True}],
        }
    ]
    (cache / "scan.json").write_text(json.dumps(scan))
    path = tmp_path / "neo_teams.json"
    team = neo_teams.add("3682-5762-0", {2: "Fixed", 3: "-"}, None, None, path=path, cache=cache)
    # The empty slot and the dropped one are left out, the fixed one replaced.
    assert team["monsters"][:3] == ["G0", "Fixed", "G3"] and len(team["monsters"]) == 14 and team["mode"] == "pvp"
    monsters = [{"name": f"Mon {i}", "gid": f"G{i}"} for i in range(15)] + [{"name": "Fixed one", "gid": "Fixed"}]
    shown = neo_teams.for_site(monsters, path)
    assert shown[0]["monsters"][:2] == ["Mon 0", "Fixed one"] and shown[0]["author"] == "NML_SMIL"
