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
    except ImportError as e:
        raise ScoutError('Interface web absente : pip install -e ".[web]"') from e

    app = FastAPI(title="FM Scout", docs_url=None, redoc_url=None)

    @app.middleware("http")
    async def fresh_static(request: Request, call_next: Any) -> Any:
        """La fenêtre garde sinon l'ancien JS/CSS après une mise à jour."""
        response = await call_next(request)
        if request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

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
        if amount is not None and amount < 1000:  # « 11,4 » veut dire 11,4 M€, pas 11,40 €
            amount *= 1e6
        return state.cached(("reco", amount, season), lambda: views.recommend_view(
            data, state.roles, state.config.recommend, season=season, budget=amount))

    @app.get("/api/units")
    def units() -> Any:
        data = state.require()
        return state.cached("units", lambda: views.units_view(data, state.roles, state.config.recommend))

    @app.get("/api/contracts")
    def contracts() -> Any:
        data = state.require()
        return state.cached("contracts", lambda: views.contracts_view(data, state.roles, state.config.recommend))

    @app.get("/api/find")
    def find(q: str = "") -> Any:
        return views.find_view(state.require(), q)

    @app.get("/api/offer")
    def offer(player: str, wage: str, years: int, status: str | None = None, clause: str | None = None,
              bonus: str | None = None) -> Any:
        weekly = parse_wage(wage)
        if weekly is None:
            raise ScoutError(f"Salaire invalide : {wage}")
        amount = weekly[1] * (1000 if weekly[1] < 1000 else 1)  # « 85 » = 85 K€/sem
        data = state.require()
        return views.offer_view(data, state.roles, state.config.recommend, player, wage=amount, years=years,
                                status=status or None, clause=money(clause), bonus=money(bonus))

    @app.get("/api/player/{player_id}")
    def player(player_id: str) -> Any:
        data = state.require()
        return state.cached(("player", player_id), lambda: views.player_view(data, state.roles, player_id))

    @app.get("/api/search")
    def search(pos: str | None = None, role: str | None = None, min_age: int | None = None,
               max_age: int | None = None, max_fee: str | None = None, max_wage: str | None = None,
               min_ca: float | None = None, min_pa: float | None = None, contract_months: int | None = None,
               free: bool = False, name: str | None = None, limit: int = 50, offset: int = 0,
               sort: str | None = None, desc: bool = True, nat: int | None = None) -> Any:
        wage = None
        if max_wage:
            if (parsed := parse_wage(max_wage)) is None:
                raise ScoutError(f"Salaire invalide : {max_wage}")
            wage = parsed[1]
        filters = dict(position=pos or None, role=role or None, min_age=min_age, max_age=max_age,
                       max_fee=money(max_fee), max_wage=wage, min_ca=min_ca, min_pa=min_pa,
                       contract_max_months=contract_months, free_agents_only=free,
                       name=(name or "").strip() or None, limit=min(limit, 100), offset=max(offset, 0),
                       sort_by=sort or None, descending=desc, nation=nat)
        data = state.require()
        return state.cached(("search", tuple(sorted(filters.items()))),
                            lambda: views.search_view(data, state.roles, **filters))

    @app.get("/api/nations")
    def nations() -> Any:
        """Nationalités présentes dans la save (principale), avec le nombre de joueurs."""
        data = state.require()

        def build() -> list[dict[str, int]]:
            if "nations" not in data.players:
                return []
            first = data.players["nations"].map(lambda n: n[0] if isinstance(n, list) and n else None).dropna()
            return [{"id": int(k), "count": int(v)} for k, v in first.value_counts().items()]
        return state.cached("nations", build)

    @app.post("/api/shutdown")
    def shutdown() -> dict[str, bool]:
        """Bouton « Arrêter FM Scout » : utile quand l'app tourne sans fenêtre."""
        if stop is None:
            raise ScoutError("Arrêt impossible depuis la page : ferme la fenêtre de FM Scout.")
        threading.Timer(0.3, stop).start()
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


def _open_app_window(url: str) -> None:
    """Sans fenêtre native : page en mode app (sans barre d'adresse) si Edge ou Chrome est là."""
    import shutil
    import subprocess
    import sys
    candidates = []
    if sys.platform == "win32":
        candidates = [shutil.which("msedge"), r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                      r"C:\Program Files\Google\Chrome\Application\chrome.exe"]
    elif sys.platform == "darwin":
        candidates = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                      "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    for exe in candidates:
        if exe and Path(exe).exists():
            subprocess.Popen([exe, f"--app={url}", "--window-size=1440,900"])
            return
    webbrowser.open(url)


def _native_window(url: str, on_ready: Any = None) -> bool:
    """Fenêtre native FM Scout (pywebview). Bloque jusqu'à sa fermeture ; False si indisponible."""
    try:
        import webview
    except ImportError:
        return False
    import os
    import sys
    if sys.platform == "darwin":  # nom et icône de l'app dans le Dock et la barre de menus
        try:
            from AppKit import NSApplication, NSImage
            from Foundation import NSBundle
            info = NSBundle.mainBundle().infoDictionary()
            info["CFBundleName"] = "FM Scout"
            icon = os.environ.get("FM_SCOUT_ICON")
            if icon and Path(icon).exists():
                NSApplication.sharedApplication().setApplicationIconImage_(NSImage.alloc().initWithContentsOfFile_(icon))
        except Exception:  # noqa: BLE001 : purement cosmétique
            pass
    storage = Path.home() / ".fm-scout" / "webview"
    storage.mkdir(parents=True, exist_ok=True)
    webview.create_window("FM Scout", url, width=1440, height=900, min_size=(1000, 640),
                          background_color="#0b0b0c", text_select=True)
    try:
        webview.start(on_ready, private_mode=False, storage_path=str(storage))  # garde budget et thème
    except Exception:  # noqa: BLE001 : moteur web absent (ex. Windows sans WebView2)
        return False
    return True


def _close_windows() -> None:
    try:
        import webview
        for window in list(webview.windows):
            window.destroy()
    except Exception:  # noqa: BLE001
        pass


def serve(config: Config, save: str | None, port: int = 8765, open_browser: bool = True,
          window: bool = False) -> None:
    try:
        import uvicorn
    except ImportError as e:
        raise ScoutError('Interface web absente : pip install -e ".[web]"') from e
    url = f"http://127.0.0.1:{port}"
    if _busy(port):  # déjà lancé : on rouvre juste la page
        print(f"FM Scout tourne déjà : {url}", flush=True)
        if window:
            _native_window(url) or _open_app_window(url)
        elif open_browser:
            webbrowser.open(url)
        return
    state = AppState(config, save)
    state.start()
    graphics = GraphicsIndex(graphics_dirs(default_games_dirs()))
    server: Any = None

    def stop() -> None:
        server.should_exit = True
        _close_windows()
    app = create_app(state, graphics, stop)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    print(f"FM Scout : {url}  (Ctrl+C pour arrêter)", flush=True)
    if window:
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        for _ in range(100):  # le serveur répond en moins d'une seconde
            if server.started:
                break
            threading.Event().wait(0.1)
        if _native_window(url):  # fermer la fenêtre = quitter FM Scout
            server.should_exit = True
            thread.join(5)
            return
        _open_app_window(url)
        thread.join()
        return
    if open_browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    server.run()
