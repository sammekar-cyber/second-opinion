"""Score every player with parameters learned from real transfers. Nothing is fitted on the save.

  characteristics  each metric is ranked inside league x season x position, then averaged into 12 characteristics
  performance      position-specific weighted sum  ->  dominance = its rank in that group
  style            characteristics x signature of players bought by Brighton, Union SG and Castellon -> its rank
  index            0.3 x dominance + 0.7 x style, ranked again
  level            0.57 x performance z-score + league strength (0.57 is how much of a player's edge over his
                   league survived in real moves), so players from different leagues share one scale
"""
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

P = json.loads((Path(__file__).parent / "params.json").read_text(encoding="utf-8"))
SIGNATURE, WEIGHTS = P["style_signature"], P["performance_weights"]
CHARS = list(SIGNATURE)
GROUP = ["league", "season", "position"]
METRICS = {
    "chance_creation": ["xa", "key_passes", "big_chances"], "ball_winning": ["tackles", "recoveries"],
    "duels": ["tackle_pct"], "aerial": ["headers_won", "header_pct"], "finishing": ["xg", "on_target", "goals"],
    "ball_carrying": ["dribbles", "fouls_won"], "progression": ["progressive_passes"],
    "defending": ["interceptions", "clearances", "blocks"], "security": ["pass_pct", "few_losses"],
    "crossing": ["crosses"], "rating": ["match_rating"], "discipline": ["few_fouls", "few_cards"]}
ALL = [m for ms in METRICS.values() for m in ms]


def add_metrics(d):
    d = d[d["minutes"] > 0].copy()
    n = d["minutes"] / 90
    q = lambda c: d[c].astype(float)
    pct = lambda a, b, least: (q(a) / q(b)).where(q(b) >= least)
    for new, old in {"xa": "expected_assists", "big_chances": "clear_cut_chances_created", "tackles": "tackles_completed",
                     "recoveries": "possession_won", "xg": "expected_goals", "on_target": "shots_on_target",
                     "fouls_won": "fouls_against", "crosses": "crosses_attempted"}.items():
        d[new] = q(old) / n
    d["few_losses"], d["few_fouls"] = -q("possession_lost") / n, -q("fouls_made") / n
    d["few_cards"] = -(q("yellow_cards") + 2 * q("red_cards")) / n
    d["tackle_pct"] = pct("tackles_completed", "tackles_attempted", 10)
    d["header_pct"] = pct("headers_won", "aerial_challenges_attempted", 10)
    d["pass_pct"], d["match_rating"] = pct("passes_completed", "passes_attempted", 50), q("average_rating")
    d["detailed"] = q("key_passes") > 0
    for c in ("key_passes", "headers_won", "goals", "dribbles", "progressive_passes", "interceptions", "clearances"):
        d[c] = q(c) / n
    d["blocks"] = q("blocks").fillna(0) / n
    return d


def keep_detailed(d):
    """Drop league-seasons the game only simulated in outline: they have no passing or duel data to rank."""
    g = d[d["minutes"] >= P["min_minutes"]].groupby(["league", "season"])["detailed"].agg(["mean", "size"])
    ok = g[(g["mean"] >= 0.6) & (g["size"] >= 60)].index
    return d[pd.MultiIndex.from_frame(d[["league", "season"]]).isin(ok)]


def blend(d, season):
    """Early in a season, mix this season's rates with last season's: weight = minutes / (minutes + 1200)."""
    one = lambda s: d[d["season"] == s].sort_values("minutes").drop_duplicates("pid", keep="last").set_index("pid")
    now, prev = one(season), one(season - 1)
    both = now.index.intersection(prev.index)
    w = now.loc[both, "minutes"] / (now.loc[both, "minutes"] + P["blend_k"])
    out = d[d["season"] == season].copy()
    out["minutes_now"], out["minutes"] = out["minutes"], out["minutes"].astype(float)
    hit = out["pid"].isin(both)
    pid = out.loc[hit, "pid"]
    wr = pid.map(w)
    for m in ALL:
        a, b = out.loc[hit, m], pid.map(prev[m])
        out.loc[hit, m] = np.where(a.isna(), b, np.where(b.isna(), a, wr * a + (1 - wr) * b))
    out.loc[hit, "minutes"] += (1 - wr) * pid.map(prev["minutes"])
    return pd.concat([d[d["season"] != season], out], ignore_index=True)


def score(rows, people, strengths, season):
    """Returns the scored rows and the season the shortlist refers to."""
    played = rows[rows["minutes"] >= 450].groupby("season").size()
    if played.get(season, 0) < 0.4 * played.get(season - 1, 0):
        season -= 1                                    # summer break: the new season has not started
    d = keep_detailed(add_metrics(rows))
    d["position"] = d["pid"].map(people["position"])
    d = d[d["position"].isin(WEIGHTS)]
    if d.empty:
        raise ValueError("No league in this save was played in enough detail to rank its players.")
    d = blend(d, season)
    d = d[d["minutes"] >= P["min_minutes"]].reset_index(drop=True)
    g = [d[c] for c in GROUP]
    for char, ms in METRICS.items():
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            v = np.nanmean([d[m].groupby(g).rank(pct=True) for m in ms], axis=0)
        d[char] = np.where(np.isnan(v), 0.5, v)
    perf = np.zeros(len(d))
    for pos, w in WEIGHTS.items():
        m = (d["position"] == pos).to_numpy()
        perf[m] = sum(d.loc[m, c] * v for c, v in w.items()) / sum(w.values())
    d["performance"] = perf
    p = d["performance"].groupby(g)
    d["dominance"] = p.rank(pct=True)
    d["z"] = ((d["performance"] - p.transform("mean")) / p.transform("std").replace(0, 1)).fillna(0)
    d["style"] = pd.Series((d[CHARS].to_numpy() - 0.5) @ np.array([SIGNATURE[c] for c in CHARS])).groupby(g).rank(pct=True)
    w = P["dominance_weight"]
    d["index_raw"] = w * d["dominance"] + (1 - w) * d["style"]
    d["index"] = d["index_raw"].groupby(g).rank(pct=True)
    d["strength"] = d["league"].map(strengths)
    d["level"] = P["carry_over"] * d["z"] + d["strength"]
    return d, season


def payload(save, leagues, demo=False):
    """Everything the page needs, as plain JSON."""
    strengths = {k: v["strength"] for k, v in leagues.items()}
    s, season = score(save["rows"], save["people"], strengths, save["season"])
    now = s[s["season"] == season].sort_values("minutes").drop_duplicates("pid", keep="last")
    t = now.join(save["people"].drop(columns="position"), on="pid")
    t["club"] = t["club_now"].where(t["club_now"].notna(), t["club"])
    prev, clubs = s[s["season"] == season - 1], {}
    lig = s.sort_values("season").groupby("club")["league"].last()
    for c, k in t.groupby("club"):
        if len(k) >= 8 and c in lig.index:
            q = prev.loc[prev["club"] == c, "level"]
            q = q if len(q) else k["level"]
            clubs[c] = {"league": lig[c], "level": round(float(q.quantile(0.25)), 4)}
    r = lambda c, n=3: [None if pd.isna(x) else round(float(x), n) for x in t[c]]
    i = lambda c: [None if pd.isna(x) else int(x) for x in t[c]]
    o = lambda c: [None if pd.isna(x) else x for x in t[c]]
    cols = {"id": i("pid"), "name": o("name"), "pos": o("position"), "age": i("age"), "club": o("club"),
            "league": o("league"), "index": r("index"), "raw": r("index_raw", 5), "dominance": r("dominance"),
            "style": r("style"), "level": r("level", 4), "minutes": i("minutes_now"), "weight": i("minutes"), "value": i("value"),
            "contract": o("contract_end"), "loan": o("loan_from"), "ca": i("ability"), "pa": i("potential"),
            "chars": [[round(float(x), 2) for x in row] for row in t[CHARS].to_numpy()]}
    used = sorted(t["league"].unique(), key=lambda k: -strengths[k])
    return {"demo": demo, "date": save["date"], "managed": save["managed"], "chars": CHARS, "lineup": P["lineup"],
            "cut": P["index_cut"], "clubs": clubs, "players": cols,
            "leagues": {k: {"name": leagues[k]["name"], "strength": strengths[k]} for k in used}}


def load(path):
    from .reader import read_save
    return payload(read_save(path, P["leagues"]), P["leagues"])
