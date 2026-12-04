"""Serveur local de l'interface web : http://127.0.0.1:8765 (rien n'est exposé hors de ta machine)."""
import socket
import threading
import webbrowser
from pathlib import Path
from typing import Any

from fm_scout.config import Config
from fm_scout.parsing import parse_money, parse_wage
from fm_scout.schema import ScoutError
from fm_scout.sources.fmsave_source import default_games_dirs
from fm_scout.web import views
from fm_scout.web.assets import GraphicsIndex, graphics_dirs
from fm_scout.web.state import AppState

STATIC = Path(__file__).parent / "static"


def create_app(state: AppState, graphics: GraphicsIndex, stop: Any = None) -> Any:
    try:
        from fastapi import FastAPI, HTTPException, Request
        from fastapi.responses import FileResponse, JSONResponse
        from fastapi.staticfiles import StaticFiles
        from pydantic import BaseModel
    except ImportError as e:
        raise ScoutError('Interface web absente : pip install -e ".[web]"') from e

    app = FastAPI(title="FM Scout", docs_url=None, redoc_url=None)

    @app.exception_handler(ScoutError)
    async def scout_error(_: Request, exc: ScoutError) -> JSONResponse:
        return JSONResponse({"error": str(exc)}, status_code=503 if state.data is None else 400)

    def money(text: str | None) -> float | None:
        if not text:
            return None
        if (value := parse_money(text)) is None:
            raise ScoutError(f"Montant invalide : {text}")
        return value[1]

    @app.get("/api/status")
    def status() -> dict[str, Any]:
        info = state.info()
        if state.data is not None:
            info |= state.cached("status", lambda: views.status(state.data))
        info["graphics"] = graphics.counts() if graphics.ready.is_set() else None
        info["nation_codes"] = graphics.nation_codes if graphics.ready.is_set() else {}
        return info

    @app.get("/api/meta")
    def meta() -> dict[str, Any]:
        return {"roles": [{"name": r.name, "positions": r.positions} for r in state.roles.values()]}

    @app.get("/api/squad")
    def squad() -> Any:
        data = state.require()
        return state.cached("squad", lambda: views.squad_view(data, state.roles, state.config.recommend))

    @app.get("/api/recommend")
    def recommend(budget: str | None = None, season: int = 0) -> Any:
        data, amount = state.require(), money(budget)
        return state.cached(("reco", amount, season), lambda: views.recommend_view(
            data, state.roles, state.config.recommend, season=season, budget=amount))

    @app.get("/api/units")
    def units() -> Any:
        data = state.require()
        return state.cached("units", lambda: views.units_view(data, state.roles, state.config.recommend))

    @app.get("/api/player/{player_id}")
    def player(player_id: str) -> Any:
        data = state.require()
        return state.cached(("player", player_id), lambda: views.player_view(data, state.roles, player_id))

    @app.get("/api/search")
    def search(pos: str | None = None, role: str | None = None, min_age: int | None = None,
               max_age: int | None = None, max_fee: str | None = None, max_wage: str | None = None,
               min_ca: float | None = None, min_pa: float | None = None, contract_months: int | None = None,
               free: bool = False, limit: int = 40) -> Any:
        wage = None
        if max_wage:
            if (parsed := parse_wage(max_wage)) is None:
                raise ScoutError(f"Salaire invalide : {max_wage}")
            wage = parsed[1]
        filters = dict(position=pos or None, role=role or None, min_age=min_age, max_age=max_age,
                       max_fee=money(max_fee), max_wage=wage, min_ca=min_ca, min_pa=min_pa,
                       contract_max_months=contract_months, free_agents_only=free, limit=min(limit, 100))
        data = state.require()
        return state.cached(("search", tuple(sorted(filters.items()))),
                            lambda: views.search_view(data, state.roles, **filters))

    class Question(BaseModel):
        message: str

    @app.post("/api/chat")
    def chat(question: Question) -> Any:  # fonction synchrone : FastAPI la lance hors de la boucle
        text = question.message.strip()
        if not text:
            raise ScoutError("Question vide.")
        answer, calls, renewed = state.ask(text[:2000])
        return views.chat_view(state.require(), answer, calls, renewed)

    @app.post("/api/shutdown")
    def shutdown() -> dict[str, bool]:
        """Bouton « Arrêter FM Scout » : utile quand l'app tourne sans fenêtre."""
        if stop is None:
            raise ScoutError("Arrêt impossible depuis la page : ferme la fenêtre de FM Scout.")
        threading.Timer(0.3, stop).start()
        return {"ok": True}

    @app.post("/api/chat/reset")
    def chat_reset() -> dict[str, bool]:
        state.reset_chat()
        return {"ok": True}

    @app.get("/img/{kind}/{ident}")
    def image(kind: str, ident: int) -> FileResponse:
        kinds = {"club": "club", "flag": "nation", "face": "person"}
        if kind not in kinds or not (path := graphics.find(kinds[kind], ident)):
            raise HTTPException(404)
        return FileResponse(path, headers={"Cache-Control": "max-age=86400"})

    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/{path:path}")
    def index(path: str) -> FileResponse:  # routes de l'interface : tout sert la page unique
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})

    return app


def _busy(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


def serve(config: Config, save: str | None, port: int = 8765, open_browser: bool = True) -> None:
    try:
        import uvicorn
    except ImportError as e:
        raise ScoutError('Interface web absente : pip install -e ".[web]"') from e
    url = f"http://127.0.0.1:{port}"
    if _busy(port):  # déjà lancé (double-clic deux fois) : on rouvre juste la page
        print(f"FM Scout tourne déjà : {url}")
        if open_browser:
            webbrowser.open(url)
        return
    state = AppState(config, save)
    state.start()
    graphics = GraphicsIndex(graphics_dirs(default_games_dirs()))
    server: Any = None

    def stop() -> None:
        server.should_exit = True
    app = create_app(state, graphics, stop)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    print(f"FM Scout : {url}  (Ctrl+C pour arrêter)", flush=True)
    if open_browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    server.run()
