from datetime import date

from pathlib import Path

import pandas as pd
import pytest

from fm_scout.config import load_config
from fm_scout.schema import Budget, Dataset, ScoutError
from fm_scout.scouting.contracts import contract_overview, evaluate_offer, fair_wage
from fm_scout.scouting.roles import Role

CONFIG = load_config(Path("absent.toml"))
ROLES = {"buteur": Role("buteur", ["ST"], {"finishing": 1}), "gardien": Role("gardien", ["GK"], {"reflexes": 1})}


def player(pid, club, pos, level, ca, wage, age=26, end=2027):
    return {"player_id": pid, "name": f"J{pid}", "club": club, "positions": [pos], "age": float(age),
            "finishing": float(level), "reflexes": float(level), "ca": float(ca), "pa": float(ca),
            "wage_min": wage, "wage_max": wage, "value_min": 5e6, "value_max": 5e6,
            "contract_end": pd.Timestamp(end, 6, 30), "club_reputation": 5000.0, "first_team": True}


@pytest.fixture
def data():
    rows = [player("g1", "Moi", "GK", 15, 140, 30e3), player("g2", "Moi", "GK", 12, 120, 10e3),
            player("s1", "Moi", "ST", 15, 140, 30e3, end=2026), player("s2", "Moi", "ST", 12, 120, 12e3),
            player("s3", "Moi", "ST", 9, 100, 60e3), player("x", "Autre", "ST", 17, 150, 20e3),
            player("m1", "Moi", "MC", 14, 138, 30e3), player("m2", "Moi", "MC", 14, 142, 30e3)]
    return Dataset(pd.DataFrame(rows), my_club="Moi", game_date=date(2025, 10, 1), formation=["GK", "ST"],
                   budget=Budget(None, 10e6, 200e3, 142e3))


def test_fair_wage_uses_players_of_same_level(data):
    squad = data.players[data.players["club"] == "Moi"]
    assert fair_wage(squad, 140, exclude="s1")[0] == 30e3


def test_reasonable_renewal_of_starter_is_good(data):
    r = evaluate_offer(data, ROLES, CONFIG.recommend, "s1", wage=32e3, years=3, status="important_player")
    assert r["role"]["role"] == "titulaire" and r["verdict"] == "signe"


def test_huge_wage_for_backup_is_refused(data):
    r = evaluate_offer(data, ROLES, CONFIG.recommend, "s2", wage=70e3, years=5, status="star_player")
    assert r["verdict"] == "refuse"
    assert any("marge salariale" in b for b in r["bad"])


def test_signing_better_player_would_start(data):
    r = evaluate_offer(data, ROLES, CONFIG.recommend, "x", wage=30e3, years=4)
    assert not r["renewal"] and r["role"]["role"] == "titulaire"


def test_invalid_offer(data):
    with pytest.raises(ScoutError):
        evaluate_offer(data, ROLES, CONFIG.recommend, "x", wage=0, years=3)


def test_overview_flags(data):
    rows = {r["player_id"]: r for r in contract_overview(data, ROLES, CONFIG.recommend, {"s3": 10, "s1": 900, "g1": 900})}
    assert "prolonger" in rows["s1"]["flags"]
    assert "trop payé" in rows["s3"]["flags"]
