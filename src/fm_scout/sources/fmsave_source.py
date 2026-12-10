"""Lit une sauvegarde .fm avec fmsave, sur une copie temporaire."""
import shutil
import tempfile
import warnings
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from fm_scout.parsing import fold
from fm_scout.schema import Budget, Dataset, Details, ScoutError

# Attributs que le jeu n'affiche jamais : pas lus.
_HIDDEN = {"consistency", "dirtiness", "important_matches", "injury_proneness", "versatility"}
# Cases du plan d'effectif, déduites des postes des joueurs d'une vraie save FM27
# (23 et 27 : inconnues, vides ; 2 : libéro).
_PLANNER = {1: "GK", 3: "DR", 4: "DC", 5: "DC", 6: "DC", 7: "DL", 8: "WBR", 9: "DM", 10: "DM", 11: "DM",
            12: "WBL", 13: "MR", 14: "MC", 15: "MC", 16: "MC", 17: "ML", 18: "AMR", 19: "AMC",
            20: "AMC", 21: "AMC", 22: "AML", 24: "ST", 25: "ST", 26: "ST"}
# Bits de poste d'une tactique (5 et 6 déduits de l'ordre, non vérifiés).
_TACTIC = {0: "GK", 2: "DR", 3: "DL", 4: "DC", 5: "WBR", 6: "WBL", 7: "DM", 8: "MR", 9: "ML", 10: "MC",
           11: "AMR", 12: "AML", 13: "AMC", 14: "ST"}
_BACKUP = "last save overwrite backup"
# Stats gardées pour la fiche joueur (le reste des ~60 colonnes de fmsave n'est pas affiché).
_STATS = ("starts", "substitute_appearances", "minutes", "average_rating", "player_of_the_match", "goals",
          "assists", "expected_goals", "expected_assists", "shots", "shots_on_target", "passes_attempted",
          "passes_completed", "progressive_passes", "key_passes", "clear_cut_chances_created", "dribbles",
          "tackles_attempted", "tackles_completed", "interceptions", "headers_won",
          "aerial_challenges_attempted", "possession_won", "possession_lost", "distance_km",
          "yellow_cards", "red_cards", "clean_sheets", "goals_allowed", "expected_goals_prevented")


def default_games_dirs() -> list[Path]:
    home = Path.home()
    tail = Path("Sports Interactive") / "Football Manager 27" / "games"
    return [home / "Documents" / tail, home / "OneDrive" / "Documents" / tail,
            home / "Library" / "Application Support" / tail]


def find_save(wanted: str | None, folders: list[Path]) -> Path:
    """Chemin exact, ou save la plus récente dont le nom contient `wanted`."""
    if wanted and (path := Path(wanted).expanduser()).is_file():
        return path
    saves = [f for d in folders if d.is_dir() for f in d.glob("*.fm") if f.stem != _BACKUP]
    matches = [f for f in saves if not wanted or fold(wanted) in fold(f.stem)]
    if not matches:
        listing = ", ".join(f.stem for f in saves) or "aucune"
        raise ScoutError(f"Sauvegarde introuvable{f' pour « {wanted} »' if wanted else ''}. "
                         f"Saves vues : {listing}. Indiquez --save.")
    return max(matches, key=lambda f: f.stat().st_mtime)


class FmsaveSource:
    def __init__(self, save: str | None, money_rate: float | None = None,
                 currency: str | None = None, show_hidden: bool = False,
                 folders: list[Path] | None = None, details: bool = False):
        self._save = save
        self._details = details
        self._rate = money_rate
        self._currency = currency
        self._show_hidden = show_hidden
        self._folders = default_games_dirs() if folders is None else folders

    def stamp(self) -> object:
        path = find_save(self._save, self._folders)
        info = path.stat()
        return path, info.st_mtime_ns, info.st_size

    def load(self) -> Dataset:
        try:
            import fmsave
        except ImportError as e:
            raise ScoutError('fmsave absent : pip install -e ".[fmsave]"') from e
        path = find_save(self._save, self._folders)
        try:
            with (tempfile.TemporaryDirectory() as tmp, warnings.catch_warnings(record=True) as caught):
                warnings.simplefilter("always")
                copy = shutil.copy2(path, tmp)
                with fmsave.open(copy) as save:
                    data = self._read(save, fmsave)
        except (fmsave.FmsaveError, OSError) as e:
            raise ScoutError(f"fmsave ne peut pas lire {path.name} : {e}\n"
                             "Mettez fmsave à jour ou utilisez un export CSV (--csv).") from e
        data.origin = [str(path)]
        data.warnings += sorted({str(w.message) for w in caught
                                 if issubclass(w.category, fmsave.ReaderCheckWarning)})
        if self._rate is None:
            data.warnings.append("Montants dans la devise interne de la save (peut différer des euros "
                                 "affichés). Réglez money_rate dans config.toml.")
        return data

    def _read(self, save: Any, fmsave: Any) -> Dataset:
        rate = self._rate or 1.0
        managed = list(save.managed_clubs())
        mine = managed[0] if managed else None
        clubs = list(save.clubs())
        genders = {c.uid: c.gender.label for c in clubs if c.gender is not None}
        my_gender = genders.get(mine.club_uid) if mine else None
        club_ids = {c.uid: c.unique_id for c in clubs if c.unique_id is not None}
        nations = {n.nation_id: n.database_id for n in save.nations()}
        rows, profiles = [], {}
        for p in save.players():
            gender = genders.get(p.club_uid)
            if not p.name or (my_gender and gender and gender != my_gender):
                continue  # entrée vide, ou football féminin/masculin différent du mien
            if self._details:
                profiles[str(p.uid)] = self._profile(p, rate, club_ids, nations)
            row = self._row(p, rate)
            row["loan_from_me"] = bool(mine and p.on_loan and p.loan_parent_club_uid == mine.club_uid)
            row["on_loan"] = bool(p.on_loan)
            # nationalités (id de base, comme les drapeaux) : la principale d'abord
            row["nations"] = [n for n in (nations.get(i) for i in (p.nation_id, *p.second_nation_ids)) if n is not None]
            rows.append(row)
        frame = pd.DataFrame(rows)
        if frame.empty:
            raise ScoutError("Aucun joueur lu dans la save.")
        for col in ("birth_date", "contract_end"):
            frame[col] = pd.to_datetime(frame[col])
        numeric = frame.columns.difference(
            ["player_id", "name", "club", "positions", "birth_date", "contract_end", "first_team",
             "loan_from_me", "on_loan", "nations"])
        frame[numeric] = frame[numeric].apply(pd.to_numeric).astype(float)
        data = Dataset(
            players=frame, my_club=mine.club_name if mine else None,
            game_date=save.info.game_date,
            currency=self._currency if self._rate is not None else None,
            budget=self._budget(save, mine.club_uid, rate) if mine else None)
        if mine:
            try:
                data.plan = self._plan(save)
                data.formation = self._formation(save, mine.club_uid, data)
            except fmsave.FmsaveError as e:
                data.warnings.append(f"Plan d'effectif ou tactique illisible : {e}")
        if self._details:
            data.details = Details(
                profiles, *self._season_tables(save, fmsave, data, club_ids),
                club_ids={c.name: club_ids[c.uid] for c in clubs if c.name and c.uid in club_ids},
                my_club_id=club_ids.get(mine.club_uid) if mine else None)
        return data

    @staticmethod
    def _profile(p: Any, rate: float, club_ids: dict[int, int], nations: dict[int, int]) -> dict[str, Any]:
        contract = p.contract
        clauses = []
        if contract is not None:
            for c in contract.clauses:
                label = getattr(c.kind.label, "name", "")
                if "RELEASE" in label and c.value:
                    clauses.append({"kind": label.lower(), "value": c.value * rate})
        loan_parent = club_ids.get(p.loan_parent_club_uid) if p.loan_parent_club_uid else None
        return {
            "nation": nations.get(p.nation_id), "nations2": [nations.get(n) for n in p.second_nation_ids],
            "height": p.height_cm, "left_foot": p.left_foot, "right_foot": p.right_foot,
            "club_id": club_ids.get(p.club_uid), "reputation": p.reputation.current if p.reputation else None,
            "personality": asdict(p.personality) if p.personality else None,
            "condition": None if p.raw_condition is None else round(p.raw_condition / 100),
            "sharpness": None if p.raw_match_sharpness is None else round(p.raw_match_sharpness / 100),
            "natural": ["ST" if c == "STC" else c for c in p.natural_positions],
            "accomplished": ["ST" if c == "STC" else c for c in p.accomplished_positions],
            "position_ratings": asdict(p.positions) if p.positions else None,
            "squad_status": getattr(contract.squad_status.label, "name", "").lower() if contract and contract.squad_status else None,
            "contract_start": contract.start.isoformat() if contract and contract.start else None,
            "joined": p.club_join_date.isoformat() if p.club_join_date else None,
            "release_clauses": clauses,
            "loan_parent": p.loan_parent_club_name, "loan_parent_id": loan_parent,
            "loan_end": p.loan_end.isoformat() if p.loan_end else None,
            "home_grown": list(p.home_grown_club_names or ()),
        }

    @staticmethod
    def _season_tables(save: Any, fmsave: Any, data: Dataset,
                       club_ids: dict[int, int]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        def rows(reader: str, extra: tuple[str, ...] = ()) -> pd.DataFrame:
            try:
                records = getattr(save, reader)()
            except fmsave.FmsaveError as e:
                data.warnings.append(f"{reader} illisible : {e}")
                return pd.DataFrame(columns=["player_id", "kind", "club_id", "club", *_STATS, *extra])
            out = [{"player_id": str(r.player_uid), "kind": r.kind.value, "club_id": club_ids.get(r.club_uid),
                    "club": r.club_name, **{k: getattr(r, k) for k in (*_STATS, *extra)}} for r in records]
            return pd.DataFrame(out)
        stats, history = rows("player_season_stats"), rows("player_season_history", ("season_year",))
        try:
            injuries = pd.DataFrame([{"player_id": str(r.player_uid), "kind": r.kind.value,
                                      "date": r.date, "type_name": r.type_name,
                                      "severity": getattr(r.severity.label, "name", "").lower() if r.severity else None}
                                     for r in save.injuries()])
        except fmsave.FmsaveError as e:
            data.warnings.append(f"Blessures illisibles : {e}")
            injuries = pd.DataFrame(columns=["player_id", "kind", "date", "type_name", "severity"])
        return stats, history, injuries

    def _row(self, p: Any, rate: float) -> dict[str, Any]:
        contract = p.contract
        # Libre = ni club ni contrat. Club illisible mais contrat présent = inconnu.
        club = p.club_name or ("" if p.club_uid is None and contract is None else None)
        value = None if p.transfer_value is None else p.transfer_value * rate
        # Salaire 0 = souvent non renseigné : inconnu plutôt que gratuit.
        wage = contract.wage * rate if contract is not None and contract.wage else None
        codes = [*p.natural_positions, *p.accomplished_positions]
        row: dict[str, Any] = {
            "player_id": str(p.uid), "name": p.name, "age": p.age, "birth_date": p.birth_date,
            "club": club, "positions": ["ST" if c == "STC" else c for c in codes],
            "value_min": value, "value_max": value, "wage_min": wage, "wage_max": wage,
            "contract_end": contract.end if contract is not None else None,
            "first_team": p.team_slot == 0,
            "club_reputation": p.club_reputation,
        }
        if self._show_hidden:
            row |= {"ca": p.ability.current, "pa": p.ability.potential}
        for name in p.attributes.__dataclass_fields__:
            if name not in _HIDDEN:
                value = getattr(p.attributes, name)
                row[name] = row[f"{name}_min"] = row[f"{name}_max"] = value
        return row

    @staticmethod
    def _plan(save: Any) -> dict[int, dict[str, list[list[str]]]] | None:
        """Saison -> poste -> une liste par case (ordre des cases), joueurs dans l'ordre du plan."""
        cases: dict[int, dict[str, dict[int, list[str]]]] = {}
        for slot in save.squad_planner():
            if position := _PLANNER.get(slot.slot):
                uids = [str(u) for u in slot.player_uids if u is not None]
                cases.setdefault(slot.season_offset, {}).setdefault(position, {})[slot.slot] = list(dict.fromkeys(uids))
        plan = {season: {position: [found[n] for n in sorted(found)] for position, found in positions.items()}
                for season, positions in cases.items()}
        return plan or None

    @staticmethod
    def _formation(save: Any, club_uid: int, data: Dataset) -> list[str] | None:
        found: dict[str, tuple[list[str], list[list[str]]]] = {}
        for tactic in save.tactics():
            if tactic.club_uid == club_uid and tactic.team_slot == 0:
                codes = [[_TACTIC.get(p.raw) for p in s.in_possession_positions] for s in tactic.slots]
                if len(codes) == 11 and all(len(c) == 1 and c[0] for c in codes):
                    roles = [[r for r in (getattr(s, "in_possession_role", None), getattr(s, "out_of_possession_role", None)) if r]
                             for s in tactic.slots]
                    found.setdefault(tactic.name, ([c[0] for c in codes], roles))
        if len(found) > 1:
            data.warnings.append(f"Plusieurs tactiques ({', '.join(found)}), la première est utilisée.")
        if not found:
            return None
        formation, data.tactic_roles = next(iter(found.values()))
        return formation

    @staticmethod
    def _budget(save: Any, club_uid: int, rate: float) -> Budget | None:
        months = [m for m in save.finances() if m.club_uid == club_uid]
        if not months:
            return None
        last = max(months, key=lambda m: m.month or date.min)

        def convert(amount: int | None) -> float | None:
            return None if amount is None else amount * rate
        return Budget(last.month, convert(last.transfer_budget_remaining),
                      convert(last.wage_budget_weekly), convert(last.wage_payroll_weekly))
