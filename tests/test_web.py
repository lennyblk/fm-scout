from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from fm_scout.config import load_config
from fm_scout.schema import Budget, Dataset, Details
from fm_scout.scouting.roles import build_roles
from fm_scout.web import views
from fm_scout.web.assets import GraphicsIndex
from fm_scout.web.state import AppState

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from fm_scout.web.server import create_app  # noqa: E402

CONFIG = load_config(Path("absent.toml"))
ROLES = build_roles(CONFIG.roles)


def player(pid, club, positions, level, age=24):
    row = {"player_id": pid, "name": f"Joueur {pid}", "club": club, "positions": positions, "age": float(age),
           "value_min": 1e6, "value_max": 1e6, "wage_min": 1e3, "wage_max": 1e3,
           "contract_end": pd.Timestamp(2030, 6, 30), "club_reputation": 5000.0, "first_team": True,
           "loan_from_me": False, "on_loan": False, "ca": 120.0, "pa": 140.0}
    for attr in ("reflexes", "handling", "finishing", "composure", "off_the_ball", "pace", "acceleration",
                 "first_touch", "dribbling", "technique", "anticipation", "passing", "vision"):
        row[attr] = float(level)
    return row


@pytest.fixture
def data():
    rows = [player("g1", "Moi", ["GK"], 15), player("s1", "Moi", ["ST"], 12),
            player("x1", "Autre", ["ST"], 16), player("x2", "Autre", ["GK"], 14)]
    stats = pd.DataFrame([{"player_id": "s1", "kind": "overall", "club_id": 1, "club": "Moi", "starts": 3,
                           "substitute_appearances": 1, "minutes": 300, "average_rating": 7.1, "goals": 2,
                           "assists": 1}])
    history = pd.DataFrame([{"player_id": "s1", "kind": "league", "club_id": 1, "club": "Moi", "season_year": 2023,
                             "starts": 20, "substitute_appearances": 5, "minutes": 1800, "average_rating": 7.0,
                             "goals": 9, "assists": 3}])
    details = Details({"s1": {"club_id": 1, "nation": 7, "natural": ["ST"], "personality": {"ambition": 15}}},
                      stats, history, pd.DataFrame(columns=["player_id", "kind", "date", "type_name", "severity"]),
                      {"Moi": 1}, 1)
    return Dataset(pd.DataFrame(rows), my_club="Moi", game_date=date(2026, 6, 1), formation=["GK", "ST"],
                   budget=Budget(date(2026, 5, 1), 10e6, 20e3, 10e3), details=details)


def test_player_view_has_stats_history_and_roles(data):
    p = views.player_view(data, ROLES, "s1")
    assert p["club_id"] == 1 and p["nation"] == 7
    assert p["roles"][0]["role"] in {"attaquant_avance", "avant_centre_pivot"}
    assert p["stats"][0]["goals"] == 2
    assert p["history"] == [{"season": 2023, "club": "Moi", "club_id": 1, "apps": 25, "goals": 9, "assists": 3,
                             "minutes": 1800, "rating": 7.0}]
    assert p["personality"] == [{"key": "ambition", "label": "Ambition", "value": 15}]


def test_squad_view_lineup_in_tactic_order(data):
    squad = views.squad_view(data, ROLES, CONFIG.recommend)
    assert [s["position"] for s in squad["lineup"]] == ["GK", "ST"]
    s1 = next(p for p in squad["players"] if p["id"] == "s1")
    assert s1["season"] == {"apps": 4, "goals": 2, "assists": 1, "minutes": 300, "rating": 7.1}


def test_clean_turns_nan_into_null():
    assert views.clean({"a": float("nan"), "b": pd.NaT, "c": [pd.Timestamp(2025, 1, 2)]}) == \
        {"a": None, "b": None, "c": ["2025-01-02"]}


@pytest.fixture
def client(data, tmp_path):
    state = AppState(CONFIG, None, folders=[tmp_path])
    state.data, state.version = data, 1
    graphics = GraphicsIndex([])
    graphics.ready.wait(5)
    return TestClient(create_app(state, graphics)), state


def test_api_routes(client):
    http, _ = client
    assert http.get("/api/status").json()["club"] == "Moi"
    assert http.get("/api/player/s1").json()["name"] == "Joueur s1"
    assert http.get("/api/recommend?budget=5M").json()["budget"] == 5e6
    assert http.get("/api/search?pos=ST").json()["players"][0]["player_id"] == "x1"
    assert http.get("/api/squad").status_code == 200
    assert http.get("/").headers["content-type"].startswith("text/html")


def test_api_errors(client):
    http, state = client
    assert http.get("/api/player/inconnu").status_code == 400
    assert http.get("/api/recommend?budget=abc").json()["error"].startswith("Montant invalide")
    assert http.get("/img/club/1").status_code == 404
    state.data = None
    assert http.get("/api/squad").status_code == 503


def test_chat_rejects_empty_question(client):
    api, _ = client
    assert api.post("/api/chat", json={"message": "  "}).status_code == 400
    assert api.post("/api/chat/reset").json() == {"ok": True}


def test_shutdown_needs_a_server(client):
    api, _ = client
    assert api.post("/api/shutdown").status_code == 400


def test_icon_from_photo_is_square_and_rounded(tmp_path):
    from PIL import Image

    from fm_scout.web.launcher import _square
    Image.new("RGB", (800, 500), (200, 30, 30)).save(tmp_path / "photo.jpg")
    icon = _square(tmp_path / "photo.jpg")
    assert icon.size == (1024, 1024)
    assert icon.getpixel((5, 5))[3] == 0          # coin transparent
    assert icon.getpixel((512, 512))[3] == 255    # centre opaque


def test_units_page_data(client):
    api, _ = client
    body = api.get("/api/units").json()
    assert {"by", "me", "peers", "positions", "settings", "weights"} <= set(body)
    assert body["weights"]["no_starter"] == 40


def test_budget_without_unit_means_millions(client):
    api, _ = client
    assert api.get("/api/recommend?budget=11,4").json()["budget"] == 11_400_000
