"""Actualizaciones desde las «Releases» de GitHub.

Cada versión publicada lleva el programa como un único archivo por sistema:
``Anotop.at.exe`` para Windows y ``Anotop.at-x86_64.AppImage`` para Linux.
Actualizar es: descargarlo, cerrar la app y poner el nuevo en lugar del que se
estaba usando.

Lo que hay aquí no usa la red ni Qt, para poder probarlo: interpretar la
respuesta de GitHub, comparar versiones y escribir el script que hace el cambio
del archivo cuando la app ya está cerrada (mientras está abierta, Windows no
deja sustituirlo).
"""

import json
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

ASSET_NAME = "Anotop.at.exe"  # nombre del archivo en cada Release de GitHub
# Nombre que buscan las versiones hasta la 1.1.0 (cuando la app se llamaba Anotador
# PDF). Cada Release lleva también una copia con este nombre (ver release.yml).
LEGACY_ASSET_NAME = "AnotadorPDF.exe"
LINUX_ASSET_NAME = "Anotop.at-x86_64.AppImage"
USER_AGENT = "Anotop.at-actualizador"  # GitHub pide un User-Agent; no lleva datos personales
TIMEOUT_S = 15


def parse_version(text: str) -> tuple[int, ...]:
    """«v1.10.2» → (1, 10, 2). Se compara número a número: 1.10 es mayor que 1.9."""
    numbers = re.findall(r"\d+", text)
    if not numbers:
        raise ValueError(f"«{text}» no es un número de versión")
    return tuple(int(n) for n in numbers)


def is_newer(candidate: str, current: str) -> bool:
    a, b = parse_version(candidate), parse_version(current)
    width = max(len(a), len(b))  # 1.2 == 1.2.0
    return a + (0,) * (width - len(a)) > b + (0,) * (width - len(b))


@dataclass(frozen=True)
class Release:
    version: str
    notes: str           # descripción de la versión (Markdown)
    page_url: str        # página de la versión en GitHub
    download_url: str | None  # el programa para este sistema (None si no lo tiene)
    size: int = 0


def is_linux(platform: str = sys.platform) -> bool:
    return platform.startswith("linux")


def parse_release(data: dict, platform: str = sys.platform) -> Release:
    """Interpreta la respuesta de ``/repos/<repo>/releases/latest`` de la API de GitHub.

    ``download_url`` es el archivo para el sistema ``platform`` (el actual si no se dice).
    """
    assets = {a.get("name", "").lower(): a for a in data.get("assets", [])}
    if is_linux(platform):
        asset = assets.get(LINUX_ASSET_NAME.lower())
    else:
        asset = assets.get(ASSET_NAME.lower()) or assets.get(LEGACY_ASSET_NAME.lower())
    return Release(
        version=data["tag_name"].lstrip("vV"),
        notes=data.get("body") or "",
        page_url=data.get("html_url", ""),
        download_url=asset.get("browser_download_url") if asset else None,
        size=asset.get("size", 0) if asset else 0)


def latest_release_url(repo: str) -> str:
    return f"https://api.github.com/repos/{repo}/releases/latest"


def fetch_latest_release(repo: str) -> Release | None:
    """Pregunta a GitHub por la última versión. ``None`` si aún no hay ninguna."""
    request = urllib.request.Request(latest_release_url(repo), headers={
        "Accept": "application/vnd.github+json", "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            return parse_release(json.load(response))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:  # el repositorio no tiene ninguna versión publicada
            return None
        raise


def looks_like_exe(path, expected_size: int = 0, platform: str = sys.platform) -> bool:
    """Comprobación básica de que la descarga es un programa completo para ``platform``."""
    path = Path(path)
    if not path.is_file() or (expected_size and path.stat().st_size != expected_size):
        return False
    # Así empiezan todos los programas de Linux (ELF, también los AppImage) y de Windows.
    magic = b"\x7fELF" if is_linux(platform) else b"MZ"
    with open(path, "rb") as f:
        return f.read(len(magic)) == magic


def download(url: str, target, progress=None, chunk: int = 256 * 1024) -> None:
    """Descarga ``url`` en el archivo ``target``. ``progress(bytes, total)`` informa."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response, \
            open(target, "wb") as out:
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        while data := response.read(chunk):
            out.write(data)
            done += len(data)
            if progress:
                progress(done, total)


def _ps(text: str) -> str:
    """Texto entre comillas simples de PowerShell (una ' se escribe '')."""
    return "'" + str(text).replace("'", "''") + "'"


def updater_script(exe: str, new_exe: str, pids: list[int], relaunch: bool = True,
                   started: str | None = None) -> str:
    """Script de PowerShell que sustituye el programa cuando la app se ha cerrado.

    ``exe`` es el .exe que se está usando (se respeta su nombre y su carpeta) y
    ``new_exe`` el descargado. Espera a que terminen todos los ``pids``: un .exe de
    un solo archivo son dos procesos, el que lo descomprime y la app en sí. Solo
    toca ese archivo: primero aparta el viejo (``.old``); si copiar el nuevo
    falla, lo devuelve a su sitio.

    Lo primero que hace es crear el archivo ``started``: la app no se cierra hasta
    verlo, para no cerrarse si el script no ha llegado a arrancar.
    """
    ids = ",".join(str(int(pid)) for pid in pids)
    mark = (f"$null = New-Item -ItemType File -Force -Path {_ps(started)}\n"
            if started else "")
    return f"""# Actualizador de Anotop.at (generado automáticamente)
$ErrorActionPreference = 'Stop'
$exe = {_ps(exe)}
$new = {_ps(new_exe)}
$old = "$exe.old"
{mark}
# 1. Esperar a que se cierre la app (como mucho, un minuto).
try {{ Wait-Process -Id {ids} -Timeout 60 -ErrorAction SilentlyContinue }} catch {{ }}
Start-Sleep -Milliseconds 500

try {{
    # 2. Apartar la versión actual (si quedó algo de una vez anterior, se quita).
    Remove-Item -LiteralPath $old -Force -ErrorAction SilentlyContinue
    Move-Item -LiteralPath $exe -Destination $old
    # 3. Poner la nueva.
    Copy-Item -LiteralPath $new -Destination $exe
    # 4. Todo bien: borrar la versión antigua y la descarga.
    Remove-Item -LiteralPath $old -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath (Split-Path $new -Parent) -Recurse -Force -ErrorAction SilentlyContinue
}} catch {{
    # Algo falló: dejar la versión anterior como estaba.
    if (Test-Path -LiteralPath $old) {{
        Remove-Item -LiteralPath $exe -Force -ErrorAction SilentlyContinue
        Move-Item -LiteralPath $old -Destination $exe
    }}
    $shell = New-Object -ComObject WScript.Shell
    $null = $shell.Popup("No se pudo actualizar Anotop.at: $($_.Exception.Message)" +
        "`n`nSe ha mantenido la versión anterior.", 0, 'Anotop.at', 48)
}}

# 5. Volver a abrir la app (Start-Process no admite rutas con corchetes, esto sí).
#    Antes se quitan las variables internas de PyInstaller que este script heredó de
#    la app: con ellas, el .exe nuevo se cree parte de la app ya cerrada y no arranca.
Get-ChildItem Env: | Where-Object {{ $_.Name -like '_PYI_*' -or $_.Name -like '_MEIPASS*' }} |
    ForEach-Object {{ Remove-Item -LiteralPath "Env:$($_.Name)" }}
$env:PYINSTALLER_RESET_ENVIRONMENT = '1'
if ({'$true' if relaunch else '$false'}) {{ $null = [System.Diagnostics.Process]::Start($exe) }}
"""


def updater_environment(environ: dict[str, str]) -> dict[str, str]:
    """Variables de entorno para el script de actualización.

    Un .exe de un solo archivo (PyInstaller «onefile») pasa a su proceso hijo unas
    variables internas (``_PYI_*``) que dicen dónde descomprimió el programa. Si el
    script las hereda, el .exe que vuelve a abrir se cree parte de la app que ya se
    cerró, busca esa carpeta (ya borrada) y no arranca. Por eso se quitan, y
    ``PYINSTALLER_RESET_ENVIRONMENT`` le dice al .exe que empiece de cero.
    """
    env = {key: value for key, value in environ.items()
           if not key.upper().startswith(("_PYI_", "_MEIPASS"))}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


# ---- Linux (AppImage)
#
# En Linux sí se puede sustituir un programa mientras se usa: el que está abierto
# sigue leyendo el archivo antiguo hasta cerrarse. No hace falta script como en
# Windows: se cambia el archivo y se vuelve a abrir cuando la app ya se ha cerrado.

def replace_appimage(current, new) -> None:
    """Pone ``new`` (la descarga) en lugar de ``current`` (el AppImage en uso).

    Se copia junto al actual y luego se renombra: así, si algo falla a mitad, el
    actual no se toca. Conserva el nombre que le haya puesto la persona.
    """
    current, new = Path(current), Path(new)
    temporary = current.with_name(current.name + ".nuevo")
    try:
        with open(new, "rb") as source, open(temporary, "wb") as target:
            while data := source.read(1024 * 1024):
                target.write(data)
        os.chmod(temporary, 0o755)  # que se pueda ejecutar
        os.replace(temporary, current)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def relaunch_command(appimage: str, pid: int) -> list[str]:
    """Orden que espera a que se cierre la app (``pid``) y abre ``appimage``.

    Hay que esperar: si la nueva se abre mientras la vieja sigue abierta, le pasa
    los archivos a la vieja (una sola ventana) y se cierra.
    """
    script = ('i=0; while kill -0 "$1" 2>/dev/null && [ $i -lt 600 ]; do '
              'sleep 0.1; i=$((i+1)); done; exec "$2"')
    return ["/bin/sh", "-c", script, "anotop-actualizar", str(int(pid)), str(appimage)]


def linux_relaunch_environment(environ: dict[str, str]) -> dict[str, str]:
    """Variables de entorno para volver a abrir el AppImage.

    Se quitan las que pone el AppImage abierto (``APPDIR``, ``APPIMAGE``…: el nuevo
    pone las suyas) y las de PyInstaller, que cambia ``LD_LIBRARY_PATH`` para usar
    sus bibliotecas; se deja como estaba antes de abrir la app.
    """
    env = updater_environment(environ)
    for key in ("APPDIR", "APPIMAGE", "ARGV0", "OWD"):
        env.pop(key, None)
    original = env.pop("LD_LIBRARY_PATH_ORIG", None)
    if original is not None:
        env["LD_LIBRARY_PATH"] = original
    else:
        env.pop("LD_LIBRARY_PATH", None)
    return env
