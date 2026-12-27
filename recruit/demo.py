"""An invented world, so the page can be tried without the game. No real player, club or league is in it."""
import numpy as np
import pandas as pd

from .reader import RAW

LEAGUES = {"D1": ("Meridian Premier", 1.10, 142), "D2": ("Corvane League", .72, 133), "D3": ("Halden Top Flight", .28, 125),
           "D4": ("Ostrava Bay First", .20, 123), "D5": ("Meridian Second", .05, 119), "D6": ("Kestrel Liga", -.12, 116),
           "D7": ("Northern Isles", -.33, 111), "D8": ("Corvane Second", -.45, 107)}
A = "Bal Cor Dra El Fen Gar Hal Iv Jor Kel Lor Mar Nor Or Pel Quin Ros Sar Tor Ul Ves Wil Yar Zan".split()
B = "ano bek dic ero fall gren hart ille jak kov lund mor nev osk per quist rin sen tov ura vik wen yel zor".split()
F = "Ade Ben Cas Dario Emil Finn Goran Hugo Ilan Jonas Kai Luca Milo Nico Oskar Pavel Rafa Sami Tomas Viktor Yann Zeno".split()
T = "Athletic City Rovers United Wanderers Town Albion Harbour".split()
BASE = {"goals": .12, "expected_goals": .12, "expected_assists": .1, "shots_on_target": .5, "clear_cut_chances_created": .12,
        "key_passes": 1., "passes_attempted": 42, "progressive_passes": 4.5, "crosses_attempted": 1.6, "dribbles": 1.1,
        "fouls_against": 1.1, "fouls_made": 1.1, "yellow_cards": .18, "red_cards": .008, "tackles_attempted": 2.1,
        "possession_won": 7, "possession_lost": 9, "interceptions": 1.8, "clearances": 1.9, "blocks": .6,
        "aerial_challenges_attempted": 3.4}
TILT = {"CB": {"clearances": 2.2, "blocks": 1.7, "aerial_challenges_attempted": 1.7, "interceptions": 1.4, "goals": .3, "expected_goals": .3, "key_passes": .3, "dribbles": .2, "crosses_attempted": .1},
        "FB": {"crosses_attempted": 2.4, "tackles_attempted": 1.3, "goals": .3, "expected_goals": .3}, "CM": {"passes_attempted": 1.3, "progressive_passes": 1.4, "crosses_attempted": .4},
        "AM": {"key_passes": 1.8, "goals": 1.7, "expected_goals": 1.7, "clearances": .2, "blocks": .4}, "W": {"dribbles": 2.6, "crosses_attempted": 2.4, "goals": 1.8, "expected_goals": 1.8, "clearances": .2, "blocks": .3},
        "ST": {"goals": 3.6, "expected_goals": 3.6, "shots_on_target": 2.4, "clearances": .3, "tackles_attempted": .4, "crosses_attempted": .3, "aerial_challenges_attempted": 1.6}}
BAD = {"possession_lost", "fouls_made", "yellow_cards", "red_cards"}


def world(seed=7, season=2028):
    g = np.random.default_rng(seed)
    names, rows, people, pid = set(), [], [], 1
    pick = lambda x: x[g.integers(len(x))]

    def fresh(make):
        while (n := make()) in names:
            pass
        names.add(n)
        return n
    squad = [p for p, n in (("CB", 5), ("FB", 5), ("CM", 5), ("AM", 2), ("W", 5), ("ST", 3)) for _ in range(n)]
    for lg, (_, _, mid) in LEAGUES.items():
        for _ in range(16):
            club, shift = fresh(lambda: f"{pick(A)}{pick(B)} {pick(T)}"), g.normal(0, 4)
            for k, pos in enumerate(squad):
                age = int(np.clip(g.normal(25.5, 4.3), 17, 36))
                ca = float(np.clip(g.normal(mid + shift, 10), 70, 185))
                style = {m: g.normal(0, .32) for m in BASE}
                name = fresh(lambda: f"{pick(F)} {pick(A)}{pick(B)}")
                for y in range(season - 3, season + 1):
                    if age - (season - y) < 17:
                        continue
                    half = .55 if y == season else 1
                    mins = int(np.clip(g.normal(1900 + 25 * (ca - mid - shift), 750), 0, 3300) * half)
                    if mins < 90:
                        continue
                    n, form = mins / 90, (ca - mid) / 10 * .55 + g.normal(0, .55)
                    v = {m: g.poisson(max(1e-6, b * TILT[pos].get(m, 1) * n * np.exp(style[m] + (-.10 if m in BAD else .13) * form))) for m, b in BASE.items()}
                    for m in ("expected_goals", "expected_assists"):
                        v[m] = BASE[m] * TILT[pos].get(m, 1) * n * float(np.exp(style[m] + .13 * form + g.normal(0, .1)))
                    v["passes_completed"] = g.binomial(v["passes_attempted"], np.clip(.79 + .02 * form + .05 * style["possession_lost"], .5, .95))
                    v["tackles_completed"] = g.binomial(v["tackles_attempted"], np.clip(.68 + .03 * form, .3, .95))
                    v["headers_won"] = g.binomial(v["aerial_challenges_attempted"], np.clip(.5 + .04 * form + (.1 if pos == "CB" else 0), .1, .9))
                    v |= {"minutes": mins, "average_rating": round(float(np.clip(6.75 + .11 * form + g.normal(0, .08), 5.9, 8.3)), 2)}
                    rows.append({"pid": pid, "name": name, "club_id": len(names), "club": club, "season": y, "league": lg} | {m: v[m] for m in RAW})
                pa = min(190, ca + max(0, g.normal(26 - age, 6)) * 2)
                people.append((pid, pos, age, club, int(1000 * np.exp((ca - 78) / 12.5) * np.exp(g.normal(0, .35)) * 95), f"{season + int(g.integers(1, 6))}-06-30", None, round(ca), round(pa)))
                pid += 1
    people = pd.DataFrame(people, columns=["pid", "position", "age", "club_now", "value", "contract_end", "loan_from", "ability", "potential"]).set_index("pid")
    return {"rows": pd.DataFrame(rows), "people": people, "season": season, "date": f"{season + 1}-02-04", "managed": [next(iter(people.loc[people.index > 25 * 16, "club_now"]))]}


def load():
    from .core import payload
    return payload(world(), {k: {"name": n, "strength": s} for k, (n, s, _) in LEAGUES.items()}, demo=True)
