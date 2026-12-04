"""Logos, drapeaux et photos des packs graphiques installés dans FM (dossier graphics)."""
import os
import re
import threading
from pathlib import Path

# <record from="992" to="graphics/pictures/club/992/logo"/> : fichier from(.png) du dossier du config.xml.
_RECORD = re.compile(r'<record\s+from="([^"]+)"\s+to="graphics/pictures/(club|nation|person)/(\d+)/(\w+)"')
# Préférence par type d'image : la première trouvée gagne.
_KINDS = {"club": ("logo", "icon"), "nation": ("flag", "logo", "icon"), "person": ("portrait",)}
_IMAGES = (".png", ".jpg", ".jpeg", ".webp")


def graphics_dirs(games_dirs: list[Path]) -> list[Path]:
    """Le dossier graphics est à côté du dossier games de FM (Windows et Mac)."""
    return [d.parent / "graphics" for d in games_dirs if (d.parent / "graphics").is_dir()]


class GraphicsIndex:
    """Indexé en arrière-plan : les images manquantes au début sont simplement absentes."""

    def __init__(self, dirs: list[Path]):
        self._dirs = dirs
        self._images: dict[tuple[str, int], list[tuple[int, Path]]] = {}
        self.nation_codes: dict[int, str] = {}
        self.ready = threading.Event()
        threading.Thread(target=self._build, daemon=True).start()

    def counts(self) -> dict[str, int]:
        found: dict[str, int] = {}
        for kind, _ in self._images:
            found[kind] = found.get(kind, 0) + 1
        return found

    def find(self, kind: str, ident: int) -> Path | None:
        for _, path in sorted(self._images.get((kind, ident), []), key=lambda c: c[0]):
            if path.is_file():
                return path
        return None

    def _add(self, kind: str, ident: int, rank: int, path: Path) -> None:
        self._images.setdefault((kind, ident), []).append((rank, path))

    def _build(self) -> None:
        try:
            for root in self._dirs:
                for folder, _, files in os.walk(root):
                    base = Path(folder)
                    if "config.xml" in files:
                        self._read_config(base)
                    if "face" in folder.lower():  # facepack sans config.xml : <uid>.png
                        for name in files:
                            stem, ext = os.path.splitext(name)
                            if stem.isdigit() and ext.lower() in _IMAGES:
                                self._add("person", int(stem), 50, base / name)
        finally:
            self.ready.set()

    def _read_config(self, base: Path) -> None:
        try:
            text = (base / "config.xml").read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return
        # Les dossiers « small » d'un pack sont des miniatures : à éviter s'il y a mieux.
        small = 10 if "small" in base.name.lower() or "tiny" in base.name.lower() else 0
        for source, kind, ident, slot in _RECORD.findall(text):
            if slot not in _KINDS[kind]:
                continue
            rank = _KINDS[kind].index(slot) + small
            path = base / source
            self._add(kind, int(ident), rank, path if path.suffix else path.with_name(path.name + ".png"))
            if kind == "nation" and "/" in source:
                code = source.rsplit("/", 1)[1]
                if code.isalpha() and len(code) <= 4:
                    self.nation_codes.setdefault(int(ident), code.upper())
