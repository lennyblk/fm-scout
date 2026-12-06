"""Conseiller contrats : une offre (prolongation ou recrue) jugée d'après ton effectif. Déterministe."""
from typing import Any

import pandas as pd

from fm_scout.schema import Dataset, ScoutError
from fm_scout.scouting.recommend import DEFAULT_FORMATION, _scores, diagnose, place_roles
from fm_scout.scouting.roles import Role
from fm_scout.scouting.squad import my_squad

# Statuts de FM27 -> temps de jeu promis (0 espoir, 1 marginal ... 5 star).
STATUS_TIER = {
    "star_player": 5, "important_player": 4, "first_choice_goalkeeper": 4, "regular_starter": 3,
    "squad_player": 2, "impact_sub": 2, "cup_goalkeeper": 2, "fringe_player": 1, "emergency_backup": 1,
    "backup": 1, "breakthrough_prospect": 0, "future_prospect": 0, "youngster": 0,
}
ROLE_TIER = {"titulaire": 3, "doublure": 2, "remplaçant": 1}
FAIR_CA_GAP = 8        # joueurs de niveau comparable : CA à ±8
FAIR_MIN_PEERS = 3


def _ideal_years(age: int, growth: float) -> tuple[int, int]:
    if age <= 23:
        return (4, 5) if growth >= 10 else (3, 5)
    if age <= 28:
        return (3, 4)
    if age <= 30:
        return (2, 3)
    return (1, 2)


def fair_wage(squad: pd.DataFrame, ca: float | None, exclude: str | None = None) -> tuple[float | None, int]:
    """Salaire médian de ton effectif pour ce niveau (CA proche), et le nombre de joueurs comparés."""
    pool = squad[(squad["player_id"] != exclude) & squad["wage_max"].notna()]
    if ca is None or pd.isna(ca) or "ca" not in pool or pool.empty:
        return (None, 0)
    close = pool[(pool["ca"] - ca).abs() <= FAIR_CA_GAP]
    if len(close) < FAIR_MIN_PEERS:
        close = pool.assign(gap=(pool["ca"] - ca).abs()).nsmallest(5, "gap")
    return (float(close["wage_max"].median()), len(close))


def expected_role(data: Dataset, roles: dict[str, Role], settings: dict[str, Any], row: pd.Series) -> dict[str, Any]:
    """Place qu'il aurait dans ton XI : titulaire, doublure ou remplaçant, à son meilleur poste."""
    pid = row["player_id"]
    places = diagnose(data, roles, settings, 0)
    for need in places:  # déjà dans ton plan
        for kind, key in (("titulaire", "starter"), ("doublure", "backup")):
            if need[key] and need[key]["player_id"] == pid:
                return {"role": kind, "position": need["position"], "roles": need["roles"],
                        "score": need[key]["score"], "reference": need["reference"], "in_plan": True}
    formation = data.formation or DEFAULT_FORMATION
    best: dict[str, Any] | None = None
    one = row.to_frame().T
    for position, place in zip(formation, place_roles(data, roles)):
        if position not in (row.get("positions") or []):
            continue
        score = _scores(one, position, roles, place)["role_score"].iloc[0]
        if pd.isna(score):
            continue
        need = next(n for n in places if n["position"] == position and n["roles"] == place)
        first = need["best"]["score"] if need["best"] else None
        second = need["second"]["score"] if need["second"] else None
        kind = ("titulaire" if first is None or score > first
                else "doublure" if second is None or score > second else "remplaçant")
        option = {"role": kind, "position": position, "roles": place, "score": float(score),
                  "reference": need["reference"], "in_plan": False,
                  "versus": (need["best"] or {}).get("name") if kind != "titulaire" or first is not None else None}
        if best is None or (ROLE_TIER[kind], score) > (ROLE_TIER[best["role"]], best["score"]):
            best = option
    return best or {"role": "remplaçant", "position": None, "roles": [], "score": None, "reference": None, "in_plan": False}


def evaluate_offer(data: Dataset, roles: dict[str, Role], settings: dict[str, Any], player_id: str, *,
                   wage: float, years: int, status: str | None = None, clause: float | None = None,
                   bonus: float | None = None) -> dict[str, Any]:
    rows = data.players[data.players["player_id"] == str(player_id)]
    if rows.empty:
        raise ScoutError("Joueur introuvable dans la save.")
    if wage <= 0 or not 1 <= years <= 6:
        raise ScoutError("Salaire ou durée invalide.")
    row = rows.iloc[0]
    squad = my_squad(data)
    renewal = row["club"] == data.my_club
    current = float(row["wage_max"]) if renewal and pd.notna(row.get("wage_max")) else 0.0
    age = int(row["age"]) if pd.notna(row.get("age")) else 25
    ca = float(row["ca"]) if "ca" in row and pd.notna(row.get("ca")) else None
    pa = float(row["pa"]) if "pa" in row and pd.notna(row.get("pa")) else None
    growth = max(0.0, (pa or 0) - (ca or 0))
    value = float(row["value_max"]) if pd.notna(row.get("value_max")) else None

    level = None if ca is None else ca + (0.4 * min(growth, 25) if age <= 23 else 0)  # prime au potentiel des jeunes
    fair, compared = fair_wage(squad, level, exclude=row["player_id"])
    others = squad[squad["player_id"] != row["player_id"]]["wage_max"].dropna()
    rank = int((others > wage).sum()) + 1
    room = None
    if data.budget and data.budget.wage_budget_weekly is not None and data.budget.wage_payroll_weekly is not None:
        room = data.budget.wage_budget_weekly - data.budget.wage_payroll_weekly
    after = None if room is None else room - (wage - current)
    role = expected_role(data, roles, settings, row)
    low, high = _ideal_years(age, growth)

    points, good, bad = 0, [], []
    if fair:
        ratio = wage / fair
        if ratio <= 1.0:
            points += 2
            good.append(f"salaire dans la norme de ton effectif pour son niveau ({ratio:.0%} du salaire type)")
        elif ratio <= 1.2:
            points += 1
            good.append(f"salaire un peu au-dessus du salaire type ({ratio:.0%}), raisonnable")
        elif ratio <= 1.5:
            points -= 1
            bad.append(f"salaire élevé pour son niveau ({ratio:.0%} du salaire type de ton effectif)")
        else:
            points -= 3
            bad.append(f"salaire très au-dessus de son niveau ({ratio:.0%} du salaire type)")
    else:
        ratio = None
    if after is not None:
        if after < 0:
            points -= 4
            bad.append("dépasse ta marge salariale : le board refusera ou il faudra libérer de la masse")
        elif room and after < 0.1 * max(room, 1):
            points -= 1
            bad.append("consomme presque toute ta marge salariale")
    if rank <= 3 and role["role"] != "titulaire":
        points -= 2
        bad.append(f"{rank}e plus gros salaire de l'effectif sans être titulaire")
    if role["role"] == "titulaire":
        points += 1
        good.append("titulaire dans ton XI" + (" (plan d'effectif)" if role["in_plan"] else " : il serait devant ton titulaire actuel"))
    elif role["role"] == "remplaçant":
        points -= 1
        bad.append("peu de temps de jeu prévu : ni titulaire ni doublure dans ton XI")
    if status in STATUS_TIER:
        promised, expected = STATUS_TIER[status], ROLE_TIER[role["role"]]
        if promised and promised > expected + 1:
            points -= 1
            bad.append("statut promis au-dessus du temps de jeu prévu : il se plaindra s'il ne joue pas")
        elif promised == 0 and age > 21:
            bad.append("statut d'espoir à plus de 21 ans")
    if years > high:
        points -= 1
        bad.append(f"trop long pour {age} ans ({years} ans, conseillé {low} à {high})")
    elif years < low:
        if age <= 23 and growth >= 10:
            points -= 1
            bad.append(f"trop court pour un jeune à fort potentiel ({years} ans, conseillé {low} à {high})")
        else:
            good.append(f"durée courte, peu risquée ({years} ans)")
    else:
        good.append(f"durée adaptée à son âge ({years} ans)")
    if renewal and role["role"] == "titulaire" and pd.notna(row.get("contract_end")) and data.game_date:
        months = (pd.Timestamp(row["contract_end"]) - pd.Timestamp(data.game_date)).days / 30.4
        if months <= 12:
            points += 1
            good.append(f"titulaire en fin de contrat dans {months:.0f} mois : sinon il peut partir libre")
    if clause is not None and value and clause < value:
        points -= 1
        bad.append("clause libératoire sous sa valeur : il pourra partir pour moins qu'il ne vaut")

    verdict = ("signe" if points >= 2 else "correct" if points >= 0 else "négocie" if points >= -2 else "refuse")
    cap = fair * (1.35 if role["role"] == "titulaire" else 1.15) if fair else None
    if room is not None:
        cap = min(cap, current + room) if cap is not None else current + room
    total = wage * 52 * years + (bonus or 0)
    return {
        "player": {"player_id": row["player_id"], "name": row["name"], "age": age, "club": row["club"], "ca": ca, "pa": pa,
                   "positions": row.get("positions") or [], "value": value,
                   "current_wage": float(row["wage_max"]) if pd.notna(row.get("wage_max")) else None,
                   "contract_end": row["contract_end"].date().isoformat() if pd.notna(row.get("contract_end")) else None},
        "renewal": bool(renewal), "offer": {"wage": wage, "years": years, "status": status, "clause": clause, "bonus": bonus},
        "verdict": verdict, "points": points, "good": good, "bad": bad,
        "fair_wage": fair, "fair_compared": compared, "ratio": ratio, "rank": rank, "squad_size": len(others) + 1,
        "wage_room": room, "room_after": after, "raise": wage - current if renewal else None,
        "role": role, "ideal_years": [low, high], "total_cost": total,
        "suggested_wage": None if cap is None else round(max(cap, 0) / 100) * 100,
        "squad_wages": [{"player_id": r["player_id"], "name": r["name"], "wage": float(r["wage_max"])}
                        for _, r in squad[squad["player_id"] != row["player_id"]].dropna(subset=["wage_max"])
                        .sort_values("wage_max", ascending=False).iterrows()],
    }


def contract_overview(data: Dataset, roles: dict[str, Role], settings: dict[str, Any],
                      minutes: dict[str, int] | None = None) -> list[dict[str, Any]]:
    """Chaque contrat de ton effectif avec ses signaux : fin proche, trop payé, peu utilisé."""
    squad = my_squad(data)
    places = diagnose(data, roles, settings, 0)
    role_of: dict[str, str] = {}
    for need in places:
        for kind, key in (("titulaire", "starter"), ("doublure", "backup")):
            if need[key]:
                role_of.setdefault(need[key]["player_id"], kind)
    most = max((minutes or {}).values(), default=0)
    out = []
    for _, row in squad.iterrows():
        pid = row["player_id"]
        fair, _ = fair_wage(squad, row.get("ca"), exclude=pid)
        wage = float(row["wage_max"]) if pd.notna(row.get("wage_max")) else None
        ratio = wage / fair if wage and fair else None
        months = None
        if pd.notna(row.get("contract_end")) and data.game_date:
            months = (pd.Timestamp(row["contract_end"]) - pd.Timestamp(data.game_date)).days / 30.4
        role = role_of.get(pid, "remplaçant")
        played = (minutes or {}).get(pid)
        share = played / most if played is not None and most else None
        flags = []
        if months is not None and months <= 12:
            flags.append("prolonger" if role == "titulaire" else "fin de contrat")
        if ratio and ratio > 1.4 and role != "titulaire":
            flags.append("trop payé")
        if share is not None and share < 0.25 and role == "remplaçant" and (row.get("age") or 0) >= 22:
            flags.append("peu utilisé")
        if share is not None and share < 0.25 and (row.get("age") or 99) <= 21:
            flags.append("à prêter")
        out.append({"player_id": pid, "name": row["name"], "age": None if pd.isna(row.get("age")) else int(row["age"]),
                    "positions": row.get("positions") or [], "wage": wage, "fair_wage": fair, "ratio": ratio,
                    "contract_end": row["contract_end"].date().isoformat() if pd.notna(row.get("contract_end")) else None,
                    "months_left": months, "role": role, "minutes": played, "minutes_share": share,
                    "value": None if pd.isna(row.get("value_max")) else float(row["value_max"]),
                    "ca": None if pd.isna(row.get("ca")) else float(row["ca"]), "flags": flags})
    return sorted(out, key=lambda r: -(r["wage"] or 0))
