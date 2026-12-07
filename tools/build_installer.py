"""Crea el instalador de Anotop.at para Windows (asistente de instalación).

Uso (desde la carpeta del proyecto, después de tools\\build_exe.py):
    .venv\\Scripts\\python.exe tools\\build_installer.py

Resultado: dist\\Anotop.at-Setup.exe. Empaqueta dist\\Anotop.at.exe con el guion
installer\\anotop.at.iss.

Necesita Inno Setup 6. Para instalarlo solo para tu usuario:
    winget install --id JRSoftware.InnoSetup -e --scope user
GitHub Actions lo instala solo (release.yml). Si está en otra carpeta, indica la
ruta de ISCC.exe en la variable de entorno ISCC.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SCRIPT = ROOT / "installer" / "anotop.at.iss"
EXE = DIST / "Anotop.at.exe"
ICON = ROOT / "build" / "anotador.ico"  # lo crea build_exe.py
OUTPUT = DIST / "Anotop.at-Setup.exe"

sys.path.insert(0, str(ROOT))


def find_iscc() -> Path | None:
    """El compilador de Inno Setup: variable ISCC, el PATH o las carpetas de siempre."""
    candidates = [os.environ.get("ISCC"), shutil.which("ISCC")]
    for base in (os.environ.get("LOCALAPPDATA"), os.environ.get("ProgramFiles(x86)"),
                 os.environ.get("ProgramFiles")):
        if base:
            candidates.append(str(Path(base) / "Programs" / "Inno Setup 6" / "ISCC.exe"))
            candidates.append(str(Path(base) / "Inno Setup 6" / "ISCC.exe"))
    return next((Path(c) for c in candidates if c and Path(c).is_file()), None)


def main() -> int:
    from anotador import __version__

    if not EXE.exists() or not ICON.exists():
        print("Falta dist\\Anotop.at.exe: créalo antes con tools\\build_exe.py.")
        return 1
    iscc = find_iscc()
    if iscc is None:
        print("No encuentro Inno Setup 6. Instálalo con:\n"
              "  winget install --id JRSoftware.InnoSetup -e --scope user")
        return 1

    OUTPUT.unlink(missing_ok=True)
    subprocess.run([
        str(iscc), "/Q",  # /Q: solo muestra los errores
        f"/DAppVersion={__version__}",
        f"/DExeFile={EXE}",
        f"/DIconFile={ICON}",
        f"/DOutputDir={DIST}",
        str(SCRIPT),
    ], check=True)
    if not OUTPUT.exists():
        print("No se ha generado el instalador; mira los mensajes de arriba.")
        return 1
    print(f"Listo: {OUTPUT} ({OUTPUT.stat().st_size / 1e6:.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
