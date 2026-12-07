# Anotop.at

[![Tests](https://github.com/bamdab7/anotop.at/actions/workflows/tests.yml/badge.svg)](https://github.com/bamdab7/anotop.at/actions/workflows/tests.yml)
[![Licencia: AGPL v3](https://img.shields.io/badge/licencia-AGPL%20v3-blue.svg)](LICENSE)
[![Última versión](https://img.shields.io/github/v/release/bamdab7/anotop.at?label=versi%C3%B3n)](https://github.com/bamdab7/anotop.at/releases/latest)

**Anotop.at** es una aplicación de escritorio para Windows y Linux que abre documentos PDF y
permite **anotarlos**: resaltar, subrayar y tachar texto, añadir notas adhesivas y
cuadros de texto, y dibujar a mano alzada con ratón o lápiz táctil. Su diseño se inspira
en Papers, el visor de documentos de GNOME, y en Vista Previa de macOS.

Las anotaciones se guardan como **anotaciones PDF estándar**, de modo que se ven igual en
el navegador, en Acrobat o en cualquier otro lector. El texto original del documento no
se modifica nunca.

> Hasta la versión 1.1.0 el proyecto se llamaba «Anotador PDF».

![Anotop.at en modo claro](docs/img/claro.png)

<details>
<summary>Modo oscuro y modo noche</summary>

![Anotop.at en modo oscuro con el modo noche activado](docs/img/oscuro.png)
</details>

## Funciones

- **Lectura:** scroll continuo, zoom (también ajustado al ancho o a la página entera,
  útil para diapositivas), miniaturas, índice del documento, búsqueda sin
  distinguir mayúsculas ni tildes, con contador de resultados («3 de 12») y modo noche, que oscurece la página sin alterar los
  colores de los resaltados. El modo noche solo cambia cómo se ve el documento en la app:
  el archivo PDF no se modifica y se sigue viendo con sus colores originales en otros
  lectores.
- **Anotaciones:** resaltar, subrayar y tachar texto (también desde una mini barra que
  aparece al seleccionarlo), notas adhesivas, cuadros de texto y dibujo con lápiz y goma.
  Las notas y los cuadros se pueden mover, editar y borrar; los cuadros, también cambiar
  de tamaño y de tamaño de letra. Con el clic derecho se cambia el color de cualquier
  anotación y se añade un comentario a un resaltado.
- **Pestañas:** varios PDF abiertos en la misma ventana; cada uno conserva su página,
  zoom y cambios. Las pestañas se reordenan arrastrándolas y se cierran con la ✕, con el
  botón central del ratón o con Ctrl+W.
- **Lista de anotaciones** en el panel lateral, para saltar a cualquiera de ellas.
- **Deshacer y rehacer** cualquier cambio.
- **El PDF solo se guarda cuando se pulsa Guardar**, y la app avisa al cerrar si quedan
  cambios sin guardar.
- **Copia de seguridad de lo no guardado:** mientras hay cambios sin guardar, la app
  guarda cada pocos segundos una copia aparte (en `%LOCALAPPDATA%\AnotadorPDF\copias`,
  nunca sobre el PDF). Si se cierra de forma inesperada, al volver a abrir ese PDF ofrece
  recuperar las anotaciones.
- **Diseño claro u oscuro** (el de Windows o el que se elija) con trece colores de acento
  (**⋯ › Apariencia…**), barras de herramientas personalizables y lista de archivos
  recientes.
- **Recuerda la sesión:** tamaño y posición de la ventana, ancho del panel lateral, última
  carpeta usada y la página en la que se dejó cada documento.
- **Integración con el sistema:** abrir los PDF con doble clic desde el Explorador de
  Windows o el gestor de archivos de Linux, y actualizar la app con un clic desde el menú
  **⋯ › Buscar actualizaciones…**. La app solo se conecta a Internet al buscar
  actualizaciones.

Las novedades de cada versión están en **[CHANGELOG.md](CHANGELOG.md)**.

### Atajos de teclado

| Acción | Atajo |
| --- | --- |
| Abrir · Guardar · Guardar como | Ctrl+O · Ctrl+S · Ctrl+Mayús+S |
| Deshacer · Rehacer | Ctrl+Z · Ctrl+Y |
| Buscar | Ctrl+F (F3 / Mayús+F3 para el siguiente o el anterior) |
| Acercar · Alejar · Tamaño real | Ctrl++ · Ctrl+− · Ctrl+0 |
| Ajustar a la página · Ajustar al ancho | Ctrl+1 · Ctrl+2 |
| Página anterior · siguiente | ← · → (también Ctrl+RePág · Ctrl+AvPág) |
| Pestaña siguiente · anterior · cerrar | Ctrl+Tab · Ctrl+Mayús+Tab · Ctrl+W |
| Mostrar u ocultar las herramientas de marcación | Ctrl+Mayús+A |
| Panel lateral | F9 |
| Modo noche | Ctrl+I |
| Barra de menús clásica | Ctrl+M |

## Instalación

No hace falta instalar Python ni ningún otro programa: basta con descargar de la
[última versión](https://github.com/bamdab7/anotop.at/releases/latest) el archivo del
sistema que se use y abrirlo. Es un único archivo que lo incluye todo.

| Sistema | Archivo |
| --- | --- |
| Windows 10 u 11 (64 bits) | `Anotop.at-Setup.exe` (instalador) o `Anotop.at.exe` (sin instalar) |
| Linux de 64 bits: Ubuntu 22.04 o posterior, Debian 12, Fedora, Arch, Mint 21… | `Anotop.at-x86_64.AppImage` |

👉 **[Guía de instalación paso a paso](INSTALAR.md)**, pensada para personas sin
experiencia: explica también cómo abrir los PDF con doble clic, cómo actualizar y cómo
desinstalar.

## Errores y sugerencias

Los errores y las ideas se recogen en las
[Issues del repositorio](https://github.com/bamdab7/anotop.at/issues/new/choose). Si la app
tiene un error inesperado, lo avisa y lo apunta en un registro
(`%LOCALAPPDATA%\AnotadorPDF\errores.log`). El detalle se puede copiar para adjuntarlo; no
incluye nombres de archivos ni el nombre de usuario de Windows, y nada se envía
automáticamente.

## Licencia

[GNU AGPL v3.0](LICENSE). El programa se puede usar, estudiar, modificar y compartir;
quien distribuya una versión modificada debe publicar también su código con la misma
licencia.

Se eligió la AGPL porque es la licencia de [PyMuPDF](https://github.com/pymupdf/PyMuPDF)
(AGPL v3 o licencia comercial de Artifex), de la que depende la app. Además usa
[Qt for Python / PySide6](https://www.qt.io/qt-for-python) (LGPL v3) y
[NumPy](https://numpy.org) (BSD). En Windows, los iconos son los de la fuente Segoe Fluent
Icons incluida en el sistema; en Linux se usan los equivalentes de
[Fluent UI System Icons](https://github.com/microsoft/fluentui-system-icons) (MIT,
© Microsoft), incluidos en `anotador/ui/fluent_icons/` con su licencia.
