"""Données prêtes à afficher pour l'interface web : JSON simple, inconnu = null."""
import math
from datetime import date, datetime
from typing import Any

import pandas as pd

from fm_scout.schema import Dataset, ScoutError
from fm_scout.scouting.recommend import DEFAULT_FORMATION, club_levels, diagnose, peer_clubs, place_roles, recommend
from fm_scout.scouting.roles import Role, role_scores
from fm_scout.scouting.contracts import contract_overview, evaluate_offer
from fm_scout.scouting.search import search_players
from fm_scout.scouting.squad import my_squad

ATTRIBUTE_GROUPS: dict[str, dict[str, str]] = {
    "technique": {
        "corners": "Corners", "crossing": "Centres", "dribbling": "Dribbles", "finishing": "Finition",
        "first_touch": "Contrôle de balle", "free_kick_taking": "Coups francs", "heading": "Jeu de tête",
        "long_shots": "Tirs de loin", "long_throws": "Longues touches", "marking": "Marquage",
        "passing": "Passes", "penalty_taking": "Penaltys", "tackling": "Tacles", "technique": "Technique",
    },
    "mental": {
        "aggression": "Agressivité", "anticipation": "Anticipation", "bravery": "Courage",
        "composure": "Sang-froid", "concentration": "Concentration", "decisions": "Décisions",
        "determination": "Détermination", "flair": "Inspiration", "leadership": "Influence",
        "off_the_ball": "Appels de balle", "positioning": "Placement", "teamwork": "Jeu collectif",
        "vision": "Vision du jeu", "work_rate": "Activité",
    },
    "physique": {
        "acceleration": "Accélération", "agility": "Agilité", "balance": "Équilibre",
        "jumping_reach": "Détente", "natural_fitness": "Condition physique", "pace": "Vitesse",
        "stamina": "Endurance", "strength": "Puissance",
    },
    "gardien": {
        "aerial_reach": "Jeu aérien", "command_of_area": "Commandement", "communication": "Communication",
        "eccentricity": "Excentricité", "handling": "Prise de balle", "kicking": "Dégagements",
        "one_on_ones": "Face-à-face", "punching": "Poings", "reflexes": "Réflexes",
        "rushing_out": "Sorties", "throwing": "Relances à la main",
    },
}
# Un gardien n'a en jeu que ces attributs techniques.
_GK_TECHNIQUE = ("first_touch", "free_kick_taking", "passing", "penalty_taking", "technique")
PERSONALITY = {"adaptability": "Adaptabilité", "ambition": "Ambition", "loyalty": "Loyauté",
               "pressure": "Pression", "professionalism": "Professionnalisme",
               "sportsmanship": "Fair-play", "temperament": "Tempérament", "controversy": "Controverse"}
# Ordre d'affichage des compétitions d'une saison.
_KINDS = ("overall", "league", "cup", "continental", "international", "non_competitive")


def clean(value: Any) -> Any:
    """Convertit pandas/numpy en JSON ; NaN et NaT deviennent null."""
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if value is None or value is pd.NaT:
        return None
    if isinstance(value, pd.Timestamp):
        return value.date().isoformat()
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        value = value.item()
    if isinstance(value, float):
        return None if math.isnan(value) else round(value, 2)
    return value


def _row(data: Dataset, player_id: str) -> pd.Series:
    match = data.players[data.players["player_id"] == str(player_id)]
    if match.empty:
        raise ScoutError(f"Joueur introuvable : {player_id}")
    return match.iloc[0]


def identity(data: Dataset, player_id: str, row: pd.Series | None = None) -> dict[str, Any]:
    """Ce qu'il faut pour afficher un joueur en une ligne : nom, club, logo, drapeau."""
    row = _row(data, player_id) if row is None else row
    profile = data.details.profiles.get(str(player_id), {}) if data.details else {}
    return {"id": str(player_id), "name": row["name"], "age": row.get("age"), "club": row.get("club"),
            "club_id": profile.get("club_id"), "nation": profile.get("nation"),
            "positions": row.get("positions") or [], "ca": row.get("ca"), "pa": row.get("pa")}


def _best_role(row_df: pd.DataFrame, roles: dict[str, Role], positions: list[str]) -> tuple[str | None, float | None]:
    best: tuple[str | None, float | None] = (None, None)
    for role in roles.values():
        if set(role.positions) & set(positions):
            score = role_scores(row_df, role)["role_score"].iloc[0]
            if pd.notna(score) and (best[1] is None or score > best[1]):
                best = (role.name, float(score))
    return best


def _season_totals(data: Dataset, ids: set[str]) -> dict[str, dict[str, Any]]:
    if not data.details or data.details.stats.empty:
        return {}
    stats = data.details.stats
    overall = stats[(stats["kind"] == "overall") & stats["player_id"].isin(ids)]
    out = {}
    for pid, group in overall.groupby("player_id"):
        apps = int(group["starts"].sum() + group["substitute_appearances"].sum())
        minutes = group["minutes"].sum()
        rated = group["average_rating"].dropna()
        out[pid] = {"apps": apps, "goals": int(group["goals"].sum()), "assists": int(group["assists"].sum()),
                    "minutes": int(minutes), "rating": float(rated.mean()) if not rated.empty else None}
    return out


def status(data: Dataset | None) -> dict[str, Any]:
    if data is None:
        return {}
    budget = data.budget
    room = None
    if budget and budget.wage_budget_weekly is not None and budget.wage_payroll_weekly is not None:
        room = max(0.0, budget.wage_budget_weekly - budget.wage_payroll_weekly)
    return clean({
        "club": data.my_club, "club_id": data.details.my_club_id if data.details else None,
        "game_date": data.game_date, "currency": data.currency,
        "budget": budget.transfer_remaining if budget else None,
        "budget_month": budget.month if budget else None,
        "wage_room": room, "wage_budget": budget.wage_budget_weekly if budget else None,
        "formation": data.formation or DEFAULT_FORMATION, "warnings": data.warnings,
    })


def squad_view(data: Dataset, roles: dict[str, Role], settings: dict[str, Any]) -> dict[str, Any]:
    squad = my_squad(data)
    ids = set(squad["player_id"])
    totals = _season_totals(data, ids)
    players = []
    for _, row in squad.iterrows():
        pid = row["player_id"]
        profile = data.details.profiles.get(pid, {}) if data.details else {}
        natural = profile.get("natural") or row.get("positions") or []
        role, score = _best_role(row.to_frame().T, roles, natural)
        players.append({
            **identity(data, pid, row), "natural": natural, "role": role, "role_score": score,
            "value": row.get("value_max"), "wage": row.get("wage_max"), "contract_end": row.get("contract_end"),
            "condition": profile.get("condition"), "sharpness": profile.get("sharpness"),
            "squad_status": profile.get("squad_status"), "on_loan": bool(row.get("on_loan")),
            "season": totals.get(pid),
        })
    players.sort(key=lambda p: (-(p["ca"] or 0)))
    try:
        lineup = diagnose(data, roles, settings, 0)
    except ScoutError:
        lineup = []
    formation = data.formation or DEFAULT_FORMATION
    # diagnose trie par priorité : on remet les places dans l'ordre de la tactique.
    slots: list[dict[str, Any] | None] = []
    remaining = list(lineup)
    for position, place in zip(formation, place_roles(data, roles)):
        match = next((n for n in remaining if n["position"] == position and n.get("roles", []) == place), None)
        if match:
            remaining.remove(match)
        slots.append(match)
    return clean({"players": players, "formation": formation, "lineup": [
        {"position": p, "starter": s and s["starter"], "backup": s and s["backup"],
         "reference": s and s["reference"], "roles": (s and s.get("roles")) or []} for p, s in zip(formation, slots)]})


def recommend_view(data: Dataset, roles: dict[str, Role], settings: dict[str, Any], *,
                   season: int = 0, budget: float | None = None) -> dict[str, Any]:
    return clean(_decorate_report(data, recommend(data, roles, settings, season=season, budget=budget)))


def _decorate(data: Dataset, player: dict[str, Any] | None) -> None:
    """Ajoute logo du club et drapeau à un joueur renvoyé par les outils."""
    if player and data.details:
        profile = data.details.profiles.get(str(player.get("player_id")), {})
        player["club_id"] = profile.get("club_id")
        player["nation"] = profile.get("nation")


def _decorate_report(data: Dataset, report: dict[str, Any]) -> dict[str, Any]:
    for group in ("needs", "later", "ok", "swaps"):
        for need in report.get(group, []):
            _decorate(data, need.get("starter"))
            _decorate(data, need.get("backup"))
            for candidate in need.get("candidates", []):
                _decorate(data, candidate)
    return report


def units_view(data: Dataset, roles: dict[str, Role], settings: dict[str, Any]) -> dict[str, Any]:
    """Unités et réglages de l'algorithme, avec les valeurs de la save."""
    levels, by = club_levels(data, settings)
    reputation = data.players.groupby("club")["club_reputation"].first() if "club_reputation" in data.players else {}
    club_id: dict[str, Any] = {}
    if data.details:
        for _, row in data.players[["player_id", "club"]].iterrows():
            if row["club"] not in club_id and (cid := data.details.profiles.get(row["player_id"], {}).get("club_id")):
                club_id[row["club"]] = cid

    def club(name: str) -> dict[str, Any]:
        return {"name": name, "club_id": club_id.get(name), "level": levels.get(name),
                "reputation": reputation.get(name) if len(reputation) else None}
    try:
        places = diagnose(data, roles, settings, 0)
    except ScoutError:
        places = []
    positions: dict[Any, dict[str, Any]] = {}
    for place in places:
        key = (place["position"], tuple(place.get("roles") or []))
        entry = positions.setdefault(key, {"position": place["position"], "roles": list(key[1]),
                                           "reference": place["reference"], "starters": []})
        if place["starter"]:
            entry["starters"].append(place["starter"])
    order = data.formation or DEFAULT_FORMATION
    keys = [k for k in settings if k not in ("weights",)]
    return clean({"by": by, "me": club(data.my_club), "peers": [club(n) for n in peer_clubs(data, settings)],
                  "positions": sorted(positions.values(), key=lambda p: order.index(p["position"]) if p["position"] in order else 99),
                  "settings": {k: settings[k] for k in keys}, "weights": settings["weights"]})


def contracts_view(data: Dataset, roles: dict[str, Role], settings: dict[str, Any]) -> dict[str, Any]:
    squad = my_squad(data)
    totals = _season_totals(data, set(squad["player_id"]))
    rows = contract_overview(data, roles, settings, {pid: t["minutes"] for pid, t in totals.items()})
    room = None
    if data.budget and data.budget.wage_budget_weekly is not None and data.budget.wage_payroll_weekly is not None:
        room = data.budget.wage_budget_weekly - data.budget.wage_payroll_weekly
    for r in rows:
        r.update(identity(data, r["player_id"]))
    return clean({"players": rows, "wage_room": room,
                  "wage_budget": data.budget.wage_budget_weekly if data.budget else None,
                  "payroll": data.budget.wage_payroll_weekly if data.budget else None})


def offer_view(data: Dataset, roles: dict[str, Role], settings: dict[str, Any], player_id: str,
               **offer: Any) -> dict[str, Any]:
    result = evaluate_offer(data, roles, settings, player_id, **offer)
    result["player"].update(identity(data, player_id))
    return clean(result)


def find_view(data: Dataset, query: str, limit: int = 12) -> list[dict[str, Any]]:
    """Joueurs dont le nom contient la recherche (accents ignorés), les tiens d'abord."""
    from fm_scout.parsing import fold
    q = fold(query).strip()
    if len(q) < 2:
        return []
    df = data.players
    names = df["name"].map(lambda n: fold(n) if isinstance(n, str) else "")
    hits = df[names.str.contains(q, regex=False)].copy()
    hits["mine"] = hits["club"] == data.my_club
    hits = hits.sort_values(["mine", "ca"] if "ca" in hits else ["mine"], ascending=False).head(limit)
    return clean([{**identity(data, r["player_id"], r), "mine": bool(r["mine"]),
                   "wage": r.get("wage_max")} for _, r in hits.iterrows()])


def search_view(data: Dataset, roles: dict[str, Role], **filters: Any) -> dict[str, Any]:
    result = search_players(data, roles, **filters).to_dict()
    profiles = data.details.profiles if data.details else {}
    for player in result["players"]:
        profile = profiles.get(str(player["player_id"]), {})
        player["club_id"] = profile.get("club_id")
        player["nation"] = profile.get("nation")
    return clean(result)


def player_view(data: Dataset, roles: dict[str, Role], player_id: str) -> dict[str, Any]:
    row = _row(data, player_id)
    pid = str(player_id)
    profile = data.details.profiles.get(pid, {}) if data.details else {}
    frame = row.to_frame().T
    natural = profile.get("natural") or row.get("positions") or []
    keeper = "GK" in (row.get("positions") or [])

    groups = {}
    for group in ("gardien", "technique", "mental", "physique") if keeper else ("technique", "mental", "physique"):
        labels = ATTRIBUTE_GROUPS[group]
        keys = [k for k in labels if not (keeper and group == "technique" and k not in _GK_TECHNIQUE)]
        groups[group] = [{"key": k, "label": labels[k], "value": row.get(k)} for k in keys]

    role_list = []
    for role in roles.values():
        if set(role.positions) & set(row.get("positions") or []):
            score = role_scores(frame, role)["role_score"].iloc[0]
            if pd.notna(score):
                role_list.append({"role": role.name, "positions": role.positions, "score": float(score),
                                  "weights": role.weights})
    role_list.sort(key=lambda r: -r["score"])

    stats, history, injuries = [], [], []
    if data.details:
        current = data.details.stats[data.details.stats["player_id"] == pid]
        for kind in _KINDS:
            for _, s in current[current["kind"] == kind].iterrows():
                if s["starts"] + s["substitute_appearances"] > 0 or kind == "overall":
                    stats.append(s.drop("player_id").to_dict())
        past = data.details.history[data.details.history["player_id"] == pid]
        past = past[past["kind"].isin(["league", "cup", "continental", "international"])]
        for (year, club, club_id), g in past.groupby(["season_year", "club", "club_id"], dropna=False, sort=True):
            apps = int(g["starts"].sum() + g["substitute_appearances"].sum())
            if not apps:
                continue
            rated = g[g["average_rating"].notna()]
            weights = rated["starts"] + rated["substitute_appearances"]
            rating = float((rated["average_rating"] * weights).sum() / weights.sum()) if weights.sum() else None
            history.append({"season": int(year), "club": club, "club_id": club_id, "apps": apps,
                            "goals": int(g["goals"].sum()), "assists": int(g["assists"].sum()),
                            "minutes": int(g["minutes"].sum()), "rating": rating})
        hurt = data.details.injuries[data.details.injuries["player_id"] == pid]
        injuries = hurt.sort_values("date", ascending=False).drop(columns="player_id").to_dict("records")

    return clean({
        **identity(data, pid, row),
        "birth_date": row.get("birth_date"), "natural": natural,
        "accomplished": profile.get("accomplished") or [],
        "position_ratings": profile.get("position_ratings"),
        "height": profile.get("height"), "left_foot": profile.get("left_foot"),
        "right_foot": profile.get("right_foot"), "nations2": profile.get("nations2") or [],
        "value": row.get("value_max"), "wage": row.get("wage_max"),
        "contract_end": row.get("contract_end"), "contract_start": profile.get("contract_start"),
        "joined": profile.get("joined"), "squad_status": profile.get("squad_status"),
        "release_clauses": profile.get("release_clauses") or [],
        "on_loan": bool(row.get("on_loan")), "loan_parent": profile.get("loan_parent"),
        "loan_parent_id": profile.get("loan_parent_id"), "loan_end": profile.get("loan_end"),
        "home_grown": profile.get("home_grown") or [],
        "condition": profile.get("condition"), "sharpness": profile.get("sharpness"),
        "reputation": profile.get("reputation"), "club_reputation": row.get("club_reputation"),
        "personality": [{"key": k, "label": PERSONALITY.get(k, k), "value": v}
                        for k, v in (profile.get("personality") or {}).items()],
        "attributes": groups, "roles": role_list, "is_mine": row.get("club") == data.my_club,
        "stats": stats, "history": history, "injuries": injuries[:12],
        "game_date": data.game_date,
    })
