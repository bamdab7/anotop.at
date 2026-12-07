# Publicar una versión de Anotop.at

Guía para quien mantiene el proyecto. Las versiones se publican solas con GitHub Actions
(`.github/workflows/release.yml`) al subir una etiqueta `vX.Y.Z`.

## Pasos

1. **Escribir las novedades** en [CHANGELOG.md](../CHANGELOG.md). Mientras se trabaja,
   los cambios se van anotando en el apartado `## Sin publicar`. Al publicar, ese título
   se cambia por el número de versión (`## 1.2.0`) y se añade un `## Sin publicar` vacío
   encima.

   Ese texto es la descripción de la versión en GitHub y lo que la gente lee en la app al
   pulsar **Buscar actualizaciones**, así que debe ser breve y comprensible para
   cualquiera: qué hay de nuevo, qué se ha mejorado y qué se ha corregido, sin detalles
   técnicos. Por ejemplo:

   ```markdown
   ## 1.2.0

   - **Imprimir:** nuevo botón en el menú ⋯ y atajo Ctrl+P.
   - La búsqueda encuentra palabras con y sin tilde.
   - Corregido: las notas adhesivas no se movían en páginas giradas.
   ```

2. **Subir el número de versión** en `anotador/__init__.py`
   (`__version__ = "1.2.0"`). Un test comprueba que `CHANGELOG.md` tiene un apartado
   para esa versión.

3. **Hacer commit, crear la etiqueta y subirla:**

   ```powershell
   git commit -am "Versión 1.2.0"
   git tag v1.2.0
   git push origin main --tags
   ```

## Qué hace GitHub Actions

1. Comprueba que la etiqueta coincide con `__version__`.
2. Saca de `CHANGELOG.md` las novedades de esa versión (`tools/release_notes.py`). Si no
   las encuentra, se detiene sin publicar nada.
3. Pasa los tests, crea el .exe y lo prueba abriendo un PDF. Después crea el instalador
   (`tools/build_installer.py`, con Inno Setup y el guion `installer/anotop.at.iss`) y lo
   prueba instalando y desinstalando sin ventanas.
4. En paralelo, en Ubuntu, crea el AppImage para Linux (`appimage.yml`, que ejecuta
   `tools/build_appimage.py`) y lo prueba igual. Si falla, no se publica nada.
5. Publica la versión en [Releases](https://github.com/bamdab7/anotop.at/releases) con
   las novedades como descripción y cuatro archivos:
   - `Anotop.at-Setup.exe`: el instalador para Windows (lo que se recomienda descargar).
   - `Anotop.at.exe`: el programa para Windows sin instalador. Es también lo que descarga
     «Buscar actualizaciones», tanto en la versión instalada como en la suelta.
   - `Anotop.at-x86_64.AppImage`: el programa para Linux.
   - `AnotadorPDF.exe`: una copia con el nombre que tenía la app hasta la 1.1.0, para que
     esas versiones encuentren la actualización. Se puede dejar de subir cuando ya nadie
     use una versión antigua.

El AppImage se puede probar sin publicar una versión: en GitHub, pestaña **Actions** ›
**Crear AppImage (Linux)** › **Run workflow**. Al terminar, el archivo y una captura de la
app abierta quedan en **Artifacts**, al final de la página de esa ejecución. No se puede
crear desde Windows (PyInstaller solo empaqueta para el sistema en el que se ejecuta);
sí desde WSL con las bibliotecas de Qt instaladas (ver la lista en `appimage.yml`).

Para probar el instalador en tu equipo, créalo con
`.venv\Scripts\python.exe tools\build_installer.py --prueba`. Sale
`dist\Anotop.at-Setup-prueba.exe`, que se instala como «Anotop.at (prueba)» con otro
identificador. **No pruebes con `Anotop.at-Setup.exe` si tienes la app instalada:**
Windows lo trataría como tu instalación, y al desinstalar la prueba quitaría el acceso
del menú Inicio y la entrada de «Aplicaciones instaladas» de la de verdad.

La descripción se puede corregir después desde la página de la versión en GitHub
(**Edit release**). Conviene corregir también `CHANGELOG.md` para que coincidan.

Las actualizaciones desde la app solo funcionan si el repositorio es **público**, porque
la app consulta la API de GitHub sin iniciar sesión.
