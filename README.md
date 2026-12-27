# Second Opinion

A transfer shortlist for your Football Manager 26 club, scored with parameters learned from **real** transfers and then tested against the ability score the game hides.

**Try it without the game:** [sammekar-cyber.github.io/second-opinion](https://sammekar-cyber.github.io/second-opinion/). The page runs on an invented demo world.

![Shortlist](docs/screenshot.png)

## The problem

A club can only watch a few players properly. Which twenty names, out of six thousand, deserve that time, and what does each one do better than the player you already have?

## What it does

1. Reads a career save (read-only, on your computer).
2. Scores every outfield player on 12 characteristics, against others in the same league, season and position.
3. Combines performance (30%) with style (70%). The style signature comes from players signed by Brighton, Union Saint-Gilloise and Castellón.
4. Puts all leagues on one scale, and marks down stars of weak leagues: in real moves only 57% of a player's edge survived.
5. Shows your line-up, your weakest starter, and who would improve on him. Each name opens a side-by-side comparison with your own player.

## Does it work?

Football Manager keeps an ability score that managers never see. The index does not use it, so it works as an answer sheet. Eight careers, about 50,000 players:

| Share of a 25-man shortlist at least as good as the club's weakest starter | Average | Range |
|---|---|---|
| **This index** | **49%** | 16% to 92% |
| Match rating alone | 50% | 16% to 84% |
| Any eligible player | 18% | 6% to 35% |

- Inside a league, the top 10% average 9.4 ability points (of 200) more than others in their position.
- Players the index would have picked two seasons earlier are still 9.0 points ahead.
- **It does not beat the game's own match rating at finding ability.** It was built to find a style of player, and to explain why each name is on the list.
- Results differ a lot between clubs. In the worst career it was no better than chance.

`scripts/validate.py` repeats the test on your own saves.

## Run it on your save

Python 3.12 or newer.

```
pip install -r requirements.txt
python app.py                      # finds your saves
python app.py "path/to/career.fm"  # or point it at one
```

You need at least one finished season. Two or three are better. Reading a save takes about 30 seconds and 2 GB of memory. The save is never changed or uploaded.

## How it is built

| File | Job |
|---|---|
| `recruit/reader.py` | reads the save through [fmsave](https://github.com/rhiever/fmsave) and checks each league by its clubs |
| `recruit/core.py` | metrics, characteristics, index, league scale |
| `recruit/params.json` | the fixed parameters |
| `recruit/demo.py` | the invented demo world |
| `docs/index.html` | the whole interface, no framework |
| `app.py` | small local server |

The parameters were fitted separately, on 48 real leagues. This repository uses them as fixed numbers. The data behind them is not included.

## Limits

- No goalkeepers.
- Leagues the game only simulates in outline are dropped, because they have no passing or duel data.
- The save has no ground-duel count, so tackle success stands in for it. Progression counts forward passes only.
- League strengths are for real leagues around 2026. In a long career they may drift.

## Data

No game data and no real player data is in this repository. The demo is invented, and the validation file holds only averages.

Written with the help of AI coding tools (Claude). A fan project, not connected to Sports Interactive or SEGA. MIT licence.
