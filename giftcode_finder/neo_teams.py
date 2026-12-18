"""Neo Monsters squads that players really use, from the ZigZaGame forum.

The forum shows squads as screenshots of the game's team screen (two rows of
eight portraits, no names) and now and then as WarRoom Squad Builder links.
This tool, run by hand (see the neo-teams skill), turns them into names:

    python -m giftcode_finder.neo_teams scan [--since 2026-01-01]
        reads the posts, finds team screens and WarRoom links, names each
        portrait by the game icon it looks most like, and writes
        .cache/neo-teams/scan.json plus one sheet per squad
        (.cache/neo-teams/sheets/*.jpg: each portrait beside the icons it
        matched) to check by eye;
    python -m giftcode_finder.neo_teams add <id> [--fix 3=GameId ...] [--mode pvp|pve] [--note text]
        keeps a checked squad in data/neo_teams.json (the site reads it);
    python -m giftcode_finder.neo_teams list
        shows the kept squads.

A portrait is matched against every icon of WarRoom's data (the game's own
pictures): the screenshot's star row under each portrait finds the grid, and
the colours of the portrait, its element badge left out, find the icon.
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import time
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote, urljoin

FORUM = "https://www.neomonstersforum.com"
WARROOM = "https://neo-monsters-warroom.pages.dev"
TOPICS = {3682: "Team building help", 42883: "PvP stories", 34552: "PvE stories"}
DATA = Path("data/neo_teams.json")
CACHE = Path(".cache/neo-teams")
USER_AGENT = "GiftCodeFinder-bot/1.0"
SURE = 0.8  # a portrait matched at least this well needs no second look
EMPTY = 0.55  # below this a slot holds no portrait (an empty slot)
VEC = 28  # icons are compared at 28x28


# --- Forum posts -------------------------------------------------------------------


def _get(url: str, binary: bool = False, tries: int = 3):
    import requests

    for attempt in range(tries):
        try:
            r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=40)
            r.raise_for_status()
            return r.content if binary else r.json()
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(2 + attempt * 3)


def fetch_posts(topic: int, since: str, get=_get) -> list[dict]:
    """The topic's posts from `since` (YYYY-MM-DD) on, newest pages first."""
    stream = get(f"{FORUM}/t/{topic}.json")["post_stream"]["stream"]
    posts: list[dict] = []
    end = len(stream)
    while end > 0:
        ids = stream[max(0, end - 20) : end]
        query = "&".join(f"post_ids[]={i}" for i in ids)
        got = get(f"{FORUM}/t/{topic}/posts.json?{query}")["post_stream"]["posts"]
        posts = got + posts
        end -= 20
        if got and min(p["created_at"] for p in got) < since:
            break
        time.sleep(0.3)
    return [p for p in posts if p["created_at"] >= since]


SEARCHES = ('"my team"', '"my pvp team"', '"team i use"', '"team i used"', '"used this team"', '"this is my team"', '"current team"', '"ranked team"')


def search_posts(queries, since: str, until: str = "9999", get=_get, skip=()) -> dict[int, tuple[str, list[dict]]]:
    """Posts the forum's search finds for `queries` (phrases like "my team"), by
    topic: {topic: (title, [posts])}. Topics in `skip` (scanned whole) left out."""
    from urllib.parse import quote

    wanted: dict[int, set] = {}
    titles: dict[int, str] = {}
    for q in queries:
        for page in range(1, 6):
            got = get(f"{FORUM}/search.json?q={quote(f'{q} after:{since}')}&page={page}")
            for t in got.get("topics") or []:
                titles[t["id"]] = t.get("title", "")
            hits = got.get("posts") or []
            for h in hits:
                if h["topic_id"] not in skip and h["created_at"] < until:
                    wanted.setdefault(h["topic_id"], set()).add(h["id"])
            time.sleep(1.2)  # the search allows a few requests a minute
            if len(hits) < 50:
                break
    out = {}
    for topic, ids in wanted.items():
        ids = sorted(ids)
        posts = []
        for i in range(0, len(ids), 20):
            query = "&".join(f"post_ids[]={x}" for x in ids[i : i + 20])
            posts += get(f"{FORUM}/t/{topic}/posts.json?{query}")["post_stream"]["posts"]
        out[topic] = (titles.get(topic, f"Chủ đề {topic}"), posts)
    return out


def post_text(post: dict) -> str:
    from html import unescape

    text = unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", post.get("cooked") or "")))
    # Picture captions ("IMG_9452 2532×1170 881 KB") are no words of the post.
    return re.sub(r"\S+ \d+\s*[×x]\s*\d+ [\d.]+ [KM]B", " ", text).strip()


def post_images(post: dict) -> list[str]:
    """The full-size pictures of a post (its lightbox links), emoji and avatars left out."""
    urls = re.findall(r'<a[^>]+class="lightbox"[^>]+href="([^"]+)"', post.get("cooked") or "")
    return [urljoin(FORUM, u) for u in dict.fromkeys(urls)]


def decode_squad(link: str) -> list[str]:
    """A WarRoom share link -> the game IDs of its squad, in slot order."""
    raw = unquote(link.split("#squad=", 1)[1]) if "#squad=" in link else ""
    try:
        payload = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
    except Exception:
        return []
    return [s[0] for s in payload.get("s") or [] if isinstance(s, list) and s and isinstance(s[0], str)]


def post_squads(post: dict) -> list[list[str]]:
    links = re.findall(r'href="([^"]*#squad=[^"]+)"', post.get("cooked") or "")
    return [ids for ids in (decode_squad(l) for l in dict.fromkeys(links)) if ids]


def guess_mode(text: str, topic: int) -> str:
    if topic == 34552:
        return "pve"
    """"pvp", "pve" or "" from what the post says."""
    t = text.lower()
    pve = re.search(r"\bpve\b|bond quest|dungeon|time attack|story|event|farm|auto", t)
    pvp = re.search(r"\bpvp\b|ranked|arena|season|ladder|opponent", t)
    if pvp and not pve:
        return "pvp"
    if pve and not pvp:
        return "pve"
    return "pvp" if topic == 42883 else ""


# --- Portraits -> monsters -------------------------------------------------------------


def _vector(img):
    """A portrait as a unit vector of colours; the top-left quarter (element badge) left out."""
    import numpy as np
    from PIL import Image, ImageFilter

    img = img.convert("RGB").resize((56, 56), Image.BILINEAR)
    img = img.crop((14, 14, 56, 56)).filter(ImageFilter.GaussianBlur(0.8)).resize((VEC, VEC), Image.BILINEAR)
    v = np.asarray(img, dtype=np.float32).reshape(-1)
    v = v - v.mean()
    return v / (float(np.linalg.norm(v)) + 1e-6)


class IconIndex:
    """Every game icon of WarRoom, as vectors (kept in the cache between runs)."""

    def __init__(self, records: dict, cache: Path = CACHE, get=_get, log=print):
        import numpy as np
        from PIL import Image

        self.records = records
        cache.mkdir(parents=True, exist_ok=True)
        icons = cache / "icons"
        icons.mkdir(exist_ok=True)
        stored = cache / "icons.npz"
        ids = sorted(records)
        if stored.exists():
            z = np.load(stored, allow_pickle=True)
            if list(z["ids"]) == ids:
                self.ids, self.m = ids, z["m"]
                return
        rows, kept, missing = [], [], 0
        for gid in ids:
            path = icons / f"{gid}.png"
            if not path.exists():
                try:
                    path.write_bytes(get(f"{WARROOM}/assets/icons/game/{gid}.png", binary=True))
                except Exception:
                    missing += 1
                    continue
            try:
                im = Image.open(path).convert("RGBA")
            except Exception:
                missing += 1
                continue
            back = Image.new("RGBA", im.size, (20, 20, 30, 255))
            back.alpha_composite(im)
            rows.append(_vector(back))
            kept.append(gid)
        self.ids, self.m = kept, np.stack(rows)
        np.savez(stored, ids=np.array(kept, dtype=object), m=self.m)
        if missing:
            log(f"  {missing} icon không tải được")

    def match(self, crop, k: int = 3) -> list[tuple[str, float]]:
        import numpy as np

        sims = self.m @ _vector(crop)
        top = np.argsort(-sims)[:k]
        return [(self.ids[i], round(float(sims[i]), 3)) for i in top]


def find_grid(img) -> list[tuple[int, int, int, int]]:
    """The portraits of a team screen: two rows of up to eight, each with its row of
    stars (gold, or blue for an awakened mythic) over its bottom edge. [] when the
    picture has no such grid."""
    import numpy as np

    a = np.asarray(img.convert("RGB")).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    star = ((r > 200) & (g > 150) & (b < 100) & (r - b > 120)) | ((b > 200) & (g > 160) & (r < 140))
    h, w = star.shape
    # A row of pixels crossing a row of stars cuts many small separate spots
    # across the screen; a portrait with some yellow in it does not.
    starts = (star[:, 1:] & ~star[:, :-1]).sum(axis=1)
    dense = starts >= 16
    rows = []  # (top of the star row, bottom, x centres of the star groups, spacing)
    y = 0
    while y < h:
        if not dense[y]:
            y += 1
            continue
        y0 = y
        while y < h and (dense[y] or (y + 1 < h and dense[y + 1])):
            y += 1
        xs = np.flatnonzero(star[y0:y].any(axis=0))
        groups, start, prev = [], None, None
        for x in xs:
            if start is None:
                start = prev = x
            elif x - prev > max(12, w * 0.012):
                groups.append((start, prev))
                start = x
            prev = x
        if start is not None:
            groups.append((start, prev))
        groups = [gr for gr in groups if gr[1] - gr[0] > w * 0.02]
        if 5 <= len(groups) <= 9:
            centres = [(gr[0] + gr[1]) / 2 for gr in groups]
            rows.append((y0, y, centres, float(np.median(np.diff(centres)))))
    # The squad: two rows of the same spacing, one under the other; the box list
    # at the bottom of the screen (nine to a row) is left out.
    pair = None
    for i in range(len(rows) - 1):
        (t1, _, c1, s1), (t2, _, c2, s2) = rows[i], rows[i + 1]
        if len(c1) <= 8 and len(c2) <= 8 and abs(s1 - s2) <= 0.08 * s1 and 0.8 * s1 < t2 - t1 < 1.5 * s1:
            pair = (rows[i], rows[i + 1])
            break
    if not pair:
        return []
    spacing = (pair[0][3] + pair[1][3]) / 2
    size = int(round(spacing * 0.77))
    first = min(min(pair[0][2]), min(pair[1][2]))
    boxes = []
    for top, bottom, centres, _ in pair:
        middle = (top + bottom) / 2  # the stars sit across the portrait's bottom edge
        # Every column: a portrait whose stars were missed (white, faint) still counts.
        for col in range(8):
            cx = first + col * spacing
            y1 = int(middle - size * 0.02)
            boxes.append((int(cx - size / 2), y1 - size, int(cx + size / 2), y1))
    return boxes


def read_screenshot(img, index: IconIndex) -> list[dict]:
    """Each portrait of a team screen with the icons it matched, best first."""
    out = []
    for box in find_grid(img):
        if box[0] < 0 or box[1] < 0 or box[2] > img.width or box[3] > img.height:
            continue
        matches = index.match(img.crop(box))
        out.append({"box": box, "gid": matches[0][0], "sim": matches[0][1], "alts": matches[1:], "empty": matches[0][1] < EMPTY})
    return out


def sheet(img, slots: list[dict], index: IconIndex, cache: Path):
    """For checking by eye: each portrait, then the icons it matched, with their similarity."""
    from PIL import Image, ImageDraw

    rows = max(1, len(slots))
    out = Image.new("RGB", (4 * 64 + 230, rows * 64), "white")
    draw = ImageDraw.Draw(out)
    for n, s in enumerate(slots):
        y = n * 64
        out.paste(img.crop(tuple(s["box"])).resize((60, 60)), (2, y + 2))
        for k, (gid, sim) in enumerate([(s["gid"], s["sim"]), *s["alts"]]):
            path = cache / "icons" / f"{gid}.png"
            if path.exists():
                icon = Image.open(path).convert("RGBA").resize((60, 60))
                out.paste(icon, (66 + k * 64, y + 2), icon)
        name = index.records.get(s["gid"], {}).get("name", s["gid"])
        mark = "  <- empty?" if s.get("empty") else "" if s["sim"] >= SURE else "  <- check"  # the default font has no Vietnamese
        draw.text((4 * 64 + 6, y + 10), f"{n + 1}. {name} ({s['sim']:.2f}){mark}", fill="black" if s["sim"] >= SURE else "red")
        draw.text((4 * 64 + 6, y + 30), ", ".join(f"{index.records.get(g, {}).get('name', g)} {v:.2f}" for g, v in s["alts"]), fill="gray")
    return out


# --- Scan, keep, list -------------------------------------------------------------------


def scan(since: str, topics=TOPICS, cache: Path = CACHE, get=_get, log=print, until: str = "9999", search=None) -> list[dict]:
    """Squads in the posts from `since` up to `until` (YYYY-MM-DD, not included):
    every post of `topics`, or with `search` (phrases) the posts the forum's
    search finds anywhere but in those topics."""
    from PIL import Image

    records = get(f"{WARROOM}/data/game/monsters.json")
    index = IconIndex(records, cache, get, log)
    (cache / "sheets").mkdir(parents=True, exist_ok=True)
    found = []
    if search:
        sources = search_posts(search, since, until, get, skip=set(TOPICS))
        log(f"Tìm kiếm: {sum(len(p) for _, p in sources.values())} bài ở {len(sources)} chủ đề")
    else:
        sources = {}
        for topic, title in topics.items():
            posts = [p for p in fetch_posts(topic, since, get) if p["created_at"] < until]
            log(f"{title}: {len(posts)} bài từ {since}{'' if until == '9999' else f' đến trước {until}'}")
            sources[topic] = (title, posts)
    for topic, (title, posts) in sources.items():
        for post in posts:
            text = post_text(post)
            meta = {
                "url": f"{FORUM}/t/{topic}/{post['post_number']}",
                "topic": title,
                "author": post.get("username"),
                "trust": post.get("trust_level"),
                "likes": next((a.get("count", 0) for a in post.get("actions_summary") or [] if a.get("id") == 2), 0),
                "date": post["created_at"][:10],
                "text": text[:400],
                "mode": guess_mode(text, topic),
            }
            for n, ids in enumerate(post_squads(post)):
                found.append({**meta, "id": f"{topic}-{post['post_number']}-w{n}", "from": "warroom", "slots": [{"gid": i, "sim": 1.0, "alts": []} for i in ids if i in records]})
            for n, url in enumerate(post_images(post)):
                try:
                    img = Image.open(BytesIO(get(url, binary=True))).convert("RGB")
                except Exception as exc:
                    log(f"  bỏ ảnh {url}: {exc}")
                    continue
                slots = read_screenshot(img, index)
                if sum(1 for s in slots if not s["empty"]) < 10:  # not a team screen
                    continue
                key = f"{topic}-{post['post_number']}-{n}"
                sheet(img, slots, index, cache).save(cache / "sheets" / f"{key}.jpg", quality=88)
                found.append({**meta, "id": key, "from": "screenshot", "image": url, "slots": [{k: v for k, v in s.items() if k != "box"} for s in slots]})
                time.sleep(0.2)
    for item in found:
        item["unsure"] = [i + 1 for i, s in enumerate(item["slots"]) if SURE > s["sim"] >= EMPTY]
        item["empty"] = [i + 1 for i, s in enumerate(item["slots"]) if s.get("empty")]
        item["names"] = [records.get(s["gid"], {}).get("name", s["gid"]) for s in item["slots"]]
    (cache / "scan.json").write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"{len(found)} đội tìm thấy ({sum(1 for f in found if not f['unsure'])} đội chắc chắn mọi ô); xem {cache / 'sheets'}")
    return found


def load(path: Path = DATA) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"teams": []}


def add(scan_id: str, fixes: dict[int, str], mode: str | None, note: str | None, path: Path = DATA, cache: Path = CACHE, scan_file: Path | None = None) -> dict:
    """Keep a checked squad: its slots after fixes (slot number -> game ID; "-" drops it)."""
    scan_file = Path(scan_file) if scan_file else cache / "scan.json"
    found = {f["id"]: f for f in json.loads(scan_file.read_text(encoding="utf-8"))}
    if scan_id not in found:
        raise SystemExit(f"Không có {scan_id} trong {scan_file}")
    item = found[scan_id]
    gids = [("-" if s.get("empty") else s["gid"]) for s in item["slots"]]
    for slot, gid in fixes.items():
        if not 1 <= slot <= len(gids):
            raise SystemExit(f"Không có ô {slot}")
        gids[slot - 1] = gid
    team = {
        "id": scan_id,
        "url": item["url"],
        "topic": item["topic"],
        "author": item["author"],
        "date": item["date"],
        "mode": mode if mode is not None else item["mode"],
        "note": note if note is not None else item["text"][:160],
        "from": item["from"],
        "monsters": [g for g in gids if g and g != "-"],
    }
    data = load(path)
    data["teams"] = [t for t in data.get("teams", []) if t["id"] != scan_id] + [team]
    data["teams"].sort(key=lambda t: t["date"], reverse=True)
    data["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return team


def for_site(monsters: list[dict], path: Path = DATA) -> list[dict]:
    """The kept squads with each game ID as the site's monster name (neo.json "teams")."""
    by_gid = {m["gid"]: m["name"] for m in monsters if m.get("gid")}
    out = []
    for team in load(path).get("teams", []):
        names = [by_gid[g] for g in team.get("monsters", []) if g in by_gid]
        if len(names) >= 8:
            out.append({k: team[k] for k in ("url", "topic", "author", "date", "mode", "note") if k in team} | {"monsters": names})
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m giftcode_finder.neo_teams", description="Đội hình Neo Monsters từ diễn đàn ZigZaGame")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("scan", help="đọc bài, nhận diện đội trong ảnh và link WarRoom")
    p.add_argument("--since", default="2026-01-01")
    p.add_argument("--until", default="9999", help="chỉ bài trước ngày này (YYYY-MM-DD)")
    p.add_argument("--topic", type=int, action="append", help="chỉ chủ đề này (số), lặp lại được")
    p.add_argument("--search", action="store_true", help="thay vì các chủ đề: bài khắp diễn đàn có cụm như \"my team\" (SEARCHES)")
    p = sub.add_parser("add", help="giữ một đội đã kiểm tra")
    p.add_argument("id")
    p.add_argument("--fix", action="append", default=[], help="ô=GameId (vd. 3=Happydragonred03), ô=- để bỏ ô")
    p.add_argument("--mode", choices=["pvp", "pve", ""])
    p.add_argument("--note")
    p.add_argument("--scan", help="file kết quả quét đã lưu riêng (mặc định .cache/neo-teams/scan.json)")
    sub.add_parser("list", help="các đội đang giữ")
    args = parser.parse_args(argv)
    if args.cmd == "scan":
        topics = {t: TOPICS.get(t, f"Chủ đề {t}") for t in args.topic} if args.topic else TOPICS
        scan(args.since, topics, until=args.until, search=SEARCHES if args.search else None)
    elif args.cmd == "add":
        fixes = {}
        for f in args.fix:
            slot, _, gid = f.partition("=")
            fixes[int(slot)] = gid.strip()
        team = add(args.id, fixes, args.mode, args.note, scan_file=args.scan)
        print(f"Đã giữ {team['id']} ({len(team['monsters'])} con, {team['mode'] or '?'})")
    else:
        for t in load().get("teams", []):
            print(f"{t['date']} {t['id']:<18} {t['mode'] or '?':<4} {len(t['monsters'])} con  {t['author']}  {t['url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
