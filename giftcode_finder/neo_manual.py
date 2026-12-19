"""New Neo Monsters monsters the sources do not have yet.

The lookup is built from WarRoom (the game's own data), the wiki and the forum's
tier list. A monster released today is in none of them for a few days; until
then it can be typed in by hand from in-game screenshots posted on the forum
(data/neo_manual.json, read by neo.build). The sources win: an entry is left out
by the build once WarRoom or the wiki has the monster, and should then be
deleted from the file. This tool says what to add and what to delete:

    python -m giftcode_finder.neo_manual check [--days 30]

- each hand-typed entry: still needed, or now in WarRoom / the wiki (delete it),
  and whether the tier list ranks it yet;
- the forum's newest "(Poll and Discussion)" topics (one per new monster): which
  name neither WarRoom nor the file has (to type in).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .neo import load_manual, squash

FORUM = "https://www.neomonstersforum.com"
WARROOM = "https://neo-monsters-warroom.pages.dev"
MANUAL = Path("data/neo_manual.json")
DATA = Path("data/neo.json")


def topic_monster(title: str) -> str:
    """ "Noelith (Poll and Discussion)" -> "Noelith"; "Cyroseraph poll and discussion🥶" ->
    "Cyroseraph"; "Rockoji, a new rockoid/moji (...)" -> "Rockoji"; "New G.D. Soda (...)" -> "G.D. Soda"."""
    name = re.split(r"\s*[(:,]|\s+-\s+|\s+poll\b|\s+\.\s", title, maxsplit=1, flags=re.I)[0]
    name = re.sub(r"^new\s+", "", name, flags=re.I)
    return re.sub(r"[^\w.' -]", "", name).strip()


def poll_topics(get, since: datetime) -> list[dict]:
    """The forum's monster discussion topics created since then, newest first."""
    raw = json.loads(get(f"{FORUM}/search.json?q=poll%20discussion%20in%3Atitle%20order%3Alatest"))
    out = []
    for t in raw.get("topics") or []:
        created = datetime.fromisoformat(t["created_at"].replace("Z", "+00:00"))
        if created >= since:
            out.append({"id": t["id"], "title": t["title"], "date": t["created_at"][:10], "created_at": t["created_at"][:19] + "Z", "name": topic_monster(t["title"]), "url": f"{FORUM}/t/{t['id']}/1"})
    return sorted(out, key=lambda t: t["date"], reverse=True)


def _close(a: str, b: str) -> bool:
    """One name for one monster, a typo or a game initial apart ("Cyroseraph"/"Cryoseraph", "Gd strawberry"/"G.D. Strawberry")."""
    a, b = squash(a), squash(b)
    if not a or not b:
        return False
    if a == b:
        return True
    if len(a) == len(b) and sorted(a) == sorted(b) and sum(x != y for x, y in zip(a, b)) <= 2:
        return True  # two letters swapped
    return False


def check(get, manual_path: Path = MANUAL, data_path: Path = DATA, days: int = 30, log=print) -> dict:
    entries = load_manual(manual_path)
    records = json.loads(get(f"{WARROOM}/data/game/monsters.json"))
    records = [r for r in (records.values() if isinstance(records, dict) else records) if isinstance(r, dict) and r.get("name")]
    game_names = [r["name"] for r in records]
    game_nos = {r.get("index") for r in records}
    data = json.loads(data_path.read_text(encoding="utf-8")) if data_path.exists() else {}
    wiki_pages = {squash(m["name"]) for m in data.get("monsters") or [] if m.get("page")}
    ranked = {squash(m["name"]) for m in data.get("monsters") or [] if m.get("tier")}

    report = {"entries": [], "topics": []}
    log("Mục nhập tay (data/neo_manual.json):")
    if not entries:
        log("  (trống)")
    for e in entries:
        names = [e["name"], *(e.get("spellings") or [])]
        in_game = e.get("no") in game_nos or any(_close(n, g) for n in names for g in game_names)
        in_wiki = any(squash(n) in wiki_pages for n in names)
        status = "xoá được: WarRoom đã có" if in_game else "xoá được: wiki đã có trang" if in_wiki else "vẫn cần"
        tier = "tier list đã xếp" if squash(e["name"]) in ranked else "tier list chưa xếp"
        report["entries"].append({"name": e["name"], "status": status, "tier": tier})
        log(f"  {e['name']} (#{e.get('no')}): {status}; {tier}")

    since = datetime.now(timezone.utc) - timedelta(days=days)
    log(f"Monster mới trên diễn đàn ({days} ngày qua):")
    for t in poll_topics(get, since):
        if any(_close(t["name"], g) for g in game_names):
            status = "WarRoom đã có"
        elif any(_close(t["name"], n) for e in entries for n in [e["name"], *(e.get("spellings") or [])]):
            status = "đã nhập tay"
        else:
            status = "CHƯA CÓ: cần nhập tay"
        t["status"] = status
        report["topics"].append(t)
        log(f"  {t['date']} {t['name']}: {status}  {t['url']}")
    return report


# --- How late are the sources? -------------------------------------------------
# data/neo_seen.json, kept by `watch` (run by hand at each check, no workflow of its own):
# when a monster came out (its forum topic) or a banner started, and when
# WarRoom first had it. It says whether typing new things in by hand is worth
# it: not if WarRoom catches up within a day and within half of a banner's run.
SEEN = Path("data/neo_seen.json")
MAX_LAG_HOURS = 24


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _utc(text) -> datetime | None:
    """ "2026-12-18 03:00" (UTC, as config/neo.yaml writes it) or "2026-12-18T03:00:00Z"."""
    if not text:
        return None
    t = datetime.fromisoformat(str(text).strip().replace(" ", "T").replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def watch(get, seen_path: Path = SEEN, config_path: Path = Path("config/neo.yaml"), manual_path: Path = MANUAL, now: datetime | None = None, days: int = 30, log=print) -> bool:
    """One look at WarRoom: note the first time it has each new monster and banner.
    Returns whether the file changed (the workflow commits it then)."""
    import yaml

    now = now or datetime.now(timezone.utc)
    seen = json.loads(seen_path.read_text(encoding="utf-8")) if seen_path.exists() else {}
    before = json.dumps(seen, sort_keys=True)
    monsters = seen.setdefault("monsters", {})
    eggs = seen.setdefault("eggs", {})
    seen.setdefault("ended", [])  # when listed banners ended: a new one's likely start

    records = json.loads(get(f"{WARROOM}/data/game/monsters.json"))
    records = [r for r in (records.values() if isinstance(records, dict) else records) if isinstance(r, dict) and r.get("name")]
    game_names = [r["name"] for r in records]
    game_nos = {r.get("index") for r in records}
    line_name, top = {}, {}  # a line by its final form's name ("Thalazaar", not "Glimwyrm")
    for r in records:
        if r.get("lineKey") and not (r.get("shiny") or r.get("skinOf") or r.get("revivedOf")):
            if (r.get("stars") or 0) >= top.get(r["lineKey"], -1):
                top[r["lineKey"]], line_name[r["lineKey"]] = r.get("stars") or 0, r["name"]

    raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    typed = [e for e in ((raw or {}).get("neo") or {}).get("eggs") or [] if isinstance(e, dict) and e.get("monsters")]

    # Monsters: one per forum discussion topic; still missing from WarRoom when first noted.
    manual = load_manual(manual_path)
    for t in poll_topics(get, now - timedelta(days=days)):
        names, nos = [t["name"]], set()  # the topic's spelling, and the game's from the hand-typed entry
        for e in manual:
            spellings = [e["name"], *(e.get("spellings") or [])]
            if any(_close(t["name"], x) for x in spellings):
                names += spellings
                nos.add(e.get("no"))
        has = bool((nos - {None}) & game_nos) or any(_close(n, g) for n in names for g in game_names)
        entry = monsters.get(t["name"])
        if entry is None:
            if has:
                continue  # WarRoom had it already: nothing to learn
            # Out when its topic opened, or earlier: when a banner with it started.
            starts = [_utc(e["start"]) for e in typed if e.get("start") and any(_close(n, str(x)) for n in names for x in e["monsters"])]
            released = min([_utc(t["created_at"]), *starts])
            entry = monsters[t["name"]] = {"released": _iso(released), "topic": t["url"], "warroom": None}
        if has and not entry.get("warroom"):
            entry["warroom"] = _iso(now)
            log(f"  WarRoom đã có {t['name']}")
        elif not entry.get("warroom"):
            entry["missing_at"] = _iso(now)  # the last look without it: WarRoom added it after this

    # Banners: those typed in by hand (their start known) and any WarRoom newly lists.
    featured = json.loads(get(f"{WARROOM}/data/featured.json")).get("eggs") or []
    listed = {line_name.get(e["mythic"], e["mythic"]): e.get("end") for e in featured if isinstance(e, dict) and e.get("mythic")}
    for e in typed:
        name = str(e["monsters"][0])
        if name not in eggs and e.get("start"):
            eggs[name] = {"start": _iso(_utc(e["start"])), "end": _iso(_utc(e["until"])) if e.get("until") else None, "warroom": None}
    previous = seen.get("listed")
    for name, end in listed.items():
        key = next((k for k in eggs if _close(k, name)), name)
        entry = eggs.get(key)
        if entry is None and previous is not None and name not in previous:
            # Newly listed, start unknown: most banners start when others end (03:00 UTC).
            ended = [_utc(x) for x in (seen.get("ended") or []) if _utc(x) <= now]
            entry = eggs[key] = {"start": None, "start_guess": _iso(max(ended)) if ended else None, "end": end, "warroom": None}
        if entry is not None and not entry.get("warroom"):
            entry["warroom"] = _iso(now)
            entry["end"] = entry.get("end") or end
            log(f"  WarRoom đã có banner {key}")
    for entry in eggs.values():
        if not entry.get("warroom"):
            entry["missing_at"] = _iso(now)
    if previous is not None:
        gone = [previous[n] for n in previous if n not in listed and previous[n]]
        seen["ended"] = sorted(set(seen["ended"]) | set(gone))[-20:]
    seen["listed"] = listed
    seen_path.write_text(json.dumps(seen, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return json.dumps(seen, sort_keys=True) != before


def lag(seen_path: Path = SEEN, now: datetime | None = None, log=print) -> list[dict]:
    """How long WarRoom took (or has taken so far) for each, against the limit:
    a day, and half of the banner's run. Looks are hours apart: WarRoom added a
    monster between the last look without it (missing_at) and the first with it,
    so its lag is a range; within the limit if the whole range is (to 0.1 h)."""
    now = now or datetime.now(timezone.utc)
    seen = json.loads(seen_path.read_text(encoding="utf-8")) if seen_path.exists() else {}
    rows = []
    for kind, items in (("monster", seen.get("monsters") or {}), ("banner", seen.get("eggs") or {})):
        for name, e in items.items():
            start = _utc(e.get("released") or e.get("start") or e.get("start_guess"))
            if start is None:
                continue
            end = _utc(e.get("end"))
            limit = MAX_LAG_HOURS if end is None else min(MAX_LAG_HOURS, (end - start).total_seconds() / 7200)
            got, missing = _utc(e.get("warroom")), _utc(e.get("missing_at"))
            hours = round(((got or now) - start).total_seconds() / 3600, 1)
            after = round((missing - start).total_seconds() / 3600, 1) if got and missing and missing < got else None
            limit = round(limit, 1)
            if got:
                ok = True if hours <= limit else False if after is not None and after > limit else None
            else:
                ok = False if hours > limit else None
            rows.append({"kind": kind, "name": name, "start": _iso(start), "warroom": e.get("warroom"), "after": after, "hours": hours, "limit": limit, "ok": ok, "guess": not (e.get("released") or e.get("start"))})
    for r in rows:
        state = "kịp" if r["ok"] else "QUÁ TRỄ" if r["ok"] is False else "chưa rõ" if r["warroom"] else "đang chờ"
        span = f"{r['after']}–{r['hours']}" if r["after"] is not None else f"{r['hours']}"
        when = f"WarRoom có sau {span} giờ" if r["warroom"] else f"WarRoom chưa có, đã {r['hours']} giờ"
        log(f"  {r['kind']} {r['name']}: {when} (mốc {r['limit']} giờ{', giờ bắt đầu ước tính' if r['guess'] else ''}): {state}")
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m giftcode_finder.neo_manual", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="what to type in and what to delete")
    c.add_argument("--days", type=int, default=30, help="forum topics of the last N days (default 30)")
    c.add_argument("--manual", default=str(MANUAL))
    c.add_argument("--data", default=str(DATA))
    w = sub.add_parser("watch", help="note when WarRoom first has each new monster and banner (data/neo_seen.json)")
    w.add_argument("--seen", default=str(SEEN))
    sub.add_parser("lag", help="how late WarRoom was, against a day and half a banner")
    args = parser.parse_args(argv)

    import requests

    from .neo import USER_AGENT

    def get(url: str) -> str:
        r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=60)
        r.raise_for_status()
        return r.text

    if args.cmd == "check":
        check(get, Path(args.manual), Path(args.data), args.days)
    elif args.cmd == "watch":
        changed = watch(get, Path(args.seen))
        print("neo_seen.json: " + ("có thay đổi" if changed else "không đổi"))
    else:
        lag()
    return 0


if __name__ == "__main__":
    sys.exit(main())
