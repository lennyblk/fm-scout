"""Garde la save en mémoire et la recharge dès qu'une nouvelle sauvegarde est écrite."""
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from fm_scout.config import Config
from fm_scout.llm.agent import Agent, Answer
from fm_scout.llm.client import OpenAICompatClient
from fm_scout.llm.tools import ToolBox
from fm_scout.schema import Dataset, ScoutError
from fm_scout.scouting.roles import build_roles
from fm_scout.sources.fmsave_source import FmsaveSource


class AppState:
    POLL_SECONDS = 2.0

    def __init__(self, config: Config, save: str | None, folders: list[Path] | None = None):
        self.config = config
        self.roles = build_roles(config.roles)
        self.source = FmsaveSource(save or config.save, config.money_rate, config.currency,
                                   config.show_hidden, folders=folders, details=True)
        self.data: Dataset | None = None
        self.version = 0          # change à chaque save chargée : l'interface se rafraîchit
        self.loading = False
        self.error: str | None = None
        self.loaded_at: datetime | None = None
        self._stamp: Any = None   # save chargée (ou en échec, pour ne pas réessayer en boucle)
        self._seen: Any = None    # dernier état vu du fichier, pour attendre la fin de l'écriture
        self._cache: dict[Any, Any] = {}
        self._lock = threading.Lock()
        self._chat_lock = threading.Lock()
        self._agent: tuple[int, Agent] | None = None  # conversation liée à une version de la save
        self._calls: list[str] = []  # outils appelés pendant la question en cours

    def start(self) -> None:
        threading.Thread(target=self._watch, daemon=True).start()

    def cached(self, key: Any, build: Any) -> Any:
        """Résultat mémorisé pour la save actuelle."""
        full = (self.version, key)
        if full not in self._cache:
            if len(self._cache) > 64:
                self._cache.clear()
            self._cache[full] = build()
        return self._cache[full]

    def require(self) -> Dataset:
        if self.data is None:
            raise ScoutError(self.error or "Chargement de la save en cours…")
        return self.data

    def ask(self, question: str) -> tuple[Answer, list[str], bool]:
        """Question au scout IA : réponse, outils appelés, et si une nouvelle save a remis la conversation à zéro."""
        data = self.require()
        with self._chat_lock:  # une question à la fois : le modèle local ne suit pas plus
            renewed = self._agent is not None and self._agent[0] != self.version
            if self._agent is None or renewed:
                c = self.config
                client = OpenAICompatClient(c.llm_url, c.model, c.llm_timeout, c.reasoning_effort)
                tools = ToolBox(data, self.roles, c.zones, list(c.columns["attributes"]), c.recommend)
                self._agent = (self.version, Agent(client, tools, on_call=self._calls.append))
            self._calls.clear()
            answer = self._agent[1].ask(question)
            return answer, list(self._calls), renewed

    def reset_chat(self) -> None:
        with self._chat_lock:
            self._agent = None

    def info(self) -> dict[str, Any]:
        path = self._stamp[0] if self._stamp else None
        return {"version": self.version, "loading": self.loading, "error": self.error,
                "save": path.stem if path else None,
                "saved_at": datetime.fromtimestamp(self._stamp[1] / 1e9).isoformat(timespec="seconds")
                if self._stamp else None,
                "loaded_at": self.loaded_at.isoformat(timespec="seconds") if self.loaded_at else None}

    def _watch(self) -> None:
        while True:
            try:
                stamp = self.source.stamp()
            except ScoutError as e:
                if self.data is None:
                    self.error = str(e)
                stamp = None
            # FM écrit la save en plusieurs secondes : on attend deux relevés identiques,
            # sauf pour un fichier déjà ancien (premier chargement immédiat).
            if stamp is not None and stamp != self._stamp:
                settled = time.time() - stamp[1] / 1e9 > 10
                if stamp == self._seen or settled:
                    self._load(stamp)
            self._seen = stamp
            time.sleep(self.POLL_SECONDS)

    def _load(self, stamp: Any) -> None:
        with self._lock:
            self.loading = True
            try:
                data = self.source.load()
                self.data, self.error = data, None
                self.loaded_at = datetime.now()
                self.version += 1
            except ScoutError as e:
                self.error = str(e)
            finally:
                self._stamp = stamp
                self.loading = False
