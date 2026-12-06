from dataclasses import dataclass
from typing import Any

import pandas as pd

from fm_scout.parsing import fold
from fm_scout.schema import ScoutError

MIN_COVERAGE = 0.5


@dataclass(frozen=True)
class Role:
    name: str
    positions: list[str]
    weights: dict[str, float]


# Rôles de FM (noms anglais lus dans la tactique) -> rôles de roles.yaml.
FM_ROLES: dict[str, list[str]] = {
    "goalkeeper": ["gardien"], "line-holding keeper": ["gardien"],
    "ball-playing goalkeeper": ["gardien_libero"], "sweeper keeper": ["gardien_libero"],
    "full-back": ["lateral_defensif"], "holding full-back": ["lateral_defensif"], "pressing full-back": ["lateral_defensif"],
    "wing-back": ["lateral_offensif"], "advanced wing-back": ["lateral_offensif"], "overlapping full-back": ["lateral_offensif"],
    "holding wing-back": ["lateral_offensif"], "pressing wing-back": ["lateral_offensif"],
    "inverted full-back": ["lateral_inverse"], "inverted wing-back": ["lateral_inverse"],
    "playmaking wing-back": ["lateral_inverse"],
    "centre-back": ["defenseur_central"], "covering centre-back": ["defenseur_central"],
    "stopping centre-back": ["defenseur_central"], "no-nonsense centre-back": ["defenseur_central"],
    "wide centre-back": ["defenseur_central"], "covering wide centre-back": ["defenseur_central"],
    "stopping wide centre-back": ["defenseur_central"],
    "ball-playing centre-back": ["defenseur_relanceur"], "advanced centre-back": ["defenseur_relanceur"],
    "libero": ["defenseur_relanceur"],
    "defensive midfielder": ["sentinelle"], "anchor": ["sentinelle"], "holding midfielder": ["sentinelle"],
    "dropping defensive midfielder": ["sentinelle"], "screening defensive midfielder": ["sentinelle"],
    "pressing defensive midfielder": ["sentinelle"], "half-back": ["sentinelle"], "wide covering midfielder": ["sentinelle"],
    "deep-lying playmaker": ["meneur_recule"], "regista": ["meneur_recule"],
    "central midfielder": ["box_to_box"], "box-to-box midfielder": ["box_to_box"], "box-to-box playmaker": ["box_to_box"],
    "pressing central midfielder": ["box_to_box"], "screening central midfielder": ["box_to_box"],
    "mezzala": ["mezzala"], "channel midfielder": ["mezzala"], "midfield playmaker": ["meneur_avance"],
    "advanced playmaker": ["meneur_avance"], "attacking midfielder": ["meneur_avance"], "free role": ["meneur_avance"],
    "trequartista": ["meneur_avance"], "shadow striker": ["attaquant_avance"],
    "winger": ["ailier"], "wide midfielder": ["ailier"], "wide playmaker": ["meneur_avance"], "tracking winger": ["ailier"],
    "inside forward": ["attaquant_interieur"], "inverted winger": ["attaquant_interieur"], "wide forward": ["attaquant_interieur"],
    "inside winger": ["attaquant_interieur"], "playmaking winger": ["ailier"],
    "target forward": ["avant_centre_pivot"], "target man": ["avant_centre_pivot"],
    "advanced forward": ["attaquant_avance"], "poacher": ["attaquant_avance"], "channel forward": ["attaquant_avance"],
    "centre forward": ["attaquant_avance", "avant_centre_pivot"], "complete forward": ["attaquant_avance", "avant_centre_pivot"],
    "deep-lying forward": ["avant_centre_pivot", "meneur_avance"], "false nine": ["meneur_avance", "attaquant_avance"],
    "pressing forward": ["attaquant_avance"], "tracking centre forward": ["attaquant_avance"],
}


def tactic_roles(names: list[str], position: str, roles: dict[str, "Role"]) -> list["Role"]:
    """Rôles de roles.yaml correspondant aux rôles FM d'une place (avec et sans ballon), sans doublon."""
    found: list[Role] = []
    for name in names:
        for key in FM_ROLES.get(name.strip().lower(), []):
            role = roles.get(key)
            if role and position in role.positions and role not in found:
                found.append(role)
    return found


def mean_role_scores(players: pd.DataFrame, roles: list[Role]) -> pd.DataFrame:
    """Score moyen sur plusieurs rôles (ceux d'une place de la tactique) ; role = le premier."""
    parts = [role_scores(players, r) for r in roles]
    score = pd.concat([p["role_score"] for p in parts], axis=1).mean(axis=1, skipna=False)
    coverage = pd.concat([p["role_coverage"] for p in parts], axis=1).mean(axis=1)
    return pd.DataFrame({"role": roles[0].name, "role_score": score.round(1), "role_coverage": coverage.round(2)},
                        index=players.index)


def build_roles(raw: dict[str, Any]) -> dict[str, Role]:
    return {name: Role(name, r["positions"], r["weights"]) for name, r in raw.items()}


def get_role(roles: dict[str, Role], name: str) -> Role:
    key = fold(name).replace(" ", "_")
    if key not in roles:
        raise ScoutError(f"Rôle inconnu « {name} ». Disponibles : {', '.join(roles)}")
    return roles[key]


def best_role_scores(players: pd.DataFrame, roles: list[Role]) -> pd.DataFrame:
    """Pour chaque joueur, son meilleur rôle parmi ceux proposés (colonne role)."""
    best = pd.DataFrame({"role": None, "role_score": float("nan"), "role_coverage": float("nan")},
                        index=players.index).astype({"role": object})
    for role in roles:
        scores = role_scores(players, role)
        better = scores["role_score"].notna() & ~(best["role_score"] >= scores["role_score"])
        best.loc[better, ["role_score", "role_coverage"]] = scores[better]
        best.loc[better, "role"] = role.name
    return best


def role_scores(players: pd.DataFrame, role: Role) -> pd.DataFrame:
    """role_score 0-100 (NaN si trop peu d'attributs connus) et role_coverage 0-1."""
    weights = pd.Series(role.weights, dtype=float)
    values = players.reindex(columns=weights.index).astype(float)
    known = values.notna().mul(weights).sum(axis=1)
    coverage = known / weights.sum()
    mean = values.mul(weights).sum(axis=1) / known.where(known > 0)
    score = ((mean - 1) / 19 * 100).where(coverage >= MIN_COVERAGE)
    return pd.DataFrame({"role_score": score.round(1), "role_coverage": coverage.round(2)})
