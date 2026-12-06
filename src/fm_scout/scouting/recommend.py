"""Diagnostic du plan d'effectif, puis recrues possibles. Entièrement déterministe."""
from itertools import product
from typing import Any

import pandas as pd

from fm_scout.schema import Dataset, ScoutError
from fm_scout.scouting.lineup import assign
from fm_scout.scouting.roles import Role, best_role_scores, mean_role_scores, tactic_roles
from fm_scout.scouting.search import add_fee, to_record
from fm_scout.scouting.squad import my_squad

# Sans tactique lisible : 4-2-3-1.
DEFAULT_FORMATION = ["GK", "DR", "DC", "DC", "DL", "DM", "DM", "AMR", "AMC", "AML", "ST"]
# Un rang de plus dans le plan coûte plus que tout écart de score (0-100).
RANK_WEIGHT = 1000.0


def _can_play(players: pd.DataFrame, position: str) -> pd.Series:
    return pd.Series([isinstance(p, list) and position in p for p in players["positions"]],
                     index=players.index, dtype=bool)


def growth_bonus(players: pd.DataFrame, settings: dict[str, Any]) -> pd.Series:
    """Points de score ajoutés par le potentiel restant ; 0 si la CA/PA n'est pas connue."""
    if not {"ca", "pa", "age"} <= set(players.columns):
        return pd.Series(0.0, index=players.index)
    span = settings["growth_zero_age"] - settings["growth_full_age"]
    young = ((settings["growth_zero_age"] - players["age"]) / span).clip(0, 1)
    return ((players["pa"] - players["ca"]).clip(lower=0) * young * settings["growth_weight"]).fillna(0.0)


def _scores(players: pd.DataFrame, position: str, roles: dict[str, Role], place: list[str] | None = None) -> pd.DataFrame:
    """Note au poste. place = rôles de la place dans ta tactique : moyenne de ces rôles ;
    sinon (rôle inconnu) meilleur rôle du joueur au poste."""
    if place:
        return mean_role_scores(players, [roles[r] for r in place])
    return best_role_scores(players, [r for r in roles.values() if position in r.positions])


def place_roles(data: Dataset, roles: dict[str, Role]) -> list[list[str]]:
    """Pour chaque place de la tactique, ses rôles de roles.yaml (vide si inconnus)."""
    formation = data.formation or DEFAULT_FORMATION
    raw = data.tactic_roles if data.tactic_roles and len(data.tactic_roles) == len(formation) else [[]] * len(formation)
    return [[r.name for r in tactic_roles(names, position, roles)] for names, position in zip(raw, formation)]


def _plan_ids(plan: dict[str, list[list[str]]]) -> set[str]:
    return {pid for cases in plan.values() for case in cases for pid in case}


def _planned(data: Dataset, season: int) -> tuple[pd.DataFrame, dict[str, list[list[str]]] | None]:
    """Joueurs comptant pour la saison, et les cases du plan par poste si un plan existe."""
    plan = data.plan.get(season) if data.plan else None
    if not plan or not _plan_ids(plan):
        return my_squad(data), None
    squad = data.players[data.players["player_id"].isin(_plan_ids(plan))]
    return squad, plan


def _cases_used(cases: int, places: int) -> list[int]:
    """Cases d'un poste occupées par ses places dans la tactique, comme dans FM :
    trio droite/axe/gauche (DC, MDC, MC, MOC, BU) -> 1 place = axe, 2 = droite + gauche."""
    if cases == 3 and places == 1:
        return [1]
    if cases == 3 and places == 2:
        return [0, 2]
    return [min(k, cases - 1) for k in range(places)]


def club_levels(data: Dataset, settings: dict[str, Any]) -> tuple[pd.Series, str]:
    """Valeur de chaque club servant à choisir la référence, et sa nature (« level » ou « reputation »)."""
    df = data.players[data.players["club"] != ""]
    if settings.get("peer_by", "level") == "level" and "ca" in df and df["ca"].notna().any():
        size = settings.get("peer_level_players", 11)
        return df.groupby("club")["ca"].apply(lambda s: s.dropna().nlargest(size).mean()), "level"
    if "club_reputation" in df:
        return df.groupby("club")["club_reputation"].first(), "reputation"
    return pd.Series(dtype=float), "reputation"


def peer_clubs(data: Dataset, settings: dict[str, Any]) -> list[str]:
    """Clubs servant de référence : ceux dont l'effectif a le niveau le plus proche du mien
    (CA moyenne des `peer_level_players` meilleurs), ou la réputation si `peer_by: reputation`
    ou si la CA est inconnue."""
    values, _ = club_levels(data, settings)
    if data.my_club not in values or pd.isna(values[data.my_club]):
        return []
    mine = values[data.my_club]
    return list((values.drop(data.my_club) - mine).abs().dropna().sort_values(kind="stable").index[:settings["peer_clubs"]])


def _reference(data: Dataset, position: str, roles: dict[str, Role], starters: int, peers: list[str],
               place: list[str] | None = None) -> float | None:
    """Niveau médian, dans les clubs de référence, de leur(s) meilleur(s) joueur(s) à ce poste."""
    df = data.players
    pool = df[df["club"].isin(peers) & _can_play(df, position)]
    if pool.empty:
        return None
    scores = _scores(pool, position, roles, place)["role_score"]
    best = [g.dropna().nlargest(starters).mean() for _, g in scores.groupby(pool["club"])]
    value = pd.Series(best, dtype=float).median()
    return None if pd.isna(value) else float(value)


def _summary(row: pd.Series, score: float | None, growth: float) -> dict[str, Any] | None:
    if score is None:
        return None
    end = row.get("contract_end")
    return {"player_id": row["player_id"], "name": row["name"],
            "age": None if pd.isna(row.get("age")) else int(row["age"]), "score": round(score, 1), "growth": round(growth, 1),
            "contract_end": None if end is None or pd.isna(end) else end.date().isoformat(),
            "ca": None if pd.isna(row.get("ca")) else float(row["ca"])}


def diagnose(data: Dataset, roles: dict[str, Role], settings: dict[str, Any], season: int) -> list[dict[str, Any]]:
    """Une ligne par place de la tactique, de la plus à la moins prioritaire."""
    squad, plan = _planned(data, season)
    if squad.empty:
        raise ScoutError("Aucun joueur dans le plan d'effectif pour cette saison.")
    formation = data.formation or DEFAULT_FORMATION
    places = place_roles(data, roles)
    keys = [(p, tuple(r)) for p, r in zip(formation, places)]  # même poste et mêmes rôles = même note
    scores = {k: _scores(squad, k[0], roles, list(k[1]))["role_score"] for k in set(keys)}
    # Ordre de chaque place : sa case du plan (1er = titulaire voulu), sinon tout joueur du poste.
    orders: list[list[str] | None] = [None] * len(formation)
    if plan is not None:
        for position in set(formation):
            places = [k for k, p in enumerate(formation) if p == position]
            cases = plan.get(position) or [[]]
            for k, c in zip(places, _cases_used(len(cases), len(places))):
                orders[k] = cases[c]
    # Avec un plan, l'ordre du plan prime ; le score ne départage que les égalités.
    matrix: list[list[float | None]] = []
    choice: list[list[float | None]] = []
    for position, key, order in zip(formation, keys, orders):
        if order is None:
            ranks = [0 if ok else None for ok in _can_play(squad, position)]
        else:
            rank = {pid: r for r, pid in enumerate(order)}
            ranks = [rank.get(pid) for pid in squad["player_id"]]
        row = [float(s) if r is not None and pd.notna(s) else None for s, r in zip(scores[key], ranks)]
        matrix.append(row)
        choice.append([None if s is None else s - RANK_WEIGHT * r for s, r in zip(row, ranks)])
    starters = assign(choice)
    taken = {i for i in starters if i is not None}
    backups = assign([[None if j in taken else s for j, s in enumerate(row)] for row in choice])
    # Avec un plan, la doublure est le suivant de la case, même s'il est aussi doublure ailleurs (comme dans FM).
    for k, (order, row) in enumerate(zip(orders, choice)):
        if order is not None:
            free = [(s, j) for j, s in enumerate(row) if s is not None and j not in taken]
            backups[k] = max(free)[1] if free else None

    weights = settings["weights"]
    # Le potentiel n'aide que les saisons à venir.
    growth = growth_bonus(squad, settings) * (1.0 if season else 0.0)
    peers = peer_clubs(data, settings)
    references = {k: _reference(data, k[0], roles, keys.count(k), peers, list(k[1])) for k in set(keys)}
    result = []
    for position, key, row, i, j in zip(formation, keys, matrix, starters, backups):
        reference = references[key]
        starter = _summary(squad.iloc[i], row[i], float(growth.iloc[i])) if i is not None else None
        backup = _summary(squad.iloc[j], row[j], float(growth.iloc[j])) if j is not None else None
        points, reasons = 0.0, []
        # Doublure meilleure : on conseille d'inverser, et le poste est jugé avec elle en titulaire.
        # starter/backup restent dans l'ordre de ton plan ; best/second servent au jugement.
        swap = bool(starter and backup and backup["score"] + backup["growth"]
                    >= starter["score"] + starter["growth"] + settings["swap_margin"])
        planned_starter, planned_backup = starter, backup
        if swap:
            reasons.append(f"{backup['name']} ({backup['score']}) meilleur que {starter['name']} "
                           f"({starter['score']}) : inverse-les dans le plan")
            starter, backup = backup, starter

        def add(value: float, reason: str) -> None:
            nonlocal points
            points += value
            reasons.append(reason)
        if starter is None:
            add(weights["no_starter"], "aucun titulaire")
        else:
            gap = 0.0 if reference is None else reference - starter["score"] - starter["growth"]
            if gap > 0:
                note = f" (potentiel compté : +{starter['growth']})" if starter["growth"] else ""
                add(gap * weights["starter_gap"], f"titulaire {gap:.1f} points sous la référence{note}")
            if starter["age"] is not None and starter["age"] >= settings["aging_age"]:
                add(weights["starter_aging"], f"titulaire âgé de {starter['age']} ans")
            if data.game_date and starter["contract_end"]:
                last = pd.Timestamp(data.game_date) + pd.DateOffset(months=13)
                if pd.Timestamp(starter["contract_end"]) <= last:
                    add(weights["starter_expiring"], f"contrat du titulaire jusqu'au {starter['contract_end']}")
        if backup is None:
            add(weights["no_backup"], "pas de doublure")
        elif reference is not None:
            gap = reference - settings["backup_tolerance"] - backup["score"] - backup["growth"]
            if gap > 0:
                add(gap * weights["backup_gap"], f"doublure faible ({backup['score']})")
        result.append({"position": position, "roles": list(key[1]), "priority": round(points, 1), "reasons": reasons, "swap": swap,
                       "starter": planned_starter, "backup": planned_backup, "best": starter, "second": backup,
                       "reference": None if reference is None else round(reference, 1)})
    return sorted(result, key=lambda r: -r["priority"])


def _candidates(data: Dataset, roles: dict[str, Role], settings: dict[str, Any], need: dict[str, Any],
                budget: float, squad_ids: set[str], max_wage: float | None, strict: bool) -> list[dict[str, Any]]:
    df = data.players
    df = df[_can_play(df, need["position"]) & ~df["player_id"].isin(squad_ids)]
    df = df[(df["club"] != data.my_club) & (df["age"] <= settings["max_age"])]
    if "loan_from_me" in df:
        df = df[~df["loan_from_me"].eq(True) & ~df["on_loan"].eq(True)]
    if "club_reputation" in df:
        mine = data.players.loc[data.players["club"] == data.my_club, "club_reputation"].median()
        df = df[df["club_reputation"] <= mine + settings["reputation_margin"]]
    if max_wage is not None:
        df = df[df["wage_max"] <= max_wage]  # salaire inconnu : écarté
    df = add_fee(df)
    df["planned_fee"] = df["fee_max"] * settings["fee_margin"]
    df = df[df["planned_fee"] <= budget]
    df = df.join(_scores(df, need["position"], roles, need.get("roles")))
    # strict : mieux que le titulaire ; sinon mieux que la doublure.
    holder = need["best"] if strict else need["second"]
    floor = holder["score"] + settings["min_upgrade"] if holder else (need["reference"] or 0) - (
        0 if strict else settings["backup_tolerance"])
    if "ca" in df:
        # Note de rôle flatteuse mais niveau réel trop bas : écarté, sauf espoir au potentiel suffisant.
        level = holder["ca"] if holder and holder.get("ca") is not None else my_squad(data)["ca"].median()
        if pd.notna(level):
            prospect = (df["pa"] >= level) & (df["age"] < settings["growth_zero_age"])
            df = df[(df["ca"] >= level - settings["ca_tolerance"]) | prospect]
    df["growth"] = growth_bonus(df, settings)
    df["rank"] = df["role_score"] + df["growth"]
    df = df[(df["rank"] >= floor) & (df["role_score"] >= floor - settings["prospect_tolerance"])]
    df = df.sort_values(["rank", "planned_fee"], ascending=[False, True], kind="stable")
    records = []
    for _, row in df.head(settings["candidates"]).iterrows():
        record = to_record(row)
        record["planned_fee"] = round(float(row["planned_fee"]))
        record["upgrade"] = round(float(row["role_score"]) - (holder["score"] if holder else 0), 1) if holder else None
        record["growth"] = round(float(row["growth"]), 1)
        record["for"] = "titulaire" if strict else "doublure"
        keys = dict.fromkeys(a for r in (need.get("roles") or [row["role"]]) for a in roles[r].weights)
        record["attributes"] = {a: float(row[a]) for a in keys if a in row and pd.notna(row[a])}
        records.append(record)
    return records


def _best_plan(needs: list[dict[str, Any]], budget: float, room: float | None) -> None:
    """Choisit au plus une recrue par besoin : gain (niveau + potentiel) total maximal sans dépasser le budget ni les salaires."""
    best: tuple[float, float] = (-1.0, 0.0)
    for combo in product(*[[None, *n["candidates"]] for n in needs]):
        picks = [c for c in combo if c]
        cost = sum(c["planned_fee"] for c in picks)
        wages = sum(c["wage_max"] for c in picks)
        if (len({c["player_id"] for c in picks}) < len(picks) or cost > budget
                or (room is not None and wages > room)):
            continue
        # Une doublure compte moitié moins ; un poste vide vaut un gain forfaitaire de 10.
        gain = sum(((10.0 if c["upgrade"] is None else c["upgrade"]) + c["growth"])
                   * (1.0 if c["for"] == "titulaire" else 0.5) for c in picks)
        if (gain, -cost) > best:
            best = (gain, -cost)
            for need, c in zip(needs, combo):
                need["pick"] = c["player_id"] if c else None


def recommend(data: Dataset, roles: dict[str, Role], settings: dict[str, Any], *,
              season: int = 0, budget: float | None = None) -> dict[str, Any]:
    """season : 0 = en cours, 1 = prochaine, 2 = suivante."""
    missing = {"positions", "age", "club", "wage_max"} - set(data.players.columns)
    if missing or not data.my_club:
        raise ScoutError("Recommandations impossibles : données manquantes ("
                         f"{', '.join(sorted(missing)) or 'mon club'}). Utilisez la save.")
    budget_month = None
    if budget is None:
        budget = data.budget.transfer_remaining if data.budget else None
        budget_month = data.budget.month.isoformat() if data.budget and data.budget.month else None
    if budget is None:
        raise ScoutError("Budget inconnu : précisez --budget.")
    needs = diagnose(data, roles, settings, season)
    squad, plan = _planned(data, season)
    squad_ids = set(squad["player_id"])
    for future in (data.plan or {}).values():
        squad_ids |= _plan_ids(future)
    top = my_squad(data)["wage_max"].max()
    max_wage = None if pd.isna(top) else float(top) * settings["wage_factor"]
    room = None
    if data.budget and data.budget.wage_budget_weekly is not None and data.budget.wage_payroll_weekly is not None:
        room = max(0.0, data.budget.wage_budget_weekly - data.budget.wage_payroll_weekly)
        max_wage = room if max_wage is None else min(max_wage, room)

    targets = [n for n in needs if n["priority"] > 0][:settings["priorities"]]
    for need in targets:
        weak_starter = need["starter"] is None or any(r.startswith("titulaire") or "contrat" in r for r in need["reasons"])
        need["candidates"], need["pick"] = [], None
        for strict in ([True, False] if weak_starter else [False]):
            need["candidates"] = _candidates(data, roles, settings, need, budget, squad_ids, max_wage, strict)
            if need["candidates"]:
                break
    _best_plan(targets, budget, room)
    spent = sum(c["planned_fee"] for n in targets for c in n["candidates"] if c["player_id"] == n["pick"])
    return {"club": data.my_club, "season": season, "from_planner": plan is not None,
            "formation": data.formation or DEFAULT_FORMATION, "budget": round(budget), "budget_month": budget_month,
            "spent": round(spent), "wage_room": None if room is None else round(room),
            "needs": targets,
            "swaps": [n for n in needs if n["swap"]], "peers": peer_clubs(data, settings),
            "later": [n for n in needs if n["priority"] > 0 and n not in targets],
            "ok": [n for n in needs if n["priority"] <= 0]}
