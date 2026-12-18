---
name: neo-teams
description: Update the Neo Monsters "squads players use" (data/neo_teams.json) from the ZigZaGame forum - scan new posts for team screenshots and WarRoom squad links, name each portrait by matching the game icons, check the unsure ones by eye, keep the good squads, rebuild, test and merge. Use when the user asks to update/refresh Neo Monsters teams, đội hình người chơi, or runs /neo-teams.
---

# Update the Neo Monsters squads players use

The site shows real squads on each monster page ("Đội người chơi dùng") and on the
squad page (#/neo/doi-hinh). They live in `data/neo_teams.json` (game IDs), kept by
hand with `giftcode_finder/neo_teams.py`. The forum posts squads as screenshots of the
game's team screen (no names), so each portrait is named by the WarRoom game icon it
looks most like; you check what the tool is unsure of. Talk to the user in Vietnamese.

## 1. Before you start

- Network: `www.neomonstersforum.com`, `us1.discourse-cdn.com` (forum pictures) and
  `neo-monsters-warroom.pages.dev` must be allowed. If a request is refused, use the
  environment tools to propose adding the host (the user approves on a card).
- Python packages: `pip install -r requirements-dev.txt` (numpy, Pillow, requests).
- Work on the session's development branch; merge to `main` only when the user says so
  (they usually answer "Gộp vào main").

## 2. Scan

```bash
python -m giftcode_finder.neo_teams list          # what is kept; the newest date
python -m giftcode_finder.neo_teams scan --since YYYY-MM-DD [--until YYYY-MM-DD] [--topic 34552]
python -m giftcode_finder.neo_teams scan --since YYYY-MM-DD --search   # "my team" posts in any other topic
```

For an update, use as `--since` a week before the newest kept squad's date. To go back
in time, scan one older period with `--until` (posts before that day only), e.g.
`--since 2025-01-01 --until 2026-01-01`, so the pictures already read are not
downloaded again. Done so far (up to 2026-12-17): 2025 and 2026 for the three topics,
and `--search` from 2025-01-01. 2025 gave nothing worth keeping (mostly box screens of
beginners); the PvE stories topic gives the best PvE squads (experienced players'
bond quest, SBC, event teams). See `data/neo_teams.json` for the kept squads' dates. The
scan reads the topics in `TOPICS` ("Team building help" 3682, "PvP stories" 42883,
"PvE stories" 34552 — its squads are PvE), or with `--search` the posts the forum's
search finds for the phrases in `SEARCHES` anywhere else (monster discussions, help
topics; a reply quoting a squad repeats its picture: keep it once), downloads every picture, keeps those with a
team grid (two rows of eight portraits found from their star rows) and writes:

- `.cache/neo-teams/scan.json`: one entry per squad found (`id`, post `url`, `author`,
  `trust` level, `likes`, `date`, `text`, guessed `mode`, `names`, `unsure` slots,
  `empty` slots);
- `.cache/neo-teams/sheets/<id>.jpg`: each portrait beside the 3 icons it matched,
  with the similarity; `<- check` marks a match under 0.8, `<- empty?` an empty slot.

The icons (3,048 files) are cached in `.cache/neo-teams/` (git-ignored) after the
first run. Run the scan in the background (`run_in_background`): about 2 seconds per
picture, so a year of the PvP stories topic takes most of an hour. Each scan replaces
`scan.json` and adds to `sheets/`: copy `scan.json` aside (e.g. `scan-2025.json`)
before the next scan if you have not finished choosing, and keep squads from it with
`add <id> --scan .cache/neo-teams/scan-2025.json`. The user's usage limit can run
out during a long scan: when you come back, read the scan log and `scan.json` and go on
from where you were rather than scanning again. When a background scan reports that it
finished, go straight on with the next steps (choose, check, keep, rebuild, test,
publish) in the same turn: do not end the turn with nothing done.

## 3. Choose and check

Go through `scan.json` (skip ids already in `data/neo_teams.json`). Keep a squad when:

- the post says it is used ("used", "my team", "ranked", "pvp team", a top player's
  squad, an opponent's squad in the PvP stories topic), or an experienced player
  (trust level 2+, or a liked reply) suggests it;
- not when it is a beginner's "help me / is this good" squad that the replies call weak,
  a box/collection screen, or the same 16 as a kept squad (or nearly: the same poster
  posting small changes of one squad counts once, keep the latest);
- older squads (2025) are worth keeping too, the meta changes slowly, but say in the
  note when the post says the squad is old or from before a balance change.

A quick pass first: `python -I` over `scan.json` printing for each entry the date,
author, trust, likes, mode, `unsure`/`empty` and the first 150 characters of `text`
tells most choices; a squad with many `unsure` slots usually means the grid was read
from another screen (a box list, a battle) — look at its sheet before dropping it.

For each squad you keep, open its sheet with the Read tool. Every `<- check` slot:
compare the portrait with the icons; when the best one is wrong, find the right game ID
(the 2nd/3rd candidate, or search `.cache/neo-teams/icons` names / WarRoom
`data/game/monsters.json` by name and look at the icon). `<- empty?` slots are dropped
unless a portrait is visible. Then:

```bash
python -m giftcode_finder.neo_teams add <id> [--fix 15=Cyclopgirl04] [--fix 16=-] [--mode pvp|pve] [--note "short quote"]
```

`--fix N=GameId` replaces slot N (1-16, row by row), `N=-` drops it; a slot marked
`<- empty?` that shows a portrait (a "NEW!" badge lowers the match) is kept with
`--fix N=<its first candidate>`. Skip a squad when several slots stay ambiguous (forms
of one line that look alike, such as the pyramid golems). Keep `--note` a
short quote of the post (English as written), and the mode the post says (PvP stories
are PvP). Never guess a monster you cannot see: drop the slot instead.

## 4. Rebuild, test, publish

```bash
python - <<'EOF'
import sys; sys.path.insert(0, '.')
from giftcode_finder.cli import run_neo
from giftcode_finder.fetch import Fetcher
print(run_neo('config/neo.yaml', 'data/neo.json', Fetcher()).errors)
EOF
python -m pytest -q
```

Measure the automatic suggestions against the kept squads (each squad hidden in turn
while the builder learns from the others) and report the average to the user, before
and after the new squads:

```js
// in Playwright, on the built site at #/neo once it has loaded
await page.evaluate(() => NEO.measure())          // PvP: { average, cases: [{ author, core, hit, of }] }
await page.evaluate(() => NEO.measure({}, "pve"))  // PvE
```

`NEO.measure({ use, pair, pairCap })` tries other learning weights (defaults in
`LEARN`, site/neo.js); change the defaults only when the user agrees, and say that with
few squads a difference of about 0.3 is within chance.

Check the page: build the site (`giftcode_finder.publish.build_site`) into the
scratchpad, serve it, and with Playwright open `#/neo/doi-hinh` and a monster of a new
squad (`#/neo/m/<name>`): the squads show, no JavaScript errors, no sideways scroll on a
390px phone. Commit (`data/neo_teams.json`, `data/neo.json`) with a Vietnamese message
saying how many squads were added and from which dates, push the branch, and ask the
user before merging to `main` (unless they already said to merge once tests pass). After a merge, wait for the "Lấy giftcode" workflow and
check the live site the same way.

## 5. Tell the user

In Vietnamese: how many posts and pictures were read, how many squads were found, how
many kept (and why the others were not), which slots you corrected by eye, what remains
unsure, and the measure of the automatic suggestions before and after.
