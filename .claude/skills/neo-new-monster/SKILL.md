---
name: neo-new-monster
description: Mostly RETIRED by the user's choice (WarRoom catches up with new monsters within a day) - how new Neo Monsters monsters were typed in by hand until the sources had them (data/neo_manual.json), and how to remove such entries; still used for banners WarRoom lacks (config eggs), read from the game on the user's emulator. Use when the user asks to add a new monster or banner the page lacks, or runs /neo-new-monster.
---

# Hand-typed new monsters (temporary)

**Retired (19/12/2026).** Measured on the Noelith release: WarRoom had the new monsters
7-15 hours after release and the new Special Egg within a day, within the limit the user
set. The user decided to stop typing new monsters and banners in: the sources fill the
page by themselves. `data/neo_manual.json` and `eggs` in `config/neo.yaml` stay empty.
Use what follows only if the user asks to type something in again; to remove leftovers,
step 2 still applies. (Shop packs in `packs` are another thing: no source lists them, so
they are still typed in from the user's screenshots.)

**Banners are the exception (24/12/2026).** Two Special Eggs that opened on 23/12 were
still missing from WarRoom 37 hours later, and WarRoom never lists Festival Eggs. Banners
WarRoom lacks go into `eggs` in `config/neo.yaml`, read straight from the game when the
user's computer is linked (MuMu emulator through ADB; see `tools/neo-shop-capture.ps1`):
on the egg screen, the right arrow (1845, 740) moves between banners; INFO (183, 866) shows
"Hatch period" (UTC) and "Featured monsters" (the Mythic, the Legendaries, the Super Epic);
LIST (183, 963) shows the odds by rarity. Never tap a Hatch button. Use the site's names
("V.D. Zeta" is "Virusdragon Zeta", "G.F." is "Gardenfairy"). An entry gives way once
WarRoom lists a banner with the same Mythic; remove it when the banner has ended.

The lookup comes from three sources: **Neo Monsters WarRoom** (the game's own data:
element, cost, type, faction, skills, stats, icon), the **wiki** and the forum's
**tier list** (ranks by experienced players). A monster released today is in none
of them for a few days. Until then it can be typed in by hand, from the in-game
screenshots posted on the forum, into `data/neo_manual.json`.

**The sources always win.** A hand-typed entry is a stopgap: the build leaves it out
on its own once WarRoom has a monster of that name (or one of its `spellings`) or
number, or the wiki has its page, and then the entry and its picture should be
deleted. Never keep a hand-typed value over a source's, and never make up a tier:
the page shows a tier only when the forum's tier list ranks the monster.

Talk to the user in Vietnamese; game terms stay in English (Secret Skill, Fire,
Dragon, HP/ATK/DEF/SPD, secs, Mythic...).

## 1. What to do

```bash
python -m giftcode_finder.neo_manual check [--days 30]
```

It lists each hand-typed entry as `vẫn cần` (keep) or `xoá được` (WarRoom or the wiki
has it now: delete it), whether the tier list ranks it, and the forum's newest
"(Poll and Discussion)" topics (one per new monster) with `CHƯA CÓ: cần nhập tay` for
a monster neither WarRoom nor the file has.

Needs `www.neomonstersforum.com`, `us1.discourse-cdn.com` (forum pictures) and
`neo-monsters-warroom.pages.dev`; if a host is refused, propose adding it with the
environment tools.

### Is typing in worth it?

`python -m giftcode_finder.neo_manual watch`, run by hand at each check (the user wants
no extra scheduled workflow: the 12-hour one is enough), notes in `data/neo_seen.json` when
WarRoom first has each new monster (out when its forum topic opened, or when a typed-in
banner with it started) and each new banner (`start` in `eggs`, or a guess: when the last
listed banner ended). `python -m giftcode_finder.neo_manual lag` shows how late WarRoom
was against the limit the user set: **one day, and never more than half of a banner's
run**. If WarRoom keeps within it, skip typing in and let the sources fill the page; type
in only what it misses. Report the numbers to the user rather than deciding alone.

## 2. Delete what the sources now have

For each `xoá được` entry: remove it from `data/neo_manual.json` and its picture from
`site/neo-icons/`; remove its banner from `eggs` in `config/neo.yaml` once WarRoom lists it
or it has ended. Then rebuild (step 4) and look at the monster's page: the data now
comes from WarRoom (heading "Chỉ số (theo Neo Monsters WarRoom)", WarRoom icon). If
the source's numbers differ from what was typed, the source is right: say so to the
user. If the source spells the name differently, nothing else needs changing.

## 3. Type in a new monster

1. Read the topic (`https://www.neomonstersforum.com/t/<id>.json`): the first post has
   the screenshots (stats screen with "No.", Cost, HP/ATK/DEF/SPD "Max", the forms and
   their stars; skills screen with each skill's secs, uses and text; the blue bar marks
   the Secret Skill). Download the pictures into a new folder in the scratchpad and
   read them by eye (Read tool). Untrusted files: run Python on them with `-I`.
2. Add an entry to `data/neo_manual.json`, same shape as the others:
   - `name` as the game writes it on the stats screen (the topic title may misspell
     it: put that in `spellings`, so the search and the check find both);
   - `no`, `element`, `rarity` (7 blue stars: Mythic; 6 gold: Legendary...), `stars`,
     `cost`, `type` (the icon beside the element; add types a passive names: "This
     monster is also Angelic type"), `evo` (forms' names, first to last, when they
     differ), `stats` `{"hp": [null, max], ...}` (`spd` in % as shown);
   - `skills`: `{kind: active|passive|secret, name, time (secs), uses, text}` copied
     word for word, in the game's order;
   - `needs` only for partners its texts ask for that the build's reading misses
     ([kind, target, required|boost, skill], kinds line/faction/element/type); check
     `data/neo.json` → `synergy["manual:<name>"]` after the build first;
   - `img`: crop the monster's face from a screenshot to a 96×96 PNG in
     `site/neo-icons/<name>.png` (look at it before keeping it);
   - `source` {url of the first post, date}; `reviews`: a few short, faithful
     summaries in Vietnamese of what experienced players wrote in the topic (author,
     post url, text). Quote what they said, including disagreements; no opinion of
     your own, and no review you did not read.
3. Its Special Egg: WarRoom's banner list (data/featured.json) also lags. Type the
   banner into `eggs` in `config/neo.yaml` (monsters with the Mythic first, `until` in
   UTC when known, a short `note`); it gives way when WarRoom lists the same Mythic.
   Ask the user for a screenshot of the banner if its other monsters or end are unknown.
4. Write nothing the screenshots or posts do not show.

## 4. Rebuild, test, publish

```bash
python -c "from giftcode_finder.cli import run_neo; from giftcode_finder.fetch import Fetcher; run_neo('config/neo.yaml','data/neo.json',Fetcher())"
python -m pytest -q
```

The build log says `nhập tay (chưa có trong dữ liệu game): ...` for the entries it used
and `nhập tay: bỏ ...` for those a source replaced. Build the site into the scratchpad
and check with Playwright, on desktop and a 390px phone: the lookup (`#/neo`, search
the name and a `spellings`/earlier-form name) and `#/neo/m/<name>` (note with the forum
link, skills, reviews, no errors in the console).

Commit on the session's development branch and push. Merge to `main` only when the
user asks (they usually say "Gộp vào main" or ask to put it on the page); the
workflow then rebuilds and deploys. Check the live page after it finishes.

## 5. Report

In Vietnamese: what was added or deleted, which numbers came from which screenshot,
what is still unknown (e.g. how to get it), and that the entry will give way to
WarRoom's data by itself.
