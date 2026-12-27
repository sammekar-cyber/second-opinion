"""Read the few tables the index needs from a Football Manager 26 save (read-only, via fmsave)."""
import pandas as pd

RAW = ["minutes", "average_rating", "goals", "expected_goals", "expected_assists", "shots_on_target",
       "clear_cut_chances_created", "key_passes", "passes_attempted", "passes_completed", "progressive_passes",
       "crosses_attempted", "dribbles", "fouls_against", "fouls_made", "yellow_cards", "red_cards",
       "tackles_attempted", "tackles_completed", "possession_won", "possession_lost", "interceptions",
       "clearances", "blocks", "headers_won", "aerial_challenges_attempted"]
ROLES = {"CB": ["dc"], "FB": ["dl", "dr", "wbl", "wbr"], "CM": ["dm", "mc"], "AM": ["amc"],
         "W": ["ml", "mr", "aml", "amr"], "ST": ["stc"]}


def _rows(table, extra=()):
    """League rows of senior teams, as a slim frame."""
    keep = ["player_uid", "player_name", "club_uid", "club_name", *extra, *RAW]
    out = {k: [] for k in keep}
    for r in table:
        if r.team_slot == 0 and r.minutes and getattr(r.kind, "value", r.kind) == "league":
            for k in keep:
                out[k].append(getattr(r, k))
    return pd.DataFrame(out).rename(columns={"player_uid": "pid", "player_name": "name", "club_uid": "club_id",
                                             "club_name": "club"})


def _league_of_reference(history, leagues):
    """Match the save's competition numbers to known leagues, and confirm each match by its clubs.

    A number counts only if at least half of that league's detected clubs are the expected ones, so a save on
    another database is refused league by league instead of being scored against the wrong strength.
    """
    first = history[history["season"] == history["season"].min()]
    ok = {}
    for code, info in leagues.items():
        clubs = first[first["ref"] == info["save_id"]].groupby("club_id").size()
        clubs = set(clubs[clubs >= 5].index)
        if clubs and len(clubs & set(info["club_ids"])) / len(clubs) >= 0.5:
            ok[info["save_id"]] = code
    return ok


def read_save(path, leagues):
    import fmsave

    with fmsave.open(path) as s:
        date = s.info.game_date
        history = _rows(s.player_season_history(), ("season_year", "competition_reference")).rename(
            columns={"season_year": "season", "competition_reference": "ref"})
        current = _rows(s.player_season_stats())
        tables = [(t.competition_id, [r.club_uid for r in t.rows if r.club_uid and r.team_slot in (0, None)])
                  for t in s.league_tables()]
        managed = [m.club_name for m in s.managed_clubs()]
        people = []
        for p in s.players():
            pos = {k: getattr(p.positions, k) or 0 for k in ("gk", "dl", "dc", "dr", "wbl", "wbr", "dm", "ml", "mc",
                                                             "mr", "aml", "amc", "amr", "stc")}
            role = max(ROLES, key=lambda r: max(pos[q] for q in ROLES[r]))
            c = p.contract
            people.append((p.uid, None if pos["gk"] >= 15 else role, p.age, p.club_name, p.transfer_value,
                           str(c.end) if c and c.end else None, c.loan_parent_club_name if c else None,
                           p.ability.current, p.ability.potential))
    season = date.year if date.month >= 7 else date.year - 1
    history = history[history["season"].between(season - 3, season - 1)]
    ref = _league_of_reference(history, leagues)
    history["league"] = history["ref"].map(ref)
    history = history[history["league"].notna()]
    now = {c: ref[i] for i, clubs in tables if i in ref for c in clubs}
    last = history[history["season"] == season - 1].groupby("club_id")["league"].agg(lambda x: x.mode()[0])
    current["season"], current["league"] = season, current["club_id"].map(now).fillna(current["club_id"].map(last))
    rows = pd.concat([history.drop(columns="ref"), current[current["league"].notna()]], ignore_index=True)
    people = pd.DataFrame(people, columns=["pid", "position", "age", "club_now", "value", "contract_end",
                                           "loan_from", "ability", "potential"]).drop_duplicates("pid").set_index("pid")
    return {"rows": rows, "people": people, "season": season, "date": str(date), "managed": managed}
