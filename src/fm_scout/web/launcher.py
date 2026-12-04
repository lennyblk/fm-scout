"""Raccourci « vraie app » : FM Scout dans le Dock (Mac) ou le menu Démarrer / bureau (Windows).

L'app lance le serveur sans fenêtre de terminal et ouvre le navigateur. Pour l'arrêter : bouton
« Arrêter FM Scout » dans la page.
"""
import os
import plistlib
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from fm_scout.schema import ScoutError

DEFAULT_ICON = Path(__file__).parent / "static" / "icon.png"
BUNDLE_ID = "local.fm-scout"
HOME = Path.home() / ".fm-scout"
LOG = HOME / "fm-scout.log"


def run_hidden() -> None:
    """Point d'entrée de l'app : pas de console, la sortie va dans ~/.fm-scout/fm-scout.log."""
    HOME.mkdir(exist_ok=True)
    log = open(LOG, "a", encoding="utf-8", buffering=1)  # noqa: SIM115 : ouvert pour toute la vie du serveur
    sys.stdout = sys.stderr = log
    from fm_scout.cli import main
    sys.argv = ["fm-scout", *sys.argv[1:], "web", "--window"]
    sys.exit(main())


def _square(image_path: Path, size: int = 1024):  # type: ignore[no-untyped-def]
    """Image carrée prête pour une icône. Une photo est recadrée et arrondie comme les icônes Mac ;
    une image déjà détourée (transparente) est gardée telle quelle."""
    try:
        from PIL import Image, ImageDraw, ImageOps
    except ImportError as e:
        raise ScoutError('Pillow manquant : pip install -e ".[web]"') from e
    try:
        img = Image.open(image_path)
        img.load()
    except (OSError, ValueError) as e:
        raise ScoutError(f"Image illisible : {image_path} ({e})") from e
    img = img.convert("RGBA")
    if img.getchannel("A").getextrema()[0] < 255:  # déjà transparente : on centre sans couper
        return ImageOps.pad(img, (size, size), color=(0, 0, 0, 0))
    inner = round(size * 824 / 1024)  # marge des icônes macOS
    photo = ImageOps.fit(img, (inner, inner), Image.LANCZOS)
    mask = Image.new("L", (inner * 4, inner * 4), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, inner * 4 - 1, inner * 4 - 1), radius=round(inner * 4 * 0.225), fill=255)
    photo.putalpha(mask.resize((inner, inner), Image.LANCZOS))
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(photo, ((size - inner) // 2, (size - inner) // 2), photo)
    return out


def install(icon: Path | None = None, name: str = "FM Scout", save: str | None = None) -> list[Path]:
    """Crée l'app pour ce système et renvoie ce qui a été créé."""
    icon = Path(icon).expanduser() if icon else DEFAULT_ICON
    if not icon.is_file():
        raise ScoutError(f"Image introuvable : {icon}")
    image = _square(icon)
    project = Path.cwd()
    if sys.platform == "darwin":
        return [_install_mac(image, name, project, save)]
    if os.name == "nt":
        return _install_windows(image, name, project, save)
    raise ScoutError("Création d'app prévue pour Mac et Windows seulement : lance `fm-scout web`.")


def _install_mac(image, name: str, project: Path, save: str | None) -> Path:  # type: ignore[no-untyped-def]
    # /Applications d'abord : Spotlight et le Launchpad y cherchent les apps en priorité.
    system = Path("/Applications")
    folder = system if os.access(system, os.W_OK) else Path.home() / "Applications"
    for old in {system / f"{name}.app", Path.home() / "Applications" / f"{name}.app"} - {folder / f"{name}.app"}:
        if _ours(old):  # ancienne copie ailleurs : une seule app « FM Scout » dans Spotlight
            shutil.rmtree(old)
    app = folder / f"{name}.app"
    if app.exists():
        if not _ours(app):
            raise ScoutError(f"{app} existe déjà et n'a pas été créé par FM Scout : choisis un autre --name.")
        shutil.rmtree(app)
    macos, resources = app / "Contents" / "MacOS", app / "Contents" / "Resources"
    macos.mkdir(parents=True)
    resources.mkdir()
    image.save(resources / "icon.icns", sizes=[(16, 16), (32, 32), (64, 64), (128, 128), (256, 256), (512, 512), (1024, 1024)])
    (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleName": name, "CFBundleDisplayName": name, "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleExecutable": "fm-scout", "CFBundleIconFile": "icon", "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": "1.0", "LSMinimumSystemVersion": "11.0",
    }))
    script = macos / "fm-scout"
    extra = f" --save {shlex.quote(save)}" if save else ""
    command = f'exec "{sys.executable}" -m fm_scout.web.launcher{extra}'
    # Python « framework » (python.org, Homebrew) : on copie son exécutable d'app dans le bundle pour que
    # macOS rattache la fenêtre à FM Scout (une seule icône dans le Dock) et non à « Python ».
    gui = Path(sys.base_prefix) / "Resources" / "Python.app" / "Contents" / "MacOS" / "Python"
    if gui.is_file():
        shutil.copy2(gui, macos / "python")
        subprocess.run(["codesign", "--force", "-s", "-", str(macos / "python")], check=False, capture_output=True)
        sites = [p for p in sys.path if p.endswith("site-packages") and p.startswith(sys.prefix)]
        boot = "import site,sys; " + "; ".join(f"site.addsitedir({p!r})" for p in sites) + \
               "; from fm_scout.web.launcher import run_hidden; run_hidden()"
        command = f'exec "$(dirname "$0")/python" -c {shlex.quote(boot)}{extra}'
    script.write_text(f'#!/bin/bash\nexport FM_SCOUT_ICON="$(cd "$(dirname "$0")/../Resources" && pwd)/icon.icns"\n'
                      f'cd "{project}"\n{command}\n')
    script.chmod(0o755)
    lsregister = Path("/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework"
                      "/Support/lsregister")
    if lsregister.exists():  # rafraîchit l'icône dans le Finder et le Dock
        subprocess.run([str(lsregister), "-f", str(app)], check=False, capture_output=True)
    app.touch()
    subprocess.run(["mdimport", str(app)], check=False, capture_output=True)  # indexé tout de suite par Spotlight
    return app


def _ours(app: Path) -> bool:
    info = app / "Contents" / "Info.plist"
    try:
        return plistlib.loads(info.read_bytes()).get("CFBundleIdentifier") == BUNDLE_ID
    except (OSError, plistlib.InvalidFileException):
        return False


def _install_windows(image, name: str, project: Path, save: str | None) -> list[Path]:  # type: ignore[no-untyped-def]
    folder = Path(os.environ.get("LOCALAPPDATA", HOME)) / "FM Scout"
    folder.mkdir(parents=True, exist_ok=True)
    ico = folder / "icon.ico"
    image.save(ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    target = pythonw if pythonw.exists() else Path(sys.executable)
    def quote(value: object) -> str:  # chaîne PowerShell entre apostrophes
        return "'" + str(value).replace("'", "''") + "'"
    arguments = "-m fm_scout.web.launcher" + (f' --save "{save}"' if save else "")
    created = []
    for place in ("Desktop", "Programs"):  # bureau et menu Démarrer
        script = (
            "$ErrorActionPreference='Stop';"
            f"$dir=[Environment]::GetFolderPath('{place}');"
            f"$path=Join-Path $dir {quote(name + '.lnk')};"
            "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($path);"
            f"$s.TargetPath={quote(target)};"
            f"$s.Arguments={quote(arguments)};"
            f"$s.WorkingDirectory={quote(project)};"
            f"$s.IconLocation={quote(f'{ico},0')};"
            "$s.Description='FM Scout';$s.Save();Write-Output $path"
        )
        result = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True)
        if result.returncode != 0:
            raise ScoutError(f"Raccourci impossible à créer : {result.stderr.strip()[:300]}")
        created.append(Path(result.stdout.strip()))
    return created


if __name__ == "__main__":
    run_hidden()
