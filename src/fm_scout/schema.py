"""Schéma normalisé partagé par toutes les sources.

Une ligne = un joueur. Inconnu = NaN/None/NaT, jamais 0.
  player_id, name, nationality : texte
  age                          : années
  club                         : texte ; None = inconnu ; "" = libre
  positions                    : liste de codes canoniques (GK, DC, DL, ...)
  value_min/max, asking_price_min/max, wage_min/max : monnaie (salaire HEBDO)
  birth_date, contract_end     : datetime
  ca, pa                       : 0-200 ; absents d'un export CSV FM27
  ability_stars, potential_stars : 0-5, relatifs à l'effectif
  <attribut>, <attribut>_min, <attribut>_max : 1-20, <attribut> = milieu
  club_reputation              : nombre
  on_loan, loan_from_me        : bool, en prêt ; prêté par mon club
  first_team                   : bool, équipe première
Une colonne absente signifie que la source ne la fournit pas.
"""
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

POSITIONS = ("GK", "DC", "DL", "DR", "WBL", "WBR", "DM", "MC", "ML", "MR",
             "AMC", "AML", "AMR", "ST")


@dataclass(frozen=True)
class Budget:
    month: date | None
    transfer_remaining: float | None
    wage_budget_weekly: float | None
    wage_payroll_weekly: float | None


@dataclass
class Details:
    """Fiche joueur complète (save seulement, pour l'interface web)."""
    profiles: dict[str, dict]       # player_id -> nation, taille, pieds, personnalité, forme, contrat...
    stats: pd.DataFrame             # saison en cours : une ligne par joueur et type de compétition
    history: pd.DataFrame           # saisons passées, même colonnes + season_year
    injuries: pd.DataFrame          # blessures récentes (kind, date, severity, type_name)
    club_ids: dict[str, int]        # nom du club -> identifiant base (logos)
    my_club_id: int | None = None


@dataclass
class Dataset:
    players: pd.DataFrame
    my_club: str | None = None
    game_date: date | None = None
    currency: str | None = None
    budget: Budget | None = None
    plan: dict[int, dict[str, list[list[str]]]] | None = None  # saison -> poste -> cases -> player_id (ordre du plan)
    formation: list[str] | None = None  # 11 postes de la tactique
    tactic_roles: list[list[str]] | None = None  # rôles FM (anglais) de chaque place : avec et sans ballon
    origin: list[str] = field(default_factory=list)
    unmapped_columns: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    details: Details | None = None


class ScoutError(Exception):
    """Erreur attendue, à montrer telle quelle à l'utilisateur."""
