"""Test the index against the game's hidden ability score, which the index never sees.

  python scripts/validate.py SAVE [SAVE ...] > docs/validation.json

Only averages are written; no player leaves the save. For every save:
  hit_*    share of a 25-man shortlist (26 or younger, weaker leagues) whose hidden ability is at least that of the
           club's weakest starter in the same position; "random" is that share among all eligible players
  edge_*   how far the top 10% are above the average hidden ability of their own league and position
  later    the same edge, measured today, for players the index picked two seasons ago
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parents[1]))
from recruit import core  # noqa: E402
from recruit.reader import read_save  # noqa: E402

K = ["league", "position"]


def one(path):
    L = core.P["leagues"]
    save = read_save(path, L)
    S = {k: v["strength"] for k, v in L.items()}
    s, season = core.score(save["rows"], save["people"], S, save["season"])
    s = s.join(save["people"][["age", "club_now", "ability"]], on="pid")
    s["rating_rank"] = s.groupby(core.GROUP)["match_rating"].rank(pct=True)
    last = lambda y: s[(s["season"] == y) & s["ability"].notna()].sort_values("minutes").drop_duplicates("pid", keep="last").copy()
    u = last(season)

    def edge(d, c):
        x = d["ability"] - d.groupby(K)["ability"].transform("mean")
        return round(float(x[d.groupby(K)[c].rank(pct=True) >= 0.9].mean()), 1)
    out = {"date": save["date"], "players": len(u), "leagues": int(u["league"].nunique()), "edge_index": edge(u, "index_raw"), "edge_rating": edge(u, "match_rating")}
    old = last(season - 2)
    out["later"] = edge(old, "index_raw") if len(old) > 1500 else None
    out["fit_index"], out["fit_rating"] = (round(float(np.mean([x[c].corr(x["ability"], "spearman") for _, x in u.groupby(K) if len(x) >= 15])), 2) for c in ("index_raw", "match_rating"))
    club = save["managed"][0]
    k = u[u["club_now"] == club].sort_values("minutes", ascending=False)
    if len(k) < 10:
        return out
    xi = pd.concat([k[k["position"] == p].head(n) for p, n in core.P["lineup"]])
    weak, low = xi.groupby("position")["level"].min(), xi.groupby("position")["ability"].min()
    lg = s[s["club"] == club].sort_values("season")["league"].iloc[-1]
    prev = s[(s["club"] == club) & (s["season"] == season - 1)]["level"]
    gate = float((prev if len(prev) else k["level"]).quantile(0.25))
    t = u[(u["club_now"] != club) & (u["strength"] < S[lg])].copy()
    t["need"] = t["level"] - t["position"].map(weak).fillna(gate)
    t["better"] = t["ability"] >= t["position"].map(low)

    def hit(cut, rank):
        a = t[(t[cut] >= 0.9) & (t["level"] >= gate)]
        a = a.assign(o=a[rank].rank(pct=True) + a["need"].rank(pct=True)).sort_values(["o", "level"], ascending=False)
        a = a[a["age"] <= 26].head(25)
        return round(float(a["better"].mean()), 3), len(a)
    (out["hit_index"], out["n_index"]), (out["hit_rating"], _) = hit("index", "index_raw"), hit("rating_rank", "rating_rank")
    out["hit_random"], out["club_league"] = round(float(t[t["age"] <= 26]["better"].mean()), 3), L[lg]["name"]
    return out


if __name__ == "__main__":
    if sys.argv[1] == "--one":
        print(json.dumps(one(sys.argv[2])))
    else:                                               # one process per save keeps memory flat
        res = [json.loads(subprocess.run([sys.executable, __file__, "--one", p], capture_output=True, text=True, check=True).stdout) for p in sys.argv[1:]]
        print(json.dumps(sorted(res, key=lambda r: r["date"]), indent=1, ensure_ascii=False))
