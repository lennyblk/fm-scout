import os

import pytest

from fm_scout.schema import ScoutError
from fm_scout.sources.fmsave_source import FmsaveSource, find_save


@pytest.fixture
def games(tmp_path):
    names = ["Moi - Ajax", "Moi - Como", "last save overwrite backup"]
    for i, name in enumerate(names):
        f = tmp_path / f"{name}.fm"
        f.write_bytes(b"pas une save")
        os.utime(f, (1000 + i, 1000 + i))
    return tmp_path


def test_latest_ignores_backup(games):
    assert find_save(None, [games]).stem == "Moi - Como"


def test_by_name(games):
    assert find_save("ajax", [games]).stem == "Moi - Ajax"


def test_by_path(games):
    path = games / "Moi - Ajax.fm"
    assert find_save(str(path), []) == path


def test_not_found(games):
    with pytest.raises(ScoutError, match="Moi - Como"):
        find_save("psg", [games])


def test_unreadable_save_is_a_clear_error(games):
    pytest.importorskip("fmsave")
    with pytest.raises(ScoutError, match="fmsave ne peut pas lire"):
        FmsaveSource("ajax", folders=[games]).load()


def test_plan_keeps_planner_order():
    from types import SimpleNamespace as NS

    from fm_scout.sources.fmsave_source import FmsaveSource
    slots = [NS(season_offset=1, slot=4, player_uids=(1, 2, 3)),   # DC
             NS(season_offset=1, slot=6, player_uids=(2, 1, None, 3)),
             NS(season_offset=1, slot=24, player_uids=(7, 8)),      # ST
             NS(season_offset=1, slot=25, player_uids=(8, 7)),
             NS(season_offset=1, slot=26, player_uids=(7, 8))]
    plan = FmsaveSource._plan(NS(squad_planner=lambda: slots))
    assert plan == {1: {"DC": [["1", "2", "3"], ["2", "1", "3"]], "ST": [["7", "8"], ["8", "7"], ["7", "8"]]}}
