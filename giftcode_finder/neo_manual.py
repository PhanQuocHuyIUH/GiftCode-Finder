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
            out.append({"id": t["id"], "title": t["title"], "date": t["created_at"][:10], "name": topic_monster(t["title"]), "url": f"{FORUM}/t/{t['id']}/1"})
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m giftcode_finder.neo_manual", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="what to type in and what to delete")
    c.add_argument("--days", type=int, default=30, help="forum topics of the last N days (default 30)")
    c.add_argument("--manual", default=str(MANUAL))
    c.add_argument("--data", default=str(DATA))
    args = parser.parse_args(argv)

    import requests

    from .neo import USER_AGENT

    def get(url: str) -> str:
        r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=60)
        r.raise_for_status()
        return r.text

    check(get, Path(args.manual), Path(args.data), args.days)
    return 0


if __name__ == "__main__":
    sys.exit(main())
